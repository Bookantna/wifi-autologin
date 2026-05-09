#!/usr/bin/env python3
"""
wifi_login.py — Auto-login captive portal WiFi networks.
Supports macOS and Windows.
"""

import platform
import subprocess
import sys
import logging
import argparse
import time
from pathlib import Path
from typing import Optional

import requests
import yaml
from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

OS = platform.system()  # "Darwin" | "Windows" | "Linux"


# ---------------------------------------------------------------------------
# SSID detection
# ---------------------------------------------------------------------------

def get_current_ssid() -> Optional[str]:
    try:
        if OS == "Darwin":
            result = subprocess.run(
                ["/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport", "-I"],
                capture_output=True, text=True, timeout=5,
            )
            for line in result.stdout.splitlines():
                line = line.strip()
                if line.startswith("SSID:"):
                    return line.split("SSID:", 1)[1].strip()
            # Fallback: networksetup
            result = subprocess.run(
                ["networksetup", "-getairportnetwork", "en0"],
                capture_output=True, text=True, timeout=5,
            )
            if "Current Wi-Fi Network:" in result.stdout:
                return result.stdout.split("Current Wi-Fi Network:", 1)[1].strip()

        elif OS == "Windows":
            result = subprocess.run(
                ["netsh", "wlan", "show", "interfaces"],
                capture_output=True, text=True, timeout=5,
            )
            for line in result.stdout.splitlines():
                line = line.strip()
                if line.startswith("SSID") and "BSSID" not in line:
                    return line.split(":", 1)[1].strip()

    except Exception as e:
        log.error("SSID detection failed: %s", e)

    return None


# ---------------------------------------------------------------------------
# Captive portal detection
# ---------------------------------------------------------------------------

PROBE_TIMEOUT = 5  # seconds
CAPTIVE_MARKERS = [
    "captive", "login", "hotspot", "redirect", "portal", "welcome",
]


def is_captive_portal(probe_url: str, session: requests.Session) -> bool:
    """
    Returns True if the probe URL is intercepted (captive portal present).
    Apple's endpoint returns 'Success' body when not behind portal.
    """
    try:
        resp = session.get(probe_url, timeout=PROBE_TIMEOUT, allow_redirects=True)
        # Apple captive probe: returns 200 with body "Success" when clear
        if "captive.apple.com" in probe_url:
            return "Success" not in resp.text
        # Generic: if we were redirected to something that looks like a portal
        if resp.history:
            final_url = resp.url.lower()
            return any(m in final_url for m in CAPTIVE_MARKERS)
        # If we got non-200, assume captive
        return resp.status_code not in (200, 204)
    except requests.exceptions.ConnectionError:
        return True  # No internet = probably captive
    except Exception as e:
        log.warning("Probe error: %s", e)
        return False


# ---------------------------------------------------------------------------
# Portal login
# ---------------------------------------------------------------------------

def find_portal_url_from_probe(probe_url: str, session: requests.Session) -> Optional[str]:
    """Follow redirect from probe to get actual portal URL."""
    try:
        resp = session.get(probe_url, timeout=PROBE_TIMEOUT, allow_redirects=True)
        if resp.history:
            return resp.url
    except Exception:
        pass
    return None


