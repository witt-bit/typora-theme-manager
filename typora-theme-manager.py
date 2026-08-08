#!/usr/bin/env python3

import os
import sys
import argparse
import platform
import subprocess
import time

# i18n must be initialized BEFORE any command module import
from src.i18n import init_locale, t

# Constants
VERSION = "1.0.1"
LOCK_FILE = os.path.expanduser("~/.cache/ttm.lock")


def check_typora_installed():
    """Check if Typora is installed"""
    os_type = platform.system()

    if os_type == "Darwin":
        if os.path.exists("/Applications/Typora.app") or os.path.exists(os.path.expanduser("~/Applications/Typora.app")):
            return True
        try:
            result = subprocess.run(["brew", "list", "--cask"], capture_output=True, text=True)
            return "typora" in result.stdout
        except Exception:
            pass
    elif os_type == "Linux":
        try:
            result = subprocess.run(["which", "typora"], capture_output=True, text=True)
            if result.returncode == 0:
                return True
        except Exception:
            pass
        try:
            result = subprocess.run(["dpkg", "-l"], capture_output=True, text=True)
            return "typora" in result.stdout
        except Exception:
            pass
        if os.path.exists("/opt/typora") or os.path.exists(os.path.expanduser("~/.local/share/typora")):
            return True

    return False


def acquire_lock():
    """Acquire lock to ensure only one instance runs at a time"""
    lock_dir = os.path.dirname(LOCK_FILE)
    os.makedirs(lock_dir, exist_ok=True)

    max_attempts = 5
    for _ in range(max_attempts):
        try:
            with open(LOCK_FILE, "x") as f:
                f.write(str(os.getpid()))
            return True
        except FileExistsError:
            try:
                with open(LOCK_FILE, "r") as f:
                    pid = int(f.read().strip())
                os.kill(pid, 0)
                time.sleep(1)
            except (ValueError, OSError):
                os.unlink(LOCK_FILE)

    print(t("error.lock"))
    sys.exit(1)


def release_lock():
    """Release lock"""
    if os.path.exists(LOCK_FILE):
        try:
            with open(LOCK_FILE, "r") as f:
                pid = int(f.read().strip())
            if pid == os.getpid():
                os.unlink(LOCK_FILE)
        except Exception:
            pass


def main():
    """Main function"""

    # ---- i18n: detect locale first ----
    init_locale()

    # Patch argparse's gettext _() so built-in strings are translated
    argparse._ = lambda msg: t(str(msg))

    # Acquire lock
    acquire_lock()

    import atexit
    atexit.register(release_lock)

    # Check Typora installation
    if not check_typora_installed():
        os_type = platform.system()
        if os_type == "Darwin":
            print(t("error.typora_not_installed"))
            print(t("error.typora_install_mac"))
        elif os_type == "Linux":
            print(t("error.typora_not_installed"))
            print(t("error.typora_install_linux"))
        else:
            print(t("error.unsupported_os", os=os_type))
        sys.exit(1)

    # Parse command line arguments (i18n is ready, so help= texts are translated)
    parser = argparse.ArgumentParser(
        description=t("app.version", version=VERSION),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=t("parser.epilog"),
    )

    # Command factory imported AFTER i18n init
    from src.commands import CommandFactory
    CommandFactory.register(parser)

    command = CommandFactory.get_command(parser)
    command.execute()


if __name__ == "__main__":
    main()
