import unicodedata

from .command import Command
from src.i18n import t


def _display_width(s: str) -> int:
    """Return the display width of a string in a monospace terminal.

    ASCII characters count as 1 column; CJK fullwidth characters count as 2.
    """
    w = 0
    for ch in s:
        ea = unicodedata.east_asian_width(ch)
        w += 2 if ea in ("W", "F") else 1
    return w


def _wjust(s: str, width: int) -> str:
    """Like str.ljust(), but pads based on display width."""
    return s + " " * max(0, width - _display_width(s))


class ListCommand(Command):
    """List all theme variants with installation status."""

    def register(self, subparsers):
        subparsers.add_parser("list", help=t("cmd.list.help"))

    def match_command(self) -> bool:
        return self.get_command_name() == "list"

    def execute_internal(self, args):
        pairs = self.get_all_theme_assets()

        if not pairs:
            print(t("cmd.list.no_themes"))
            return

        # (translation_key, width)
        cols = [
            ("num",       3),
            ("type",     10),
            ("id",       20),
            ("name",     20),
            ("ver",       8),
            ("installed", 9),
            ("upgrade",  10),
        ]

        header = " ".join(_wjust(t("cmd.list.col." + k), w) for k, w in cols)
        separator = " ".join("-" * w for _, w in cols)

        print(header)
        print(separator)

        for i, (pkg, asset) in enumerate(pairs, 1):
            installed = self.is_theme_installed(asset.id)
            installed_str = t("cmd.list.yes") if installed else t("cmd.list.no")
            theme_type = t("cmd.list.type_package") if pkg.is_package() else t("cmd.list.type_theme")

            upgrade_str = ""
            if installed:
                result = self.check_upgrade(pkg)
                if result is False:
                    upgrade_str = t("cmd.list.upgrade_none")
                elif result is not None:
                    upgrade_str = result

            vals = [str(i), theme_type, asset.id, asset.name, pkg.version,
                    installed_str, upgrade_str]
            row = " ".join(_wjust(v, w) for v, (_, w) in zip(vals, cols))
            print(row)
