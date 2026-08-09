from .command import Command
from src.i18n import t, i18n_field


class InfoCommand(Command):
    """Show detailed information about a theme package or variant."""

    def register(self, subparsers):
        p = subparsers.add_parser("info", help=t("cmd.info.help"))
        p.add_argument("name", help=t("cmd.info.arg_name"))

    def match_command(self) -> bool:
        return self.get_command_name() == "info"

    def execute_internal(self, args):
        name = args.name

        # Look up by package name first, then theme ID
        pkg = self._find_package(name)
        if pkg is None:
            pkg, _ = self.get_theme_info(name)

        if pkg is None:
            print(t("error.theme_not_found", name=name))
            return

        self._print_package(pkg)

    # ---- internal ----

    def _find_package(self, name: str):
        """Find a theme package by name."""
        for pkg in self.load_themes():
            if pkg.name == name:
                return pkg
        return None

    def _print_package(self, pkg):
        """Print full details of a theme package."""
        pkg_type = t("cmd.list.type_package") if pkg.is_package() else t("cmd.list.type_theme")

        # Header
        ver = " " + pkg.version.lstrip("v") if pkg.version else ""
        print("{}{}  [{}]".format(pkg.name, ver, pkg_type))
        print()

        # Metadata — reuse shared label keys from search command
        desc = i18n_field(pkg._description_raw)
        if desc:
            print("  {}: {}".format(t("cmd.search.col.desc"), desc))

        if pkg.author:
            print("  {}: {}".format(t("cmd.search.col.author"), pkg.author))

        if pkg.license:
            print("  {}: {}".format(t("cmd.search.col.license"), pkg.license))

        if pkg.license_url:
            print("  {}: {}".format(t("cmd.info.col.license_url"), pkg.license_url))

        if pkg.home_page:
            print("  {}: {}".format(t("cmd.search.col.home"), pkg.home_page))

        # Source
        if pkg.source_url:
            print()
            print("  {}:".format(t("cmd.info.section.source")))
            print("    {}: {}".format(t("cmd.info.col.url"), pkg.source_url))
            if pkg.source_sha256:
                print("    {}: {}".format(t("cmd.info.col.sha256"),
                                          pkg.source_sha256))

        # Theme variants
        if pkg.themes:
            print()
            print("  {}:".format(t("cmd.info.section.themes")))
            for asset in pkg.themes:
                installed = self.is_theme_installed(asset.id)
                status = " [{}]".format(t("cmd.list.yes")) if installed else ""
                mode_str = t("cmd.info.mode." + asset.mode) if asset.mode else ""
                print("    - {} ({})  css: {}  [{}]{}".format(
                    asset.id, asset.name, asset.css, mode_str, status))
                # Only show per-variant fonts when they differ from package defaults
                if asset.requires_font:
                    resolved = asset.get_fonts(pkg.fonts)
                    fonts_str = ", ".join(resolved)
                    label = t("cmd.info.col.requires_font")
                    print("      {} ({}): {}".format(
                        label, asset.super_fonts, fonts_str))

        # Fonts
        if pkg.fonts:
            print()
            print("  {}:".format(t("cmd.info.section.fonts")))
            for f in pkg.fonts:
                print("    - {}".format(f))

        # Upgrade
        if pkg.upgrade_policy:
            print()
            print("  {}:".format(t("cmd.info.section.upgrade")))
            print("    {}: {}".format(t("cmd.info.col.policy"), pkg.upgrade_policy))
            if pkg.upgrade_check:
                print("    {}: {}".format(t("cmd.info.col.check"),
                                          pkg.upgrade_check))
            if pkg.upgrade_branch:
                print("    {}: {}".format(t("cmd.info.col.branch"),
                                          pkg.upgrade_branch))
            if pkg.upgrade_download:
                print("    {}: {}".format(t("cmd.info.col.download"),
                                          pkg.upgrade_download))
