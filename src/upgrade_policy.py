'''
Upgrade Policy — 版本检查与升级策略的抽象接口与实现

每个 policy 负责一种上游平台的完整升级流程：
  1. check           — 检查是否有新版本
  2. get_download_url — 获取下载地址（仅 HTTP 类策略）
  3. upgrade         — 执行升级（下载解压 / git pull 等）

通过工厂函数 get_upgrade_policy(name) 获取对应实例。
'''

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
import urllib.error
from abc import ABC, abstractmethod


class UpgradePolicy(ABC):
    """版本检查与升级策略的抽象接口。"""

    @abstractmethod
    def check(self, check_url: str, current_version: str,
              repo_dir: str | None = None,
              branch: str | None = None,
              download_url: str | None = None) -> str | False | None:
        """检查是否有新版本。

        Args:
            check_url:      上游检查 URL（HTTP API 地址或 git remote URL）
            current_version: 当前安装的版本号
            repo_dir:       本地安装目录（git 策略需要）
            branch:         目标分支，None 表示自动检测（git 策略）
            download_url:   下载地址模板（http 策略需要）

        Returns:
            str:   最新版本号（有新版本）
            False: 当前已是最新
            None:  检查失败
        """
        ...

    def get_download_url(self, check_url: str) -> str | None:
        """返回最新版本的下载地址。默认返回 None。"""
        return None

    def upgrade(self, check_url: str, current_version: str,
                target_dir: str,
                branch: str | None = None,
                download_url: str | None = None) -> bool:
        """执行升级，将最新版本安装到 target_dir。

        子类应覆盖此方法以实现平台特定的升级流程。
        默认返回 False。
        """
        return False

    @staticmethod
    def _version_newer(current: str, latest: str) -> bool:
        """比较两个版本号字符串 (e.g. 'v2.6.5' vs 'v2.7.0')。"""

        def _parse(v: str) -> tuple:
            v = v.lstrip("vV")
            parts = []
            for p in v.split("."):
                try:
                    parts.append(int(p))
                except ValueError:
                    parts.append(0)
            while len(parts) < 3:
                parts.append(0)
            return tuple(parts)

        return _parse(latest) > _parse(current)

    @staticmethod
    def _compute_sha256(filepath: str) -> str:
        """计算文件的 SHA-256 哈希值（hex 字符串）。"""
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def _download_and_extract(download_url: str, target_dir: str,
                              expected_sha256: str = "") -> bool:
        """下载压缩包，校验 sha256，解压后替换 target_dir。

        如果提供了 expected_sha256，下载完成后先校验；校验失败返回 False。
        """
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                tmp_path = tmp.name

            req = urllib.request.Request(download_url)
            req.add_header("User-Agent", "typora-theme-manager")
            with urllib.request.urlopen(req, timeout=120) as resp:
                with open(tmp_path, "wb") as f:
                    f.write(resp.read())

            # ---- SHA-256 校验 ----
            if expected_sha256:
                actual = UpgradePolicy._compute_sha256(tmp_path)
                if actual.lower() != expected_sha256.lower():
                    return False

            # Extract to a staging dir alongside target_dir to avoid
            # cross-directory permission issues on macOS.
            parent = os.path.dirname(target_dir)
            os.makedirs(parent, exist_ok=True)
            staging = tempfile.mkdtemp(dir=parent, prefix=".ttm-staging-")

            try:
                if download_url.endswith(".zip"):
                    import zipfile
                    with zipfile.ZipFile(tmp_path, "r") as zf:
                        zf.extractall(staging)
                else:
                    with tarfile.open(tmp_path, "r:gz") as tar:
                        tar.extractall(staging)

                # Unwrap single top-level directory (GitHub-style archives)
                entries = os.listdir(staging)
                source_dir = (
                    os.path.join(staging, entries[0])
                    if len(entries) == 1 else staging
                )

                # Atomic swap: remove old, rename new
                old = target_dir + ".old" if os.path.exists(target_dir) else None
                if old:
                    os.rename(target_dir, old)
                try:
                    os.rename(source_dir, target_dir)
                except OSError:
                    # rename across filesystems → fall back to copytree
                    if os.path.exists(target_dir):
                        shutil.rmtree(target_dir)
                    shutil.copytree(source_dir, target_dir, copy_function=shutil.copy)
            finally:
                shutil.rmtree(staging, ignore_errors=True)
                if old and os.path.exists(old):
                    shutil.rmtree(old, ignore_errors=True)

            return True
        except Exception:
            return False
        finally:
            if tmp_path is not None and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass


