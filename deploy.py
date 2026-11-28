#!/usr/bin/env python3
"""deploy: sync the canary kit to the canary. Safe to run any number of times.

Usage: python3 deploy.py [user@host] [--cron]
Default host: systemuser@canary.local

By default this ONLY syncs watchdog.py. The cron line (the automatic
5-minute watch) is installed ONLY when you pass --cron, after you have
fiddled with the watchdog by hand and are satisfied with its manners:

    python3 deploy.py          # sync only: fiddle freely
    python3 deploy.py --cron   # sync + install the 5-minute watch

rsync and ssh are used as tool calls; all logic lives in this file.
"""

import subprocess
import sys
from pathlib import Path

CANARY_HOST = "systemuser@canary.local"
REMOTE_DIR = "canary"   # lands at /home/systemuser/canary on the box
CRON_LINE = "*/30 * * * * /usr/bin/python3 /home/systemuser/canary/watchdog.py"

def run(command):
    """Run a command, print it, return its output. Stop on failure."""
    print("$", " ".join(command))
    result = subprocess.run(command, text=True, capture_output=True)
    if result.returncode != 0:
        sys.exit(f"FAILED ({result.returncode}): {result.stderr.strip()}")
    return result.stdout


def install_cron(host):
    """Install the 5-minute cron line if it is not there yet. Idempotent."""
    crontab = run(["ssh", host, "crontab -l 2>/dev/null || true"])
    if "canary/watchdog.py" in crontab:
        print("Cron line already installed; nothing to do.")
        return
    run(
        ["ssh", host, "{ crontab -l 2>/dev/null; echo '" + CRON_LINE + "'; } | crontab -"]
    )
    print("Cron line installed:")
    print(run(["ssh", host, "crontab -l"]))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    want_cron = "--cron" in sys.argv[1:]
    host = args[0] if args else CANARY_HOST

    if not Path("watchdog.py").exists():
        sys.exit("watchdog.py not found; run from the kit directory")

    # 1. sync the script. No --delete: the box's state/ and check.log are
    #    testimony and are never clobbered by a deploy.
    run(["ssh", host, f"mkdir -p $HOME/{REMOTE_DIR}"])
    # run(["rsync", "-av", "watchdog.py", f"{host}:{REMOTE_DIR}/"])
    run(["rsync", "-av", "watchdog.py", "topic.txt", f"{host}:{REMOTE_DIR}/"])

    # 2. the cron line, only when asked
    if want_cron:
        install_cron(host)
    else:
        print("Cron NOT installed (deliberate). Fiddle freely by hand; when satisfied:")
        print(f"    python3 deploy.py --cron")

    # 3. receipts
    print("--- deployed files ---")
    print(run(["ssh", host, f"ls -l $HOME/{REMOTE_DIR}/"]))
    if not want_cron:
        print("Sync complete. No automatic check runs yet.")

if __name__ == "__main__":
    main()
