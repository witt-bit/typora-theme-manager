import os
import sys

from .command import Command, TYPORA_THEMES_INSTALL_DIR, TYPORA_THEMES_DIR
from src.i18n import t


class UninstallCommand(Command):
    """Uninstall a specific theme variant by ID."""

    def register(self, subparsers):
        p = subparsers.add_parser("uninstall", help=t("cmd.uninstall.help"))
        p.add_argument("theme_id", help=t("cmd.uninstall.arg_theme"))

    def match_command(self) -> bool:
        return self.get_command_name() == "uninstall"

    def execute_internal(self, args):
        theme_id = args.theme_id
        pkg, asset = self.get_theme_info(theme_id)
        if asset is None:
            print(t("error.theme_not_found", name=theme_id))
            ids = [a.id for _, a in self.get_all_theme_assets()]
            print(t("error.available_themes", names=" ".join(ids)))
            sys.exit(1)

        theme_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, asset.id)
        if not os.path.exists(theme_dir):
            print(t("error.theme_dir_missing", dir=theme_dir))
            sys.exit(1)

        print(t("cmd.uninstall.uninstalling", name=asset.name))

        os.makedirs(TYPORA_THEMES_DIR, exist_ok=True)

        # Remove symlinks for CSS files
        for root, _, files in os.walk(theme_dir):
            for file in files:
                if file.endswith(".css"):
                    src = os.path.join(root, file)
                    dst = os.path.join(TYPORA_THEMES_DIR, file)
                    if os.path.islink(dst) and os.readlink(dst) == src:
                        os.unlink(dst)
                        print(t("cmd.uninstall.removed", path=dst))

        # Remove symlink for theme subdirectory
        theme_subdir = os.path.join(theme_dir, asset.id)
        if os.path.exists(theme_subdir):
            dst_dir = os.path.join(TYPORA_THEMES_DIR, asset.id)
            if os.path.islink(dst_dir) and os.readlink(dst_dir) == theme_subdir:
                os.unlink(dst_dir)
                print(t("cmd.uninstall.removed", path=dst_dir))

        print(t("cmd.uninstall.success", name=asset.name))