class GithubReleasePolicy(UpgradePolicy):
    """GitHub Releases 升级策略。

    通过 GitHub Releases API 获取最新版本信息和下载地址。
    升级时不校验 sha256，因为下载地址和版本号都来自同一 HTTPS API 响应，
    无需额外校验。
    """

    def check(self, check_url: str, current_version: str,
              repo_dir: str | None = None,
              branch: str | None = None,
              download_url: str | None = None) -> str | False | None:
        data = self._fetch_release(check_url)
        if data is None:
            return None

        latest = data.get("tag_name", "")
        if not latest:
            return None

        return latest if self._version_newer(current_version, latest) else False

    def get_download_url(self, check_url: str) -> str | None:
        """从 GitHub Release 响应中取下载地址。

        优先使用 assets 中的 browser_download_url（直连），
        否则使用 GitHub 自动生成的 tarball_url / zipball_url。
        """
        data = self._fetch_release(check_url)
        if data is None:
            return None
        return self._resolve_download_url(data)

    def upgrade(self, check_url: str, current_version: str,
                target_dir: str,
                branch: str | None = None,
                download_url: str | None = None) -> bool:
        """从 GitHub Release 下载压缩包并解压。

        sha256 不校验 — 下载地址和版本号都来自同一 GitHub API 响应，
        不存在独立的校验来源。
        """
        data = self._fetch_release(check_url)
        if data is None:
            return False

        dl_url = self._resolve_download_url(data)
        if not dl_url:
            return False

        return self._download_and_extract(dl_url, target_dir)

    # ---- internal ----

    @staticmethod
    def _resolve_download_url(data: dict) -> str | None:
        """从 release JSON 中取下载地址。

        优先使用 assets 中的 browser_download_url，否则使用 tarball_url。
        """
        assets = data.get("assets", [])
        for a in assets:
            url = a.get("browser_download_url", "")
            if url.endswith(".zip") or url.endswith(".tar.gz"):
                return url
        if assets:
            return assets[0].get("browser_download_url") or None

        return data.get("tarball_url") or data.get("zipball_url") or None

    @staticmethod
    def _fetch_release(check_url: str) -> dict | None:
        """调用 GitHub Releases API 获取最新 release 的 JSON。"""
        try:
            req = urllib.request.Request(check_url)
            req.add_header("Accept", "application/vnd.github+json")
            req.add_header("User-Agent", "typora-theme-manager")
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError,
                json.JSONDecodeError, OSError, ValueError):
            return None


