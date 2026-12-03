"""Проверки синтаксиса, вычислений и входа через командную строку."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from grammar import ConfigError
from translator import translate


class TranslationTests(unittest.TestCase):
    """Сопоставляет результат и ошибки с ожидаемым поведением языка."""

    def test_integers_and_arrays(self):
        """Проверяет знаки, ноль, пустой массив и вложенные массивы."""
        self.assertEqual(json.loads(translate("-42")), -42)
        self.assertEqual(
            json.loads(translate("[+12 -5 0 [] [3 [4]]]")),
            [12, -5, 0, [], [3, [4]]],
        )

    def test_dictionaries(self):
        """Проверяет имена, пустые словари и взаимную вложенность."""
        config = "dict(A1 = dict(), zebra = [dict(z9 = -2) [dict()]])"
        expected = {"A1": {}, "zebra": [{"z9": -2}, [{}]]}
        self.assertEqual(json.loads(translate(config)), expected)

    def test_compile_time_constants(self):
        """Константы разных типов доступны в следующих объявлениях."""
        config = (
            "(def start -17);"
            "(def data [|start 5 mod()| dict(v = |start 20 +|)]);"
            "(def saved |data|);"
            "dict(result = |saved|, sum = |2 3 + 4 +|)"
        )
        self.assertEqual(
            json.loads(translate(config)),
            {"result": [3, {"v": 3}], "sum": 9},
        )

    def test_postfix_operand_order(self):
        """Учитывает порядок операндов и знак делителя."""
        self.assertEqual(json.loads(translate("|17 5 mod()|")), 2)
        self.assertEqual(json.loads(translate("|17 -5 mod()|")), -3)

    def test_syntax_errors(self):
        """Отклоняет конструкции, отсутствующие в грамматике языка."""
        invalid = (
            "", "[1", "dict(x = 1 y = 2)", "dict(9x = 1)",
            "dict(user_name = 1)", "dict(a = 1,)", "(def x 1) |x|",
            "(defx 1); 2", "(def x 1);", "|1 2 *|", "||", "1 2",
            "1.2", '"строка"', "true", "[12abc]", "dict(a = 1) ?", "[1-2]",
        )
        for source in invalid:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "синтаксическая"):
                    translate(source)

    def test_evaluation_errors(self):
        """Проверяет ошибки имён, стека и типов операндов."""
        cases = {
            "|missing|": "неизвестная константа",
            "(def a |b|); (def b 1); |a|": "неизвестная константа",
            "(def a 1); (def a 2); |a|": "уже объявлена",
            "dict(a = 1, a = 2)": "повторяющийся ключ",
            "|1 +|": "нужны два операнда",
            "|1 2|": "должен остаться один результат",
            "(def a []); |a 2 +|": "нужны целые числа",
            "|1 0 mod()|": "остаток от деления на ноль",
        }
        for source, message in cases.items():
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, message):
                    translate(source)

    def test_error_coordinates(self):
        """Диагностика указывает на строку с проблемой."""
        with self.assertRaisesRegex(ConfigError, "строка 2, столбец 4"):
            translate("[\n  |missing|\n]")
        with self.assertRaisesRegex(ConfigError, "строка 2, столбец 3"):
            translate("[\n  ?\n]")


def run_converter(*arguments):
    """Запускает программу как отдельный процесс."""
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "src" / "cli.py"), *arguments],
        capture_output=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )


class CommandLineTests(unittest.TestCase):
    """Проверяет реальные аргументы, stdout, stderr и коды возврата."""

    def test_examples(self):
        """Запускает все три предметных примера через файловый ввод."""
        expected = {
            "network": {
                "api": {"port": 8080, "replicas": 3},
                "health": {"intervalSeconds": 10, "timeoutSeconds": 2},
                "shards": [3, 0, 1],
            },
            "greenhouse": {
                "zones": [
                    {"id": 1, "limits": {"min": 18, "max": 26},
                     "calibration": -2},
                    {"id": 2, "limits": {"min": 18, "max": 26},
                     "calibration": 2},
                ],
                "samplesPerHour": 12,
                "disabledZones": [],
            },
            "game": {
                "startingPosition": [0, -2, 4],
                "rewards": [{"level": 1, "xp": 100}, {"level": 2, "xp": 180}],
                "bonusPhase": 2,
                "overrides": {},
            },
        }
        for name, values in expected.items():
            with self.subTest(example=name):
                path = ROOT / "examples" / f"{name}.conf"
                result = run_converter("--input", str(path))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(json.loads(result.stdout), values)

    def test_file_and_input_errors(self):
        """Для ошибочных файлов JSON не печатается."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input config.conf"
            missing = run_converter("-i", str(path))
            path.write_text("dict(a = ?)", encoding="utf-8")
            invalid = run_converter("-i", str(path))
            path.write_bytes(b"\xff")
            undecodable = run_converter("-i", str(path))
        for result in (missing, invalid, undecodable):
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("Ошибка", result.stderr)
        self.assertIn("синтаксическая ошибка", invalid.stderr)

    def test_required_option_and_help(self):
        """Ключ --input обязателен, справка доступна без файла."""
        missing = run_converter()
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(missing.stdout, "")
        self.assertIn("--input", missing.stderr)
        help_result = run_converter("--help")
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("--input", help_result.stdout)


if __name__ == "__main__":
    unittest.main()
