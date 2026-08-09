# typora-theme-manager

> [English](README.md) · [繁體中文](README.zh_TW.md)

一个命令行下的 [Typora](https://typora.io) 主题管理工具，灵感来自 Homebrew 的 Formula 模式——安装、卸载、查看和校验 Typora 主题。

## 这是什么

typora-theme-manager 让你能在命令行下管理 Typora 主题。每个主题以独立的 JSON（或 JSONC）文件存放在 `themes/` 目录下，便于添加、审查和版本管理，就像 Homebrew 的 Formula。

## 功能

- **安装/卸载** 主题（以主题变体 ID 为粒度）
- **列出** 所有主题及其安装状态、可升级版本
- **校验** 主题定义文件的合法性
- **多语言**：英语、简体中文、繁體中文，自动检测或通过 `TTM_LANG` 指定
- **零第三方依赖**：仅使用 Python 标准库
- **JSONC 支持**：主题文件中可使用 `//` 注释和尾逗号

## 环境要求

- Python 3.9+
- 已安装 [Typora](https://typora.io)

## 安装

```bash
git clone https://github.com/witt-bit/typora-theme-manager.git
cd typora-theme-manager
```

无需 `pip install`，无需虚拟环境。

### PATH（可选）

将仓库目录添加到 `PATH` 后，可在任意位置使用 `ttm` 快捷命令：

```bash
# Linux / macOS — 添加到 ~/.bashrc 或 ~/.zshrc
export PATH="$PATH:/path/to/typora-theme-manager"

# Windows (PowerShell) — 添加到 $PROFILE
$env:Path += ";C:\path\to\typora-theme-manager"
```

包装脚本会自动探测你的 Python 3 安装路径：
- `ttm` — Linux / macOS (bash)
- `ttm.cmd` — Windows CMD
- `ttm.ps1` — Windows PowerShell

## 用法

```bash
# 列出所有主题
ttm list

# 安装主题（使用变体 ID）
ttm install phycats

# 卸载
ttm uninstall phycats

# 校验所有主题文件
ttm validate

# 校验指定文件
ttm validate themes/my-theme.jsonc

# 检查并升级已安装的主题
ttm upgrade

# 自动升级（无需确认）
ttm upgrade --no-confirm

# 切换语言
TTM_LANG=en ttm list
TTM_LANG=zh_CN ttm list
```

## 主题文件格式

主题文件放在 `themes/` 目录下，JSON 格式（也支持 JSONC，可使用 `//` 注释和尾逗号）。每个文件描述一个主题包，可包含多个变体。

```jsonc
{
    // 包元数据
    "name": "typora-theme-phycat",
    "description": {
        "default": "A clean, elegant Typora theme family",
        "zh_CN": "一套简洁优雅的 Typora 主题",
        "zh_TW": "一套簡潔優雅的 Typora 主題"
    },
    "author": "sumruler",
    "version": "v2.6.5",
    "license": "MIT",
    "license-url": "https://raw.githubusercontent.com/sumruler/typora-theme-phycat/refs/heads/main/LICENSE",
    "home-page": "https://sumruler.github.io/typora-theme-phycat",
    "source": {
        "url": "https://github.com/sumruler/typora-theme-phycat/archive/refs/tags/${version}.tar.gz",
        "sha256": "abc123def4567890abc123def4567890abc123def4567890abc123def4567890"
    },

    // 主题变体 — 每个变体拥有全局唯一的 id
    "themes": [
        {
            "id": "phycats",               // 安装/卸载时使用的标识符
            "name": {
                "default": "Phycat",
                "zh_CN": "Phycat",
                "zh_TW": "Phycat"
            },
            "css": "phycats.css"          // 主题仓库中 CSS 文件的相对路径
        }
    ],

    "fonts": [],
    "upgrade": {
        "check": "https://api.github.com/repos/sumruler/typora-theme-phycat/releases/latest",
        "policy": "github-release"
    }
}
```

### 关键规则

| 字段 | 必填 | 说明 |
|------|------|------|
| `name` | 是 | 包标识符 |
| `description` | 是 | 字符串或 i18n 对象 `{"default": "...", "zh_CN": "..."}` |
| `themes[].id` | 是 | 全局唯一的安装标识符 |
| `themes[].name` | 是 | 字符串或 i18n 对象 |
| `themes[].css` | 是 | 主题源中的 CSS 文件路径 |
| `source.url` | 是 | 当前版本的下载地址。`${version}` 会被替换为 `version` 字段的值。 |
| `source.sha256` | 是 | SHA-256 校验和，用于完整性验证 |
| `upgrade.policy` | 是 | 取值：`github-release`、`git`、`http` |

## 贡献主题

1. 在 `themes/` 目录下创建 `.jsonc`文件，按上述格式编写
2. 运行 `python3 typora-theme-manager.py validate` 检查文件
3. 提交 PR

## 项目结构

```
typora-theme-manager/
├── typora-theme-manager.py      # 入口文件
├── themes.schema.json           # 校验用的 JSON Schema
├── themes/                      # 主题定义文件
│   └── *.jsonc
└── src/
    ├── jsonc.py                 # 轻量 JSONC 解码器
    ├── typora_theme.py          # 数据模型
    ├── upgrade_policy.py        # 升级检查策略
    ├── schema_validator.py      # Schema 校验器
    ├── i18n/                    # 翻译文件
    │   ├── en.jsonc
    │   ├── zh_CN.jsonc
    │   └── zh_TW.jsonc
    └── commands/                # CLI 命令
        ├── command.py
        ├── install.py
        ├── uninstall.py
        ├── list.py
        ├── upgrade.py
        ├── validate.py
        └── help.py
```

## 许可证

MIT