class GitUpgradePolicy(UpgradePolicy):
    """Git 升级策略。

    通过 git 命令检查远程仓库更新、拉取最新代码。

    theme 的 upgrade 配置示例::

        "upgrade": {
            "policy": "git",
            "check": "https://github.com/user/repo",  // 可选：git remote URL
            "branch": "main"                           // 可选：目标分支
        }

    未配置 branch 时，自动检测当前仓库所在分支。
    """

    def check(self, check_url: str, current_version: str,
              repo_dir: str | None = None,
              branch: str | None = None,
              download_url: str | None = None) -> str | False | None:
        """检查远程是否有新提交/新 tag。"""
        if not repo_dir or not os.path.isdir(os.path.join(repo_dir, ".git")):
            return None

        # 确定分支
        actual_branch = branch or self._detect_branch(repo_dir)
        if not actual_branch:
            return None

        # 拉取远程
        if not self._git_fetch(repo_dir):
            return None

        # 优先按 tag 比较（有语义版本号时）
        latest_tag = self._latest_tag(repo_dir)
        if latest_tag and current_version:
            if self._version_newer(current_version, latest_tag):
                return latest_tag
            # 当前 tag 已是最新，再检查分支是否有新提交
            if not self._branch_has_updates(repo_dir, actual_branch):
                return False
            return self._behind_count(repo_dir, actual_branch)

        # 无 tag：比较 HEAD 与远程分支
        if self._branch_has_updates(repo_dir, actual_branch):
            return self._behind_count(repo_dir, actual_branch)
        return False

    def upgrade(self, check_url: str, current_version: str,
                target_dir: str,
                branch: str | None = None,
                download_url: str | None = None) -> bool:
        """通过 git 拉取最新代码。"""
        if not os.path.isdir(os.path.join(target_dir, ".git")):
            return False

        actual_branch = branch or self._detect_branch(target_dir)
        if not actual_branch:
            return False

        if not self._git_fetch(target_dir):
            return False

        # 优先检出最新 tag
        latest_tag = self._latest_tag(target_dir)
        if latest_tag and current_version and self._version_newer(current_version, latest_tag):
            return self._git_checkout(target_dir, latest_tag)

        # 否则切到目标分支并拉取
        if not self._git_checkout(target_dir, actual_branch):
            return False
        return self._git_pull(target_dir, actual_branch)

    def get_download_url(self, check_url: str) -> str | None:
        return None  # Git 策略不使用下载 URL

    # ---- internal ----

    @staticmethod
    def _detect_branch(repo_dir: str) -> str | None:
        """检测仓库当前所在分支。"""
        try:
            r = subprocess.run(
                ["git", "-C", repo_dir, "rev-parse", "--abbrev-ref", "HEAD"],
                capture_output=True, text=True, timeout=10,
            )
            b = r.stdout.strip()
            # detached HEAD → 尝试用远程默认分支
            if b == "HEAD":
                r2 = subprocess.run(
                    ["git", "-C", repo_dir, "remote", "show", "origin"],
                    capture_output=True, text=True, timeout=10,
                )
                for line in r2.stdout.splitlines():
                    if "HEAD branch:" in line:
                        return line.split(":")[-1].strip()
                return None
            return b if b else None
        except Exception:
            return None

    @staticmethod
    def _git_fetch(repo_dir: str) -> bool:
        """git fetch --tags --prune。"""
        try:
            subprocess.run(
                ["git", "-C", repo_dir, "fetch", "--tags", "--prune"],
                check=True, capture_output=True, text=True, timeout=60,
            )
            return True
        except Exception:
            return False

    @staticmethod
    def _latest_tag(repo_dir: str) -> str | None:
        """获取仓库最新的 tag（按版本排序）。"""
        try:
            r = subprocess.run(
                ["git", "-C", repo_dir, "tag", "--sort=-v:refname"],
                capture_output=True, text=True, timeout=10,
            )
            tags = [t.strip() for t in r.stdout.splitlines() if t.strip()]
            return tags[0] if tags else None
        except Exception:
            return None

    @staticmethod
    def _branch_has_updates(repo_dir: str, branch: str) -> bool:
        """HEAD 与 origin/<branch> 之间是否有新提交。"""
        try:
            r = subprocess.run(
                ["git", "-C", repo_dir, "rev-list", "--count",
                 "HEAD..origin/{}".format(branch)],
                capture_output=True, text=True, timeout=10,
            )
            return int(r.stdout.strip()) > 0
        except Exception:
            return False

    @staticmethod
    def _behind_count(repo_dir: str, branch: str) -> str:
        """返回落后远程的提交数（用作展示的版本字符串）。"""
        try:
            r = subprocess.run(
                ["git", "-C", repo_dir, "rev-list", "--count",
                 "HEAD..origin/{}".format(branch)],
                capture_output=True, text=True, timeout=10,
            )
            count = int(r.stdout.strip())
            return "{} commit(s)".format(count)
        except Exception:
            return "new"

    @staticmethod
    def _git_checkout(repo_dir: str, ref: str) -> bool:
        """git checkout <ref>。"""
        try:
            subprocess.run(
                ["git", "-C", repo_dir, "checkout", ref],
                check=True, capture_output=True, text=True, timeout=30,
            )
            return True
        except Exception:
            return False

    @staticmethod
    def _git_pull(repo_dir: str, branch: str) -> bool:
        """git pull --ff-only origin <branch>。"""
        try:
            subprocess.run(
                ["git", "-C", repo_dir, "pull", "--ff-only", "origin", branch],
                check=True, capture_output=True, text=True, timeout=60,
            )
            return True
        except Exception:
            return False


