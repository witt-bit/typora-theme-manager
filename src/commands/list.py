import unicodedata

from .command import Command
from src.i18n import t

# ---- ANSI terminal colours ----
_RESET   = "\033[0m"
_BOLD    = "\033[1m"
_DIM     = "\033[2m"
_CYAN    = "\033[36m"
_GREEN   = "\033[32m"
_YELLOW  = "\033[33m"
_BLUE    = "\033[34m"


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
            ("num",        3),
            ("pkg",       22),
            ("id",        20),
            ("name",      20),
            ("ver",        8),
            ("installed",  9),
            ("upgrade",   10),
        ]

        # Header row
        header_cells = [_wjust(t("cmd.list.col." + k), w) for k, w in cols]
        header = _BOLD + _CYAN + " ".join(header_cells) + _RESET
        separator = _DIM + " ".join("-" * w for _, w in cols) + _RESET

        print(header)
        print(separator)

        prev_pkg = None
        for i, (pkg, asset) in enumerate(pairs, 1):
            installed = self.is_theme_installed(asset.id)

            # Installed status with colour
            if installed:
                installed_str = _GREEN + _wjust(t("cmd.list.yes"), 9) + _RESET
            else:
                installed_str = _DIM + _wjust(t("cmd.list.no"), 9) + _RESET

            # Upgrade status
            upgrade_str = ""
            if installed:
                result = self.check_upgrade(pkg)
                if result is False:
                    upgrade_str = _DIM + _wjust(t("cmd.list.upgrade_none"), 10) + _RESET
                elif result is not None:
                    upgrade_str = _YELLOW + _wjust(result, 10) + _RESET
                else:
                    upgrade_str = _wjust("", 10)
            else:
                upgrade_str = _wjust("", 10)

            # Merge cells: show pkg.name only on first row of each group
            if pkg.name != prev_pkg:
                pkg_display = _BLUE + _BOLD + _wjust(pkg.name, 22) + _RESET
            else:
                pkg_display = _DIM + _wjust("", 22) + _RESET
            prev_pkg = pkg.name

            # Row number in dim
            num_display = _DIM + _wjust(str(i), 3) + _RESET

            # Version
            ver_str = pkg.version.lstrip("v") or pkg.version
            ver_display = _wjust(ver_str, 8)

            vals = [num_display, pkg_display,
                    _wjust(asset.id, 20),
                    _wjust(asset.name, 20),
                    ver_display,
                    installed_str,
                    upgrade_str]
            print(" ".join(vals))
