import os
import sys
import json

# Add project root to Python path
_root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, _root_dir)
from src.jsonc import load as jsonc_load
from src.typora_theme import TyporaTheme
from src.upgrade_policy import get_upgrade_policy
from src.i18n import t


# Constants
THEMES_DIR = os.path.join(_root_dir, "themes")
TYPORA_THEMES_INSTALL_DIR = os.environ.get("TYPORA_THEMES_INSTALL_DIR", "/opt/homebrew/share/typora-themes")


def get_typora_themes_dir():
    """Get Typora themes directory based on OS."""
    import platform
    os_type = platform.system()
    if os_type == "Darwin":
        return os.path.expanduser("~/Library/Application Support/abnerworks.Typora/themes")
    elif os_type == "Linux":
        return os.path.expanduser("~/.config/Typora/themes")
    else:
        raise OSError(t("error.unsupported_os", os=os_type))


TYPORA_THEMES_DIR = os.environ.get("TYPORA_THEMES_DIR", get_typora_themes_dir())


class Command:
    """Base class for all typora-theme-manager commands."""

    def __init__(self, parser):
        self.parser = parser
        self.args = None

    def register(self, subparsers):
        pass

    def execute(self):
        self.execute_internal(self._get_args())

    def _get_args(self):
        if not self.args:
            self.args = self.parser.parse_args()
        return self.args

    def get_command_name(self):
        return self._get_args().command

    def execute_internal(self, args):
        pass

    def match_command(self) -> bool:
        return False

    # ---- Theme loading ----

    def load_themes(self) -> list[TyporaTheme]:
        """Load all themes from the themes/ directory."""
        if not os.path.isdir(THEMES_DIR):
            print(t("error.themes_dir_missing", path=THEMES_DIR))
            sys.exit(1)

        themes = []
        for filename in sorted(os.listdir(THEMES_DIR)):
            if not filename.endswith(".jsonc"):
                continue

            filepath = os.path.join(THEMES_DIR, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    json_obj = jsonc_load(f)
                theme = TyporaTheme.deserialize(json_obj)
                themes.append(theme)
            except (json.JSONDecodeError, ValueError) as e:
                print(t("warn.json_skip", file=filename, error=e), file=sys.stderr)
            except Exception as e:
                print(t("warn.skip", file=filename, error=e), file=sys.stderr)

        return themes

    # ---- Theme queries ----

    def is_theme_installed(self, theme_id):
        """Check if a theme variant is installed."""
        theme_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, theme_id)
        if not os.path.exists(theme_dir):
            return False

        for root, _, files in os.walk(theme_dir):
            for file in files:
                if file.endswith(".css"):
                    css_file = os.path.join(root, file)
                    target = os.path.join(TYPORA_THEMES_DIR, file)
                    if os.path.islink(target) and os.readlink(target) == css_file:
                        return True
        return False

    def get_theme_info(self, theme_id):
        """Look up a theme variant by ID."""
        themes = self.load_themes()
        for pkg in themes:
            for asset in pkg.themes:
                if asset.id == theme_id:
                    return pkg, asset
        return None, None

    def get_all_theme_assets(self):
        """Return flat list of all (package, asset) tuples."""
        pairs = []
        for pkg in self.load_themes():
            for asset in pkg.themes:
                pairs.append((pkg, asset))
        return pairs

    def find_package_by_name(self, name: str):
        """Find a theme package by its name field (exact match)."""
        for pkg in self.load_themes():
            if pkg.name == name:
                return pkg
        return None

    def fuzzy_find_packages(self, name: str) -> list[str]:
        """Return a list of package names that contain *name* as a substring."""
        names = []
        for pkg in self.load_themes():
            if name.lower() in pkg.name.lower():
                names.append(pkg.name)
        return names

    # ---- Upgrade checking ----

    def check_upgrade(self, theme):
        """Check if a newer version is available."""
        if not theme.upgrade_policy:
            return None

        policy = get_upgrade_policy(theme.upgrade_policy)
        if policy is None:
            return None

        repo_dir = os.path.join(TYPORA_THEMES_INSTALL_DIR, theme.name)
        branch = theme.upgrade_branch or None
        download_url = theme.upgrade_download or None
        return policy.check(theme.upgrade_check, theme.version,
                            repo_dir=repo_dir, branch=branch,
                            download_url=download_url)


class CommandFactory:
    """Factory that creates command objects and wires up argparse subparsers."""

    from .install import InstallCommand
    from .uninstall import UninstallCommand
    from .list import ListCommand
    from .help import HelpCommand
    from .validate import ValidateCommand
    from .upgrade import UpgradeCommand
    from .search import SearchCommand
    from .info import InfoCommand

    cmd_classes = [
        InstallCommand,
        UninstallCommand,
        ListCommand,
        ValidateCommand,
        UpgradeCommand,
        SearchCommand,
        InfoCommand,
        HelpCommand,
    ]

    commands: list[Command] = []

    @staticmethod
    def register(parser):
        subparsers = parser.add_subparsers(
            dest="command", help=t("parser.subparsers_help"))

        CommandFactory.commands = []
        for cmd_class in CommandFactory.cmd_classes:
            command = cmd_class(parser)
            CommandFactory.commands.append(command)
            command.register(subparsers)

    @staticmethod
    def get_command(parser) -> Command:
        for command in CommandFactory.commands:
            if command.match_command():
                return command
        print(t("error.no_matching_command"))
        sys.exit(1)
