# typora-theme-manager

> [English](README.md) · [简体中文](README.zh_CN.md)

一個命令列下的 [Typora](https://typora.io) 主題管理工具，靈感來自 Homebrew 的 Formula 模式——安裝、解除安裝、檢視和校驗 Typora 主題。

## 這是什麼

typora-theme-manager 讓你能在命令列下管理 Typora 主題。每個主題以獨立的 JSON（或 JSONC）檔案存放在 `themes/` 目錄下，方便新增、審查和版本管理，就像 Homebrew 的 Formula。

## 功能

- **安裝/解除安裝** 主題（以主題變體 ID 為粒度）
- **列出** 所有主題及其安裝狀態、可升級版本
- **校驗** 主題定義檔案的合法性
- **多語言**：英語、簡體中文、繁體中文，自動偵測或透過 `TTM_LANG` 指定
- **零第三方依賴**：僅使用 Python 標準庫
- **JSONC 支援**：主題檔案中可使用 `//` 註釋和尾逗號

## 環境要求

- Python 3.9+
- 已安裝 [Typora](https://typora.io)

## 安裝

```bash
git clone https://github.com/witt-bit/typora-theme-manager.git
cd typora-theme-manager
```

無需 `pip install`，無需虛擬環境。

### PATH（可選）

將倉庫目錄添加到 `PATH` 後，可在任意位置使用 `ttm` 快捷命令：

```bash
# Linux / macOS — 添加到 ~/.bashrc 或 ~/.zshrc
export PATH="$PATH:/path/to/typora-theme-manager"

# Windows (PowerShell) — 添加到 $PROFILE
$env:Path += ";C:\path\to\typora-theme-manager"
```

包裝腳本會自動探測你的 Python 3 安裝路徑：
- `ttm` — Linux / macOS (bash)
- `ttm.cmd` — Windows CMD
- `ttm.ps1` — Windows PowerShell

## 用法

```bash
# 列出所有主題
ttm list

# 安裝主題（使用變體 ID）
ttm install phycats

# 解除安裝
ttm uninstall phycats

# 校驗所有主題檔案
ttm validate

# 校驗指定檔案
ttm validate themes/my-theme.jsonc

# 檢查並升級已安裝的主題
ttm upgrade

# 自動升級（無需確認）
ttm upgrade --no-confirm

# 切換語言
TTM_LANG=en ttm list
TTM_LANG=zh_TW ttm list
```

## 主題檔案格式

主題檔案放在 `themes/` 目錄下，JSON 格式（也支援 JSONC，可使用 `//` 註釋和尾逗號）。每個檔案描述一個主題套件，可包含多個變體。

```jsonc
{
    // 套件元資料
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

    // 主題變體 — 每個變體擁有全域唯一的 id
    "themes": [
        {
            "id": "phycats",               // 安裝/解除安裝時使用的識別碼
            "name": {
                "default": "Phycat",
                "zh_CN": "Phycat",
                "zh_TW": "Phycat"
            },
            "css": "phycats.css"          // 主題倉庫中 CSS 檔案的相對路徑
        }
    ],

    "fonts": [],
    "upgrade": {
        "check": "https://api.github.com/repos/sumruler/typora-theme-phycat/releases/latest",
        "policy": "github-release"
    }
}
```

### 關鍵規則

| 欄位 | 必填 | 說明 |
|------|------|------|
| `name` | 是 | 套件識別碼 |
| `description` | 是 | 字串或 i18n 物件 `{"default": "...", "zh_TW": "..."}` |
| `themes[].id` | 是 | 全域唯一的安裝識別碼 |
| `themes[].name` | 是 | 字串或 i18n 物件 |
| `themes[].css` | 是 | 主題來源中的 CSS 檔案路徑 |
| `source.url` | 是 | 目前版本的下載位址。`${version}` 會被替換為 `version` 欄位的值。 |
| `source.sha256` | 是 | SHA-256 校驗碼，用於完整性驗證 |
| `upgrade.policy` | 是 | 取值：`github-release`、`git`、`http` |

## 貢獻主題

1. 在 `themes/` 目錄下建立 `.jsonc`檔案，依上述格式撰寫
2. 執行 `python3 typora-theme-manager.py validate` 檢查檔案
3. 提交 PR

## 專案結構

```
typora-theme-manager/
├── typora-theme-manager.py      # 入口檔案
├── themes.schema.json           # 校驗用的 JSON Schema
├── themes/                      # 主題定義檔案
│   └── *.jsonc
└── src/
    ├── jsonc.py                 # 輕量 JSONC 解碼器
    ├── typora_theme.py          # 資料模型
    ├── upgrade_policy.py        # 升級檢查策略
    ├── schema_validator.py      # Schema 校驗器
    ├── i18n/                    # 翻譯檔案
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

## 授權條款

MIT
