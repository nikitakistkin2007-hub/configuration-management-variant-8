"""Командная строка конвертера варианта №8."""

import argparse
from pathlib import Path
import sys

from grammar import ConfigError
from translator import translate


def main(argv=None):
    """Считывает файл UTF-8 и печатает JSON или диагностику."""
    parser = argparse.ArgumentParser(
        description="Преобразование учебной конфигурации варианта №8 в JSON."
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="путь к файлу UTF-8"
    )
    path = parser.parse_args(argv).input
    try:
        output = translate(path.read_text(encoding="utf-8-sig"))
    except (ConfigError, OSError, UnicodeError, ValueError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    except RecursionError:
        print("Ошибка: слишком глубокая вложенность.", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
