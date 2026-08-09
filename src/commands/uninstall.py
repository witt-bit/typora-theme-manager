import os
import sys

from .command import Command, TYPORA_THEMES_INSTALL_DIR, TYPORA_THEMES_DIR
from src.i18n import t


class UninstallCommand(Command):
    """Uninstall theme variant(s) by ID, or an entire package with --package."""

    def register(self, subparsers):
        p = subparsers.add_parser("uninstall", help=t("cmd.uninstall.help"))
        p.add_argument("theme_id", help=t("cmd.uninstall.arg_theme"))
        p.add_argument("--package", action="store_true",
                       help=t("cmd.uninstall.arg_package"))

    def match_command(self) -> bool:
        return self.get_command_name() == "uninstall"

    def execute_internal(self, args):
        target = args.theme_id

        # --package mode: uninstall every variant in the named package
        if args.package:
            pkg = self.find_package_by_name(target)
            if pkg is None:
                print(t("error.package_not_found", name=target))
                matches = self.fuzzy_find_packages(target)
                if matches:
                    print(t("error.did_you_mean", names="\n  - ".join([""] + matches)))
                sys.exit(1)

            print(t("cmd.uninstall.package_header", name=pkg.name,
                    count=len(pkg.themes)))
            print()

            self._uninstall_package(pkg)
            return

        # Single-variant mode (default)
        pkg, asset = self.get_theme_info(target)
        if asset is None:
            print(t("error.theme_not_found", name=target))
            sys.exit(1)

        self._uninstall_asset(pkg, asset)

    # ---- internal helpers ----

    def _uninstall_package(self, pkg):
        """Uninstall all variants in a package — one pass.

        Searches both the package directory and each variant directory
        for CSS symlinks, removes them, and prints per-variant results.
        """
        os.makedirs(TYPORA_THEMES_DIR, exist_ok=True)
        css_map = {a.css: a for a in pkg.themes}
        removed = set()
        pkg_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, pkg.name)

        # Search directories: package dir first, then individual variant dirs
        dirs = [pkg_dir]
        for asset in pkg.themes:
            variant_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, asset.id)
            if variant_dir not in dirs:
                dirs.append(variant_dir)

        for d in dirs:
            if not os.path.isdir(d):
                continue
            for root, _, files in os.walk(d):
                for file in files:
                    if not file.endswith(".css"):
                        continue
                    if file in removed:
                        continue
                    src = os.path.join(root, file)
                    dst = os.path.join(TYPORA_THEMES_DIR, file)
                    if os.path.islink(dst) and os.readlink(dst) == src:
                        os.unlink(dst)
                        removed.add(file)
                        asset = css_map.get(file)
                        label = asset.name if asset else file
                        print(t("cmd.uninstall.removed_css",
                                file=file, name=label))

        # Per-variant success messages
        for asset in pkg.themes:
            if asset.css in removed:
                print(t("cmd.uninstall.success", name=asset.name))
        print()

    @staticmethod
    def _uninstall_asset(pkg, asset):
        """Uninstall a single theme variant — remove symlinks.

        Only removes asset.css and any variant-specific subdirectory.
        Does NOT remove sibling variant CSS files.
        """
        variant_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, asset.id)
        pkg_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, pkg.name)

        # 1. Remove the variant's CSS symlink
        # Determine where it was sourced from (same logic as install)
        css_src = None
        for d in (variant_dir, pkg_dir):
            candidate = os.path.join(d, asset.css)
            if os.path.isfile(candidate):
                css_src = candidate
                break

        print(t("cmd.uninstall.uninstalling", name=asset.name))

        os.makedirs(TYPORA_THEMES_DIR, exist_ok=True)

        if css_src:
            dst = os.path.join(TYPORA_THEMES_DIR, asset.css)
            if os.path.islink(dst) and os.readlink(dst) == css_src:
                os.unlink(dst)
                print(t("cmd.uninstall.removed", path=dst))

        # 2. Remove variant subdirectory symlink
        for d in (variant_dir, pkg_dir):
            theme_subdir = os.path.join(d, asset.id)
            if os.path.isdir(theme_subdir):
                dst_dir = os.path.join(TYPORA_THEMES_DIR, asset.id)
                if os.path.islink(dst_dir) and os.readlink(dst_dir) == theme_subdir:
                    os.unlink(dst_dir)
                    print(t("cmd.uninstall.removed", path=dst_dir))

        print(t("cmd.uninstall.success", name=asset.name))
        print()
