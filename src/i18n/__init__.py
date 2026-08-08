'''
i18n 模块 — 国际化支持

用法：
    from src.i18n import init_locale, t

    init_locale()           # 根据环境自动检测
    # 或
    init_locale("zh_CN")    # 手动指定

    print(t("error.something", name="xxx"))
'''

from __future__ import annotations

import json
import locale
import os

from src.jsonc import load as jsonc_load

# 模块级消息字典
_messages: dict[str, str] = {}
_current_locale: str = "en"

# 支持的语言列表
_SUPPORTED = {"en", "zh_CN", "zh_TW"}

# 打包路径
_HERE = os.path.dirname(os.path.abspath(__file__))


def detect_locale() -> str:
    """检测用户语言环境。

    优先级：TTM_LANG 环境变量 → LANG/LC_ALL → 兜底 'en'
    """
    # 1. 用户手动指定
    env_lang = os.environ.get("TTM_LANG", "").strip()
    if env_lang:
        if env_lang in _SUPPORTED:
            return env_lang
        # zh_TW 常见别名
        if env_lang in ("zh_HANT", "zh_Hant", "zh-hant"):
            return "zh_TW"
        # zh_CN 常见别名
        if env_lang in ("zh_HANS", "zh_Hans", "zh-hans", "zh"):
            return "zh_CN"

    # 2. 系统 LANG / LC_ALL
    sys_lang = ""
    for var in ("LANG", "LC_ALL"):
        val = os.environ.get(var, "")
        if val:
            sys_lang = val
            break

    if sys_lang:
        sys_lang = sys_lang.lower()
        if "zh_tw" in sys_lang or "zh_hant" in sys_lang:
            return "zh_TW"
        if "zh_cn" in sys_lang or "zh_hans" in sys_lang or sys_lang.startswith("zh"):
            return "zh_CN"
        if "zh_hk" in sys_lang:
            return "zh_TW"  # 香港繁体
        if sys_lang.startswith("en"):
            return "en"

    # 3. locale 模块
    try:
        loc = locale.getdefaultlocale()
        if loc and loc[0]:
            l = loc[0].lower()
            if "zh_tw" in l or "zh_hant" in l:
                return "zh_TW"
            if "zh_cn" in l or "zh_hans" in l or l.startswith("zh"):
                return "zh_CN"
    except Exception:
        pass

    # 4. 兜底
    return "en"


def init_locale(loc: str | None = None):
    """初始化翻译。调用一次，在主程序早期调用。

    Args:
        loc: 语言代码，None 表示自动检测
    """
    global _messages, _current_locale

    if loc is None:
        loc = detect_locale()

    if loc not in _SUPPORTED:
        loc = "en"

    _current_locale = loc
    _messages = _load(loc)


def t(msg_key: str, **kwargs) -> str:
    """获取翻译字符串。

    Args:
        msg_key: 翻译键，如 "error.theme_not_found"
        **kwargs: 用于 format() 的替换参数

    Returns:
        翻译后的字符串。找不到 key 时返回 key 本身（便于发现漏翻）。
    """
    s = _messages.get(msg_key, msg_key)
    if kwargs:
        try:
            s = s.format(**kwargs)
        except KeyError:
            pass
    return s


def get_locale() -> str:
    """返回当前语言代码。"""
    return _current_locale


def i18n_field(value, locale: str | None = None):
    """Resolve an i18n-aware field.

    If *value* is a dict with a "default" key, return the value for *locale*
    (falling back to "default"). Otherwise return *value* as-is.

    This allows fields like `description` and `themes[].name` to optionally
    carry per-language translations while staying backward-compatible with
    plain strings.
    """
    if isinstance(value, dict) and "default" in value:
        loc = locale or _current_locale
        return value.get(loc, value.get("default", ""))
    return value


def _load(loc: str) -> dict[str, str]:
    path = os.path.join(_HERE, f"{loc}.jsonc")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return jsonc_load(f)
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        return {}
