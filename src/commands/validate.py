import os
import json
import sys

from .command import Command, THEMES_DIR
from src.json5 import load as json5_load
from src.schema_validator import validate as validate_against_schema, format_error
from src.i18n import t

SCHEMA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "themes.schema.json",
)


class ValidateCommand(Command):
    """Validate theme JSON files against themes.schema.json."""

    def register(self, subparsers):
        p = subparsers.add_parser("validate", help=t("cmd.validate.help"))
        p.add_argument(
            "file", nargs="?", default=None,
            help=t("cmd.validate.arg_file"),
        )

    def match_command(self) -> bool:
        return self.get_command_name() == "validate"

    def execute_internal(self, args):
        try:
            with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
                schema = json5_load(f)
        except (FileNotFoundError, json.JSONDecodeError, ValueError) as e:
            print(t("error.schema_load_failed", path=SCHEMA_PATH, error=e))
            sys.exit(1)

        # Collect files
        if args.file:
            filepaths = [os.path.abspath(args.file)]
        else:
            if not os.path.isdir(THEMES_DIR):
                print(t("error.themes_dir_missing", path=THEMES_DIR))
                sys.exit(1)
            filepaths = sorted(
                os.path.join(THEMES_DIR, f)
                for f in os.listdir(THEMES_DIR)
                if f.endswith(".json") or f.endswith(".json5")
            )
            if not filepaths:
                print(t("cmd.validate.no_files"))

        passed = 0
        failed = 0

        for filepath in filepaths:
            filename = os.path.basename(filepath)

            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json5_load(f)
            except (json.JSONDecodeError, ValueError) as e:
                print("\N{cross mark}  {}: {} \N{em dash} {}".format(
                    filename, t("validate.invalid_json"), e))
                failed += 1
                continue
            except FileNotFoundError:
                print("\N{cross mark}  {}: {}".format(
                    filename, t("validate.file_not_found")))
                failed += 1
                continue

            errors = validate_against_schema(data, schema)
            if errors:
                print("\N{cross mark}  {}: {}".format(
                    filename, t("validate.errors_summary", count=len(errors))))
                for code, data in errors:
                    print("      " + format_error(code, data, t))
                failed += 1
            else:
                print("\N{check mark}  {}: {}".format(filename, t("validate.valid")))
                passed += 1

        total = passed + failed
        if total > 1:
            print("\n" + t("validate.summary",
                           passed=passed, failed=failed, total=total))

        if failed:
            sys.exit(1)