def login_portal(portal_cfg: dict, session: requests.Session) -> bool:
    portal_url = portal_cfg["portal_url"]
    fields: dict = portal_cfg.get("fields", {})
    credentials: dict = portal_cfg.get("credentials", {})
    submit_selector: Optional[str] = portal_cfg.get("submit")
    success_string: Optional[str] = portal_cfg.get("success_string")

    log.info("Fetching portal page: %s", portal_url)
    try:
        resp = session.get(portal_url, timeout=10, allow_redirects=True)
        resp.raise_for_status()
    except Exception as e:
        log.error("Failed to fetch portal page: %s", e)
        return False

    soup = BeautifulSoup(resp.text, "html.parser")

    # Find the form
    form = soup.find("form")
    if not form:
        log.error("No <form> found on portal page")
        return False

    # Build POST data from all existing hidden inputs first
    post_data: dict[str, str] = {}
    for inp in form.find_all("input"):
        inp_type = inp.get("type", "text").lower()
        name = inp.get("name") or inp.get("id")
        if not name:
            continue
        if inp_type == "hidden":
            post_data[name] = inp.get("value", "")

    # Fill configured fields
    for field_role, selector in fields.items():
        cred_value = credentials.get(field_role, "")
        el = soup.select_one(selector)
        if el:
            field_name = el.get("name") or el.get("id")
            if field_name:
                post_data[field_name] = cred_value
                log.debug("Set field '%s' → '%s'", field_name, "***" if "password" in field_role else cred_value)
            else:
                log.warning("Field matched by '%s' has no name/id attribute", selector)
        else:
            log.warning("Selector '%s' matched nothing on portal page", selector)

    # Determine form action URL
    action = form.get("action", "")
    if action.startswith("http"):
        submit_url = action
    elif action.startswith("/"):
        from urllib.parse import urlparse
        parsed = urlparse(portal_url)
        submit_url = f"{parsed.scheme}://{parsed.netloc}{action}"
    else:
        submit_url = portal_url  # POST to same URL

    method = form.get("method", "post").lower()
    log.info("Submitting login form → %s [%s]", submit_url, method.upper())

    try:
        if method == "get":
            resp2 = session.get(submit_url, params=post_data, timeout=10, allow_redirects=True)
        else:
            resp2 = session.post(submit_url, data=post_data, timeout=10, allow_redirects=True)
    except Exception as e:
        log.error("Form submission failed: %s", e)
        return False

    if success_string and success_string not in resp2.text:
        log.warning("Success string '%s' not found in response — login may have failed", success_string)
        return False

    log.info("Login submitted (HTTP %s)", resp2.status_code)
    return resp2.status_code < 400


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def load_config(config_path: Path) -> list[dict]:
    with open(config_path) as f:
        data = yaml.safe_load(f)
    return data.get("portals", [])


def run(config_path: Path, force_ssid: Optional[str] = None, dry_run: bool = False) -> int:
    portals = load_config(config_path)
    if not portals:
        log.error("No portals defined in config")
        return 1

    ssid = force_ssid or get_current_ssid()
    if not ssid:
        log.error("Could not detect current SSID")
        return 1
    log.info("Connected SSID: %s", ssid)

    # Find matching portal config
    portal_cfg = next((p for p in portals if p.get("ssid") == ssid), None)
    if not portal_cfg:
        log.info("No portal config for SSID '%s' — nothing to do", ssid)
        return 0

    session = requests.Session()
    session.headers["User-Agent"] = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )

    probe_url = portal_cfg.get("probe_url", "http://captive.apple.com/hotspot-detect.html")
    if not is_captive_portal(probe_url, session):
        log.info("No captive portal detected — already online")
        return 0

    log.info("Captive portal detected")

    # Auto-detect portal URL from probe redirect if not set
    if not portal_cfg.get("portal_url"):
        detected = find_portal_url_from_probe(probe_url, session)
        if detected:
            log.info("Auto-detected portal URL: %s", detected)
            portal_cfg["portal_url"] = detected
        else:
            log.error("portal_url not set and auto-detect failed")
            return 1

    if dry_run:
        log.info("[DRY RUN] Would submit login for SSID '%s' at %s", ssid, portal_cfg["portal_url"])
        return 0

    success = login_portal(portal_cfg, session)
    if success:
        log.info("Login successful")
        # Verify connectivity
        time.sleep(1)
        if not is_captive_portal(probe_url, session):
            log.info("Internet connectivity confirmed")
        else:
            log.warning("Still behind portal after login — check credentials/selectors")
    else:
        log.error("Login failed")
        return 1

    return 0


def main():
    parser = argparse.ArgumentParser(description="Auto-login captive portal WiFi")
    parser.add_argument(
        "-c", "--config",
        default=Path(__file__).parent / "config.yaml",
        type=Path,
        help="Path to config.yaml (default: ./config.yaml)",
    )
    parser.add_argument(
        "--ssid",
        help="Override SSID detection (useful for testing)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Detect portal but skip form submission",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Debug logging",
    )
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    sys.exit(run(args.config, force_ssid=args.ssid, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
