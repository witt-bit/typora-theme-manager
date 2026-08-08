import os
import sys

from .command import Command, TYPORA_THEMES_INSTALL_DIR, TYPORA_THEMES_DIR
from src.i18n import t
from src.upgrade_policy import get_upgrade_policy, UpgradePolicy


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
            ids = [a.id for _, a in self.get_all_theme_assets()]
            print(t("error.available_themes", names=" ".join(ids)))
            sys.exit(1)

        theme_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, asset.id)
        pkg_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, pkg.name)

        # ---- Download if not present ----
        if not os.path.exists(pkg_dir):
            self._download(pkg, pkg_dir)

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

    @staticmethod
    def _download(pkg, target_dir):
        """Download the theme package.

        优先通过 upgrade policy 获取最新版本（适用于 JSON 中声明的版本不是最新的情况），
        如果 policy 不可用或已是最新，则从 source.url 下载并校验 sha256。
        """
        os.makedirs(os.path.dirname(target_dir), exist_ok=True)

        # 1. 尝试通过 upgrade policy 获取最新版本
        policy = get_upgrade_policy(pkg.upgrade_policy)
        if policy is not None:
            result = policy.check(pkg.upgrade_check, pkg.version)
            if isinstance(result, str) and result:
                # 有新版本 — 通过 policy 下载（不校验 sha256，
                # 因为 JSON 中的 source.sha256 属于旧版本）
                print(t("cmd.install.downloading_latest",
                        name=pkg.name, version=result))
                if policy.upgrade(pkg.upgrade_check, pkg.version, target_dir,
                                  branch=pkg.upgrade_branch or None,
                                  download_url=pkg.upgrade_download or None):
                    return
                print(t("cmd.install.policy_failed", name=pkg.name))
                # 降级到 source.url

        # 2. 降级：从 source.url 下载并校验 sha256
        if not pkg.source_url:
            print(t("cmd.install.no_source", name=pkg.name))
            sys.exit(1)

        print(t("cmd.install.downloading", url=pkg.source_url))

        if not UpgradePolicy._download_and_extract(
            pkg.source_url, target_dir, pkg.source_sha256,
        ):
            if pkg.source_sha256:
                print(t("cmd.install.sha256_mismatch", name=pkg.name))
            else:
                print(t("cmd.install.download_failed", name=pkg.name))
            sys.exit(1)
