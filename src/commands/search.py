import re
import sys

from .command import Command
from src.i18n import t, i18n_field, get_locale

_GREEN = "\033[32m"
_RESET = "\033[0m"


def _highlight(text: str, keyword: str) -> str:
    """Wrap case-insensitive matches of keyword in green ANSI codes."""
    return re.sub(
        re.escape(keyword), _GREEN + r"\g<0>" + _RESET, text,
        flags=re.IGNORECASE,
    )


def _matches(text: str, keyword: str) -> bool:
    """Case-insensitive keyword check."""
    if not text:
        return False
    return keyword.lower() in text.lower()


def _highlight_i18n(raw, keyword: str, matched: bool) -> str:
    """Format an i18n field for display with green highlighting."""
    cur_locale = get_locale()
    resolved = i18n_field(raw)

    if not matched:
        return resolved

    if _matches(resolved, keyword):
        return _highlight(resolved, keyword)

    if isinstance(raw, dict):
        for loc, val in raw.items():
            if loc != cur_locale and isinstance(val, str) \
               and _matches(val, keyword):
                return "{}  [{}: {}]".format(
                    resolved, loc, _highlight(val, keyword))

    return _highlight(resolved, keyword)


class SearchCommand(Command):
    """Search all theme packages by keyword, highlighting matches in green.

    Searched fields: package name, theme variant ID, theme variant name
    (all i18n variants).
    """

    def register(self, subparsers):
        p = subparsers.add_parser("search", help=t("cmd.search.help"))
        p.add_argument("keyword", help=t("cmd.search.arg_keyword"))
        p.add_argument("-o", "--output", metavar="FILE",
                       help=t("cmd.search.arg_output"))

    def match_command(self) -> bool:
        return self.get_command_name() == "search"

    def execute_internal(self, args):
        keyword = args.keyword
        themes = self.load_themes()

        results = []
        for pkg in themes:
            match_fields = self._find_matches(pkg, keyword)
            if match_fields:
                results.append((pkg, match_fields))

        if not results:
            print(t("cmd.search.no_results", keyword=keyword))
            return

        print(t("cmd.search.results", count=len(results), keyword=keyword))
        print()

        plain_lines = []

        for i, (pkg, match_fields) in enumerate(results):
            block = self._format_package(pkg, match_fields, keyword)
            if i > 0:
                print()
            print(block)
            if args.output:
                plain = re.sub(r"\033\[\d+m", "", block)
                plain_lines.append(plain)

        if args.output:
            try:
                with open(args.output, "w", encoding="utf-8") as f:
                    f.write("\n\n".join(plain_lines) + "\n")
            except OSError as e:
                print(t("cmd.search.write_error", path=args.output, error=e),
                      file=sys.stderr)

    # ---- matching ----

    def _find_matches(self, pkg, keyword) -> dict:
        """Search package name, theme ID, and theme name for the keyword.

        Returns a dict with matched theme assets, or empty dict.
        """
        result = {}

        # Package name
        if _matches(pkg.name, keyword):
            result["name"] = True

        # Theme variant id + name
        theme_matches = []
        for asset in pkg.themes:
            am = {"_asset": asset}
            matched = False
            if _matches(asset.id, keyword):
                am["id"] = True
                matched = True
            if any(_matches(v, keyword) for _, v in _flatten_i18n(asset._name_raw)):
                am["name"] = True
                matched = True
            if matched:
                theme_matches.append(am)

        if theme_matches:
            result["themes"] = theme_matches

        return result

    # ---- formatting ----

    def _format_package(self, pkg, m, keyword: str) -> str:
        """Format a matching package as a human-readable block.

        Only name/ID/name are searched; other fields are shown for context
        without highlighting.
        """
        lines = []

        # Header: name + version + type
        name_d = _highlight(pkg.name, keyword) if m.get("name") else pkg.name
        pkg_type = t("cmd.list.type_package") if pkg.is_package() else t("cmd.list.type_theme")
        lines.append("{} {}  [{}]".format(name_d, pkg.version, pkg_type))

        # Metadata (display only, not searched)
        if pkg.author:
            lines.append("  {}: {}".format(t("cmd.search.col.author"), pkg.author))
        if pkg.license:
            lines.append("  {}: {}".format(t("cmd.search.col.license"), pkg.license))
        if pkg.home_page:
            lines.append("  {}: {}".format(t("cmd.search.col.home"), pkg.home_page))

        desc = i18n_field(pkg._description_raw)
        if desc:
            lines.append("  {}: {}".format(t("cmd.search.col.desc"), desc))

        # Matching theme variants (only the ones that matched)
        tm = m.get("themes", [])
        for am in tm:
            asset = am["_asset"]
            id_d = _highlight(asset.id, keyword) if am.get("id") else asset.id
            name_d = _highlight_i18n(asset._name_raw, keyword,
                                     am.get("name", False))
            lines.append("  {}: {} — {} ({})".format(
                t("cmd.search.col.theme"), id_d, name_d, asset.css))

        return "\n".join(lines)


def _flatten_i18n(value) -> list[tuple[str, str]]:
    """Extract all (locale, text) pairs from an i18n field (str or dict)."""
    if isinstance(value, str):
        return [("", value)]
    if isinstance(value, dict):
        return [(k, v) for k, v in value.items() if isinstance(v, str)]
    return []
