'''
Upgrade Policy — 版本检查策略的抽象接口与实现

每个 policy 负责一种上游 version-check 策略（GitHub Release、GitLab Release 等）。
通过工厂函数 get_upgrade_policy(name) 获取对应实例。
'''

from __future__ import annotations

from abc import ABC, abstractmethod
import json
import urllib.request
import urllib.error


class UpgradePolicy(ABC):
    """版本检查策略的抽象接口。

    Returns:
        str:  最新版本号，表示有可升级版本
        False: 当前已是最新
        None:  检查失败（网络错误、响应格式异常等）
    """

    @abstractmethod
    def check(self, check_url: str, current_version: str) -> str | False | None:
        ...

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


class GithubReleasePolicy(UpgradePolicy):
    """通过 GitHub Releases API 检查最新版本。"""

    def check(self, check_url: str, current_version: str) -> str | False | None:
        try:
            req = urllib.request.Request(check_url)
            req.add_header("Accept", "application/vnd.github+json")
            req.add_header("User-Agent", "typora-theme-manager")
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                latest = data.get("tag_name", "")
        except (urllib.error.URLError, urllib.error.HTTPError,
                json.JSONDecodeError, OSError, ValueError):
            return None

        if not latest:
            return None

        return latest if self._version_newer(current_version, latest) else False


# ---- Policy 注册表 ----

_POLICIES: dict[str, UpgradePolicy] = {
    "github-release": GithubReleasePolicy(),
    # 未来扩展:
    # "gitlab-release": GitlabReleasePolicy(),
    # "gitee-release": GiteeReleasePolicy(),
}


def get_upgrade_policy(policy_name: str) -> UpgradePolicy | None:
    """根据策略名获取对应的 UpgradePolicy 实例。"""
    return _POLICIES.get(policy_name)
