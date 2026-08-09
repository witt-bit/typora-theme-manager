'''
TyporaTheme — 主题包，包含一个或多个主题变体
ThemeAsset — 单个主题变体（install 的最小单元）
'''

from src.i18n import i18n_field as _i18n_field


class ThemeAsset:
    """A single theme variant within a theme package.

    Attributes:
        id:   Install identifier (unique across all packages)
        name: Resolved display name for current locale (property)
        css:  CSS file name
    """

    def __init__(self, theme_id: str, name, css: str = "", mode: str = "light",
                 requires_font=None, super_fonts: str = "extend"):
        self.id = theme_id
        self._name_raw = name
        self.css = css or (theme_id + ".css")
        self.mode = mode  # "light" or "dark"
        self.requires_font = requires_font or []
        self.super_fonts = super_fonts  # "extend" or "override"

    def get_fonts(self, package_fonts: list[str]) -> list[str]:
        """Resolve fonts for this variant.

        - "override": use only this variant's requires_font
        - "extend" (default): inherit package fonts + append variant's own
        """
        if self.super_fonts == "override":
            return list(self.requires_font)
        # extend: merge without duplicates
        result = list(package_fonts)
        for f in self.requires_font:
            if f not in result:
                result.append(f)
        return result

    @property
    def name(self) -> str:
        """Resolved display name for the current locale."""
        return _i18n_field(self._name_raw)

    def __str__(self):
        return "ThemeAsset(id={}, name={}, css={})".format(self.id, self.name, self.css)

    def __repr__(self):
        return self.__str__()


class TyporaTheme:
    """Represents a theme package (one or more theme variants) for Typora."""

    def __init__(self, name: str, version: str):
        self.name = name
        self.version = version
        self._description_raw = ""
        self.author = ""
        self.license = ""
        self.license_url = ""
        self.home_page = ""
        self.source_url = ""
        self.source_sha256 = ""
        self.themes: list[ThemeAsset] = []
        self.fonts: list[str] = []
        self.upgrade_check = ""
        self.upgrade_policy = ""
        self.upgrade_branch = ""
        self.upgrade_download = ""

    @property
    def description(self) -> str:
        """Resolved description for the current locale."""
        return _i18n_field(self._description_raw)

    def is_package(self) -> bool:
        """True if this contains multiple theme variants."""
        return len(self.themes) > 1

    def __str__(self):
        return (
            "TyporaTheme(name={}, version={}, author={}, "
            "themes={}, upgrade_policy={})"
        ).format(self.name, self.version, self.author,
                 len(self.themes), self.upgrade_policy)

    def __repr__(self):
        return self.__str__()

    @staticmethod
    def deserialize(json_obj: dict) -> 'TyporaTheme':
        name = json_obj.get("name", "")
        version = json_obj.get("version", "")
        theme = TyporaTheme(name, version)

        # Metadata
        theme._description_raw = json_obj.get("description", "")
        theme.author = json_obj.get("author", "")
        theme.license = json_obj.get("license", "")
        theme.license_url = json_obj.get("license-url", "")
        theme.home_page = json_obj.get("home-page", "")

        # Source
        src = json_obj.get("source", {})
        if src:
            url = src.get("url", "")
            theme.source_url = url.replace("${version}", version)
            theme.source_sha256 = src.get("sha256", "")

        # Theme variants
        for item in json_obj.get("themes", []):
            theme_id = item.get("id", "")
            if not theme_id:
                # fallback: derive from css filename
                css = item.get("css", "")
                theme_id = css.replace(".css", "") if css else ""
            asset = ThemeAsset(
                theme_id=theme_id,
                name=item.get("name", theme_id),
                css=item.get("css", ""),
                mode=item.get("mode", "light"),
                requires_font=item.get("requires_font", []),
                super_fonts=item.get("super_fonts", "extend"),
            )
            theme.themes.append(asset)

        # Fonts
        theme.fonts = json_obj.get("fonts", [])

        # Upgrade
        upgrade = json_obj.get("upgrade", {})
        if upgrade:
            theme.upgrade_check = upgrade.get("check", "")
            theme.upgrade_policy = upgrade.get("policy", "")
            theme.upgrade_branch = upgrade.get("branch", "")
            theme.upgrade_download = upgrade.get("download", "")

        return theme
