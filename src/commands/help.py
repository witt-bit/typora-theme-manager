from .command import Command
from src.i18n import t


class HelpCommand(Command):
    """Display argparse-generated help."""

    def register(self, subparsers):
        subparsers.add_parser("help", help=t("cmd.help.help"))

    def __init__(self, parser):
        super().__init__(parser)

    def execute_internal(self, args):
        self.parser.print_help()

    def match_command(self) -> bool:
        return True
