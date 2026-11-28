#!/usr/bin/env python3
"""canary watchdog: cries once when the Pelican funnel goes dark,
chirps once when the light returns. Meant for cron, every 5 minutes.

Exit codes: 0 = site up, 2 = site down.
Test lane: python3 watchdog.py <url> watches that url for one run.
Standard library only: no curl, no packages, nothing to install.
"""

import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

# ---- config (edit TOPIC before first deploy) ----------------------------
DEFAULT_URL = "https://raspberrypi.tailcd13e6.ts.net"
NTFY_URL = "https://ntfy.sh"        # self-host later by changing this line
# ---
TOPIC_FILE = Path(__file__).with_name("topic.txt")
try:
    TOPIC = TOPIC_FILE.read_text().strip()
except FileNotFoundError:
    TOPIC = "canary-CHANGE-ME"   # visible fallback: misconfiguration announces itself
# ---
TIMEOUT = 30                        # seconds; funnel cold start runs ~15s
CONFIRM_WAIT = 15                   # seconds; pause before the confirming probe
LOG_MAX_BYTES = 1_000_000
LOG_KEEP_LINES = 2000
# -------------------------------------------------------------------------

STATE_DIR = Path.home() / "canary" / "state"
STATUS_FILE = STATE_DIR / "last_status"
LOG_FILE = Path.home() / "canary" / "check.log"

def probe(url):
    """Return the HTTP status code as text, or None if no answer at all."""
    request = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return str(response.status)
    except urllib.error.HTTPError as err:
        return str(err.code)   # the site answered; here is its verdict
    except OSError:
        return None            # no answer: DNS, TLS, network, timeout


def cry(text):
    """Send one push notification to the phone. Failure is not fatal:
    if the road out is itself dark, the cry waits, and the recovery
    chirp becomes the delayed testimony."""
    try:
        request = urllib.request.Request(
            f"{NTFY_URL}/{TOPIC}", data=text.encode(), method="POST"
        )
        urllib.request.urlopen(request, timeout=20)
    except OSError:
        pass


def read_previous_state():
    """The last verdict: 'up', 'down', or 'unknown' on the very first run."""
    if STATUS_FILE.exists():
        return STATUS_FILE.read_text().strip()
    return "unknown"


def trim_log():
    """Keep the log from outgrowing the card."""
    if not LOG_FILE.exists() or LOG_FILE.stat().st_size <= LOG_MAX_BYTES:
        return
    lines = LOG_FILE.read_text().splitlines()[-LOG_KEEP_LINES:]
    LOG_FILE.write_text("\n".join(lines) + "\n")


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL
    STATE_DIR.mkdir(parents=True, exist_ok=True)

    code = probe(url)
    if code != "200":
        # First probe missed. Could be a cold-starting funnel, a DNS
        # hiccup, or a real outage. Wait, then confirm: never cry on
        # one bad probe.
        time.sleep(CONFIRM_WAIT)
        code = probe(url)

    now = "up" if code == "200" else "down"
    previous = read_previous_state()

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with LOG_FILE.open("a") as log:
        log.write(
            f"{stamp} status={now} http_code={code or 'none'} "
            f"prev={previous} url={url}\n"
        )

    if now == "down" and previous != "down":
        cry(f"Pelican site DOWN: funnel answered {code or 'no-answer'} at {stamp}")
    elif now == "up" and previous == "down":
        cry(f"Pelican site back UP at {stamp}")

    STATUS_FILE.write_text(now + "\n")
    trim_log()
    return 0 if now == "up" else 2


if __name__ == "__main__":
    sys.exit(main())
