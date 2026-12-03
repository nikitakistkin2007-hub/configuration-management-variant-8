"""Синтаксис конфигурационного языка и построение дерева разбора."""

from dataclasses import dataclass

from pyparsing import (
    DelimitedList,
    Forward,
    Group,
    Keyword,
    Literal,
    OneOrMore,
    Optional,
    ParseBaseException,
    Regex,
    Suppress,
    ZeroOrMore,
    col,
    lineno,
)


class ConfigError(Exception):
    """Ошибка исходной конфигурации с координатами в тексте."""


@dataclass(frozen=True)
class Name:
    """Имя и его позиция в исходном тексте."""

    text: str
    line: int
    column: int

    def error(self, message):
        """Создаёт ошибку, привязанную к имени."""
        position = f"строка {self.line}, столбец {self.column}"
        return ConfigError(f"{position}: {message}")


@dataclass(frozen=True)
class Postfix:
    """Выражение с операндами и операциями в порядке записи."""

    items: tuple
    line: int
    column: int

    def error(self, message):
        """Создаёт ошибку, привязанную к началу выражения."""
        position = f"строка {self.line}, столбец {self.column}"
        return ConfigError(f"{position}: {message}")


@dataclass(frozen=True)
class Dictionary:
    """Упорядоченные пары словаря с сохранёнными позициями ключей."""

    entries: tuple


def build_grammar():
    """Задаёт рекурсивные правила языка через Pyparsing."""
    value = Forward()
    name = Regex(r"[a-zA-Z][a-zA-Z0-9]*").set_name("имя")
    name.set_parse_action(
        lambda text, pos, t: Name(t[0], lineno(pos, text), col(pos, text))
    )
    number_pattern = r"(?:(?<!\d)[+-])?\d+(?![a-zA-Z0-9])"
    number = Regex(number_pattern).set_name("целое число")
    number.set_parse_action(lambda t: int(t[0]))

    mod = (
        Literal("mod").suppress() + Suppress("(") + Suppress(")")
    ).set_parse_action(lambda: "mod")
    item = number | mod | name | Literal("+")
    postfix = Suppress("|") - (OneOrMore(item) + Suppress("|"))
    postfix.set_parse_action(
        lambda text, pos, t: Postfix(
            tuple(t), lineno(pos, text), col(pos, text)
        )
    )

    array = Suppress("[") - (ZeroOrMore(value) + Suppress("]"))
    array.set_parse_action(lambda t: [t.as_list()])

    entry = Group(name - (Suppress("=") + value))
    dictionary = (
        Suppress(Keyword("dict"))
        - (Suppress("(") + Optional(DelimitedList(entry)) + Suppress(")"))
    )
    dictionary.set_parse_action(
        lambda t: Dictionary(tuple(tuple(pair) for pair in t))
    )

    value <<= number | array | dictionary | postfix
    declaration = Group(
        (Suppress("(") + Suppress(Keyword("def")))
        - (name + value + Suppress(")") + Suppress(";"))
    )
    return (ZeroOrMore(declaration) + value).parse_with_tabs()


GRAMMAR = build_grammar()


def parse(source):
    """Разбирает объявления и одно корневое значение до конца файла."""
    try:
        result = GRAMMAR.parse_string(source, parse_all=True)
    except ParseBaseException as error:
        message = (
            f"строка {error.lineno}, столбец {error.col}: "
            f"синтаксическая ошибка ({error.msg})"
        )
        raise ConfigError(message) from error
    return result[:-1], result[-1]
