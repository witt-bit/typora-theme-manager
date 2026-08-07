import os
import sys

from .command import Command, TYPORA_THEMES_INSTALL_DIR, TYPORA_THEMES_DIR
from src.i18n import t


class InstallCommand(Command):
    """Install a specific theme variant by ID."""

    def register(self, subparsers):
        p = subparsers.add_parser("install", help=t("cmd.install.help"))
        p.add_argument("theme_id", help=t("cmd.install.arg_theme"))

    def match_command(self) -> bool:
        return self.get_command_name() == "install"

    def execute_internal(self, args):
        theme_id = args.theme_id
        pkg, asset = self.get_theme_info(theme_id)
        if asset is None:
            print(t("error.theme_not_found", name=theme_id))
            # list available IDs
            ids = [a.id for _, a in self.get_all_theme_assets()]
            print(t("error.available_themes", names=" ".join(ids)))
            sys.exit(1)

        theme_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, asset.id)
        if not os.path.exists(theme_dir):
            print(t("error.theme_dir_missing", dir=theme_dir))
            sys.exit(1)

        print(t("cmd.install.installing", name=asset.name))

        os.makedirs(TYPORA_THEMES_DIR, exist_ok=True)

        # Symlink CSS files
        for root, _, files in os.walk(theme_dir):
            for file in files:
                if file.endswith(".css"):
                    src = os.path.join(root, file)
                    dst = os.path.join(TYPORA_THEMES_DIR, file)
                    if os.path.exists(dst) or os.path.islink(dst):
                        os.unlink(dst)
                    os.symlink(src, dst)
                    print(t("cmd.install.linked", src=src, dst=dst))

        # Symlink theme subdirectory
        theme_subdir = os.path.join(theme_dir, asset.id)
        if os.path.exists(theme_subdir):
            dst_dir = os.path.join(TYPORA_THEMES_DIR, asset.id)
            if os.path.exists(dst_dir) or os.path.islink(dst_dir):
                if os.path.isdir(dst_dir) and not os.path.islink(dst_dir):
                    import shutil
                    shutil.rmtree(dst_dir)
                else:
                    os.unlink(dst_dir)
            os.symlink(theme_subdir, dst_dir)
            print(t("cmd.install.linked", src=theme_subdir, dst=dst_dir))

        print(t("cmd.install.success", name=asset.name))
