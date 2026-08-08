import os

from .command import Command, TYPORA_THEMES_INSTALL_DIR
from .list import _wjust
from src.i18n import t
from src.upgrade_policy import get_upgrade_policy

# ANSI escape codes
_GREEN = "\033[32m"
_RESET = "\033[0m"


class UpgradeCommand(Command):
    """Check and perform upgrades for all installed themes."""

    def register(self, subparsers):
        p = subparsers.add_parser("upgrade", help=t("cmd.upgrade.help"))
        p.add_argument(
            "--no-confirm", action="store_true",
            help=t("cmd.upgrade.arg_no_confirm"),
        )

    def match_command(self) -> bool:
        return self.get_command_name() == "upgrade"

    def execute_internal(self, args):
        pairs = self.get_all_theme_assets()
        installed = [(pkg, asset) for pkg, asset in pairs
                     if self.is_theme_installed(asset.id)]

        if not installed:
            print(t("cmd.upgrade.no_installed"))
            return

        # Check upgrades for all installed themes
        upgrade_rows = self._check_all(installed)

        # Display table
        self._print_table(upgrade_rows)

        print()

        upgradable = [(pkg, asset, latest) for pkg, asset, _cur, latest, has_up
                      in upgrade_rows if has_up]

        if not upgradable:
            print(t("cmd.upgrade.all_latest"))
            return

        # Deduplicate by package (multiple variants may share a package)
        seen = set()
        deduped = []
        for pkg, asset, latest in upgradable:
            if pkg.name not in seen:
                seen.add(pkg.name)
                deduped.append((pkg, asset, latest))

        # Confirm and upgrade
        if args.no_confirm:
            self._do_upgrade(deduped)
        else:
            try:
                response = input(t("cmd.upgrade.confirm") + " [Y/n]: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print()
                print(t("cmd.upgrade.cancelled"))
                return
            if response in ("", "y", "yes"):
                self._do_upgrade(deduped)
            else:
                print(t("cmd.upgrade.cancelled"))

    # ---- Internal helpers ----

    def _check_all(self, installed):
        """Check upgrades for all installed themes.

        Returns: list of (pkg, asset, current_ver, latest_ver, has_upgrade)
        """
        rows = []
        for pkg, asset in installed:
            result = self.check_upgrade(pkg)
            if result is False:
                rows.append((pkg, asset, pkg.version, pkg.version, False))
            elif result is not None:
                rows.append((pkg, asset, pkg.version, result, True))
            else:
                rows.append((pkg, asset, pkg.version, "?", False))
        return rows

    def _print_table(self, rows):
        """Print the upgrade status table."""
        cols = [
            ("cmd.list.col.num",    3),
            ("cmd.list.col.type",  10),
            ("cmd.list.col.id",    20),
            ("cmd.list.col.name",  20),
            ("cmd.list.col.ver",    8),
            ("cmd.upgrade.col.latest", 10),
        ]

        header = " ".join(_wjust(t(k), w) for k, w in cols)
        separator = " ".join("-" * w for _, w in cols)

        print(header)
        print(separator)

        for i, (pkg, asset, current_ver, latest_ver, has_upgrade) in enumerate(rows, 1):
            theme_type = (
                t("cmd.list.type_package") if pkg.is_package()
                else t("cmd.list.type_theme")
            )
            vals = [str(i), theme_type, asset.id, asset.name,
                    current_ver, latest_ver]

            if has_upgrade:
                row = _GREEN + " ".join(
                    _wjust(v, w) for v, (_, w) in zip(vals, cols)) + _RESET
            else:
                row = " ".join(
                    _wjust(v, w) for v, (_, w) in zip(vals, cols))
            print(row)

    def _do_upgrade(self, upgradable):
        """Perform upgrade for each package via its upgrade policy."""
        success = 0
        for pkg, _asset, latest_ver in upgradable:
            print(t("cmd.upgrade.upgrading", name=pkg.name, version=latest_ver))

            policy = get_upgrade_policy(pkg.upgrade_policy)
            if policy is None:
                print(t("cmd.upgrade.no_policy", name=pkg.name))
                continue

            print(t("cmd.upgrade.downloading", name=pkg.name))

            target_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, pkg.name)
            branch = pkg.upgrade_branch or None
            download_url = pkg.upgrade_download or None
            if policy.upgrade(pkg.upgrade_check, pkg.version, target_dir,
                              branch=branch, download_url=download_url):
                print(t("cmd.upgrade.success", name=pkg.name, version=latest_ver))
                success += 1
            else:
                print(t("cmd.upgrade.failed", name=pkg.name,
                        error=t("cmd.upgrade.failed_generic")))

        if success > 0:
            print(t("cmd.upgrade.done", count=success))
