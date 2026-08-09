import os
import sys

from .command import Command, TYPORA_THEMES_INSTALL_DIR, TYPORA_THEMES_DIR
from src.i18n import t
from src.upgrade_policy import get_upgrade_policy, UpgradePolicy


class InstallCommand(Command):
    """Install theme variant(s) by ID, or an entire package with --package."""

    def register(self, subparsers):
        p = subparsers.add_parser("install", help=t("cmd.install.help"))
        p.add_argument("theme_id", help=t("cmd.install.arg_theme"))
        p.add_argument("--package", action="store_true",
                       help=t("cmd.install.arg_package"))

    def match_command(self) -> bool:
        return self.get_command_name() == "install"

    def execute_internal(self, args):
        target = args.theme_id

        # --package mode: install every variant in the named package
        if args.package:
            pkg = self.find_package_by_name(target)
            if pkg is None:
                print(t("error.package_not_found", name=target))
                matches = self.fuzzy_find_packages(target)
                if matches:
                    print(t("error.did_you_mean", names="\n  - ".join([""] + matches)))
                sys.exit(1)

            print(t("cmd.install.package_header", name=pkg.name,
                    count=len(pkg.themes)))
            print()

            # Download once, then symlink all CSS files in one pass
            pkg_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, pkg.name)
            if not os.path.exists(pkg_dir):
                self._download(pkg, pkg_dir)
                if not os.path.exists(pkg_dir):
                    print(t("error.theme_dir_missing", dir=pkg_dir))
                    sys.exit(1)

            self._install_package(pkg, pkg_dir)
            return

        # Single-variant mode (default)
        pkg, asset = self.get_theme_info(target)
        if asset is None:
            print(t("error.theme_not_found", name=target))
            sys.exit(1)

        pkg_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, pkg.name)
        if not os.path.exists(pkg_dir):
            self._download(pkg, pkg_dir)
            if not os.path.exists(pkg_dir):
                print(t("error.theme_dir_missing", dir=pkg_dir))
                sys.exit(1)

        self._install_asset(pkg, asset)

    # ---- internal helpers ----

    def _install_package(self, pkg, pkg_dir):
        """Install every variant in a package — one pass over the directory.

        Walks the package directory once, symlinks every .css file found,
        and prints per-variant summary lines.  Avoids the duplication that
        would happen when calling _install_asset for each variant on a flat
        package.
        """
        os.makedirs(TYPORA_THEMES_DIR, exist_ok=True)

        # Build {css_basename: asset} for quick lookup
        css_map = {a.css: a for a in pkg.themes}
        seen = set()

        for root, _, files in os.walk(pkg_dir):
            for file in files:
                if not file.endswith(".css"):
                    continue
                if file in seen:
                    continue
                seen.add(file)

                src = os.path.join(root, file)
                dst = os.path.join(TYPORA_THEMES_DIR, file)
                if os.path.exists(dst) or os.path.islink(dst):
                    os.unlink(dst)
                os.symlink(src, dst)

                # Label with the matching variant name if we know it
                asset = css_map.get(file)
                label = asset.name if asset else file
                print(t("cmd.install.linked_css", file=file, name=label))

        # Print per-variant success
        for asset in pkg.themes:
            if asset.css in seen:
                print(t("cmd.install.success", name=asset.name))
            else:
                print(t("cmd.install.css_missing", name=asset.name,
                        css=asset.css))

        print()

    def _install_asset(self, pkg, asset):
        """Install a single theme variant — symlink its CSS file and subdir.

        Only symlinks asset.css and any variant-specific subdirectory.
        Does NOT symlink sibling variant CSS files from the package directory.
        """
        variant_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, asset.id)
        pkg_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, pkg.name)

        # 1. Find and symlink the variant's CSS file
        css_path = None
        for d in (variant_dir, pkg_dir):
            candidate = os.path.join(d, asset.css)
            if os.path.isfile(candidate):
                css_path = candidate
                break

        if css_path is None:
            print(t("cmd.install.css_missing", name=asset.name, css=asset.css))
            return

        print(t("cmd.install.installing", name=asset.name))
        os.makedirs(TYPORA_THEMES_DIR, exist_ok=True)

        dst = os.path.join(TYPORA_THEMES_DIR, asset.css)
        if os.path.exists(dst) or os.path.islink(dst):
            os.unlink(dst)
        os.symlink(css_path, dst)
        print(t("cmd.install.linked", src=css_path, dst=dst))

        # 2. Link variant subdirectory if it exists (may contain fonts etc.)
        for d in (variant_dir, pkg_dir):
            theme_subdir = os.path.join(d, asset.id)
            if os.path.isdir(theme_subdir):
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
        print()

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