class HttpUpgradePolicy(UpgradePolicy):
    """纯 HTTP 升级策略。

    通过 HTTP GET 获取版本信息，下载压缩包并解压安装。
    不依赖 GitHub / GitLab 等平台 API，适用于任何可 HTTP 访问的源。

    theme 的 upgrade 配置示例::

        "upgrade": {
            "policy": "http",
            "check": "https://example.com/version.json",
            "download": "https://example.com/releases/{version}.tar.gz"
        }

    check URL 响应格式（支持两种）:

        1. JSON — 至少包含 ``version`` 字段，可选 ``download``、``sha256`` 字段::

               {"version": "v2.0.0", "download": "...", "sha256": "abc123..."}

        2. 纯文本 — 直接就是版本号::

               v2.0.0

    下载地址解析优先级：

        1. check 响应中的 ``download`` 字段
        2. theme 配置中的 ``download`` 模板，``{version}`` 会被替换为实际版本号
    """

    def check(self, check_url: str, current_version: str,
              repo_dir: str | None = None,
              branch: str | None = None,
              download_url: str | None = None) -> str | False | None:
        """HTTP GET check_url，解析版本号并与当前版本比较。"""
        if not check_url:
            return None

        resp = self._http_get_json(check_url)
        if resp is None:
            return None

        latest = self._extract_version(resp)
        if not latest:
            return None

        return latest if self._version_newer(current_version, latest) else False

    def upgrade(self, check_url: str, current_version: str,
                target_dir: str,
                branch: str | None = None,
                download_url: str | None = None) -> bool:
        """下载并解压到 target_dir，自动校验 sha256（如果 check 响应中包含）。"""
        if not check_url and not download_url:
            return False

        latest_ver = ""
        expected_sha256 = ""

        # 1. 尝试从 check URL 获取下载地址和 sha256
        if check_url:
            resp = self._http_get_json(check_url)
            if resp is not None:
                latest_ver = self._extract_version(resp) or ""
                expected_sha256 = self._extract_sha256(resp)
                dl = self._resolve_download(resp, latest_ver, download_url)
                if dl:
                    return self._download_and_extract(dl, target_dir, expected_sha256)

        # 2. 降级：直接用 download 模板 + 当前版本号
        if download_url:
            dl = download_url.replace("{version}", current_version)
            return self._download_and_extract(dl, target_dir, expected_sha256)

        return False

    def get_download_url(self, check_url: str) -> str | None:
        """从 check URL 响应中提取下载地址。"""
        if not check_url:
            return None
        resp = self._http_get_json(check_url)
        if resp is None:
            return None
        return self._resolve_download(resp, "", None)

    # ---- internal ----

    @staticmethod
    def _http_get_json(url: str) -> dict | str | None:
        """HTTP GET，尝试解析为 JSON，失败则返回原始文本。"""
        try:
            req = urllib.request.Request(url)
            req.add_header("User-Agent", "typora-theme-manager")
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8")
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return raw.strip()
        except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
            return None

    @staticmethod
    def _extract_version(resp: dict | str) -> str | None:
        """从响应中提取版本号。

        - dict: 取 ``version`` 或 ``tag_name`` 字段
        - str:  直接作为版本号
        """
        if isinstance(resp, dict):
            return resp.get("version") or resp.get("tag_name") or None
        if isinstance(resp, str) and resp:
            return resp.strip()
        return None

    @staticmethod
    def _extract_sha256(resp: dict | str) -> str:
        """从响应中提取 sha256 校验值。"""
        if isinstance(resp, dict):
            return resp.get("sha256") or resp.get("checksum") or ""
        return ""

    @staticmethod
    def _resolve_download(resp: dict | str, version: str,
                          download_template: str | None) -> str | None:
        """解析下载地址。

        优先级: check 响应的 download 字段 > download 模板替换。
        """
        # check 响应里直接带了 download URL
        if isinstance(resp, dict):
            dl = resp.get("download") or resp.get("tarball_url") or resp.get("zipball_url")
            if dl:
                return dl

        # 用模板 + 版本号拼接
        if download_template and version:
            return download_template.replace("{version}", version)

        return None


# ---- Policy 注册表 ----

_POLICIES: dict[str, UpgradePolicy] = {
    "github-release": GithubReleasePolicy(),
    "git": GitUpgradePolicy(),
    "http": HttpUpgradePolicy(),
}


def get_upgrade_policy(policy_name: str) -> UpgradePolicy | None:
    """根据策略名获取对应的 UpgradePolicy 实例。"""
    return _POLICIES.get(policy_name)
