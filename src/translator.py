"""Подстановка констант и трансляция учебной конфигурации в JSON."""

import json
import operator

from grammar import ConfigError, Dictionary, Name, Postfix, parse


def translate(source):
    """Разбирает конфигурацию, вычисляет константы и возвращает JSON."""
    declarations, root = parse(source)
    constants = {}
    for name, value in declarations:
        if name.text in constants:
            raise name.error(f"константа «{name.text}» уже объявлена")
        constants[name.text] = evaluate(value, constants)
    return json.dumps(evaluate(root, constants), indent=2, ensure_ascii=False)


def evaluate(value, constants):
    """Вычисляет значение, спускаясь по массивам и словарям."""
    if isinstance(value, list):
        return [evaluate(item, constants) for item in value]
    if isinstance(value, Dictionary):
        return evaluate_dictionary(value, constants)
    if isinstance(value, Postfix):
        return evaluate_postfix(value, constants)
    return value


def evaluate_dictionary(dictionary, constants):
    """Вычисляет пары словаря и выявляет повторяющиеся ключи."""
    result = {}
    for name, value in dictionary.entries:
        if name.text in result:
            raise name.error(f"повторяющийся ключ «{name.text}»")
        result[name.text] = evaluate(value, constants)
    return result


def evaluate_postfix(expression, constants):
    """Вычисляет постфиксную запись с помощью стека."""
    stack = []
    for item in expression.items:
        if isinstance(item, Name):
            if item.text not in constants:
                raise item.error(f"неизвестная константа «{item.text}»")
            stack.append(constants[item.text])
        elif isinstance(item, int):
            stack.append(item)
        else:
            stack.append(apply_operation(item, stack, expression))
    if len(stack) != 1:
        raise expression.error("в выражении должен остаться один результат")
    return stack.pop()


OPERATIONS = {"+": operator.add, "mod": operator.mod}
BINARY_OPERANDS = 2


def apply_operation(operation, stack, expression):
    """Снимает два целых операнда и применяет выбранную операцию."""
    if len(stack) < BINARY_OPERANDS:
        raise expression.error(f"операции «{operation}» нужны два операнда")
    right, left = stack.pop(), stack.pop()
    if not isinstance(left, int) or not isinstance(right, int):
        raise expression.error(f"операции «{operation}» нужны целые числа")
    try:
        return OPERATIONS[operation](left, right)
    except ZeroDivisionError as error:
        raise expression.error("остаток от деления на ноль") from error
