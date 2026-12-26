"""Turn an expression string into sympy without evaluating it as Python.

sympy.sympify() calls eval(), so on user input it is remote code execution.
This walks the syntax tree and builds only what is listed below.
"""
import ast
import re

import sympy as sp

_FUNCTIONS = {
    name: getattr(sp, name)
    for name in (
        "sin cos tan cot sec csc asin acos atan atan2 acot sinh cosh tanh asinh acosh atanh "
        "exp log ln sqrt cbrt Abs sign floor ceiling factorial Max Min"
    ).split()
} | {"abs": sp.Abs}
_CONSTANTS = {"pi": sp.pi, "E": sp.E, "I": sp.I, "oo": sp.oo}
_BINARY = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
}
_SYMBOL = re.compile(r"[A-Za-z][A-Za-z0-9]{0,15}")
_MAX_LENGTH = 300
_MAX_POWER = 1000  # 9**9**9 would otherwise eat all memory


def parse_math(text) -> sp.Expr:
    """Parse e.g. ``x**2 + sin(x)``. ``^`` means power. Raises ValueError on anything else."""
    source = str(text).strip().replace("^", "**")
    if len(source) > _MAX_LENGTH:
        raise ValueError("expression is too long")
    try:
        return _build(ast.parse(source, mode="eval").body)
    except (SyntaxError, TypeError, RecursionError, MemoryError) as exc:
        raise ValueError(f"not a math expression: {source[:80]!r}") from exc


def _build(node: ast.AST) -> sp.Expr:
    match node:
        case ast.Constant(value=int() | float() as value) if not isinstance(value, bool):
            return sp.sympify(value)  # noqa: TID251 - a number, never a string
        case ast.Name(id=name) if name in _CONSTANTS:
            return _CONSTANTS[name]
        case ast.Name(id=name) if _SYMBOL.fullmatch(name):
            return sp.Symbol(name)
        case ast.UnaryOp(op=ast.USub(), operand=operand):
            return -_build(operand)
        case ast.UnaryOp(op=ast.UAdd(), operand=operand):
            return _build(operand)
        case ast.BinOp(left=left, op=ast.Pow(), right=right):
            return _build(left) ** _small(_build(right))
        case ast.BinOp(left=left, op=op, right=right) if type(op) in _BINARY:
            return _BINARY[type(op)](_build(left), _build(right))
        case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name in _FUNCTIONS:
            built = [_build(arg) for arg in args]
            if name == "factorial":
                built = [_small(arg) for arg in built]
            return _FUNCTIONS[name](*built)
    raise ValueError(f"unsupported in a math expression: {type(node).__name__}")


def _small(value: sp.Expr) -> sp.Expr:
    if value.is_number and value.is_finite and abs(value) > _MAX_POWER:
        raise ValueError(f"number too large (limit {_MAX_POWER})")
    return value
