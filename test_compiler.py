#!/usr/bin/env python3
# =============================================================================
# test_compiler.py — Test Suite
# =============================================================================
# Runs a battery of tests automatically, printing PASS / FAIL for each.
# Run with:  python test_compiler.py
# =============================================================================

import sys
import traceback

# ── Patch stdout so we can capture output ────────────────────────────────────
from io import StringIO

from lexer       import Lexer, TokenType
from parser_     import Parser
from semantic    import SemanticAnalyzer
from interpreter import Interpreter
from errors      import LexerError, ParserError, SemanticError, RuntimeError_


# ─────────────────────────────────────────────────────────────────────────────
# Test runner infrastructure
# ─────────────────────────────────────────────────────────────────────────────

passed = 0
failed = 0


def run_test(name: str, fn):
    global passed, failed
    try:
        fn()
        print(f"  \033[92m✓  PASS\033[0m  {name}")
        passed += 1
    except AssertionError as e:
        print(f"  \033[91m✗  FAIL\033[0m  {name}")
        print(f"         {e}")
        failed += 1
    except Exception as e:
        print(f"  \033[91m✗  ERROR\033[0m {name}")
        traceback.print_exc()
        failed += 1


def execute(source: str, inputs: list = None) -> list:
    """Run the full pipeline and return the output lines."""
    tokens = Lexer(source).tokenize()
    ast    = Parser(tokens).parse()
    SemanticAnalyzer(ast).analyze()
    interp = Interpreter(ast, input_values=inputs)
    # Suppress stdout during tests
    old_stdout = sys.stdout
    sys.stdout = StringIO()
    try:
        result = interp.run()
    finally:
        sys.stdout = old_stdout
    return result


def expect_error(source: str, error_class, inputs: list = None):
    """Assert that compiling/running 'source' raises 'error_class'."""
    try:
        execute(source, inputs)
        raise AssertionError(f"Expected {error_class.__name__} but no error was raised")
    except error_class:
        pass   # expected


# =============================================================================
# TEST CASES
# =============================================================================

def section(title):
    print(f"\n\033[96m\033[1m{'─'*55}\033[0m")
    print(f"\033[96m\033[1m  {title}\033[0m")
    print(f"\033[96m\033[1m{'─'*55}\033[0m")


# ─────────────────────────────────────────────────────────────────────────────
# LEXER TESTS
# ─────────────────────────────────────────────────────────────────────────────
section("Lexer Tests")


def test_lex_keywords():
    tokens = Lexer("var input output if else while").tokenize()
    types  = [t.type for t in tokens if t.type != TokenType.EOF]
    assert types == ['VAR','INPUT','OUTPUT','IF','ELSE','WHILE'], f"Got {types}"

run_test("Keywords are recognised", test_lex_keywords)


def test_lex_operators():
    tokens = Lexer("+ - * / = == != < > <= >=").tokenize()
    types  = [t.type for t in tokens if t.type != TokenType.EOF]
    assert types == ['PLUS','MINUS','STAR','SLASH','ASSIGN',
                     'EQ','NEQ','LT','GT','LTE','GTE'], f"Got {types}"

run_test("All operators are recognised", test_lex_operators)


def test_lex_number():
    tokens = Lexer("12345").tokenize()
    assert tokens[0].value == 12345

run_test("Integer literal value is correct", test_lex_number)


def test_lex_identifier():
    tokens = Lexer("my_var_99").tokenize()
    assert tokens[0].type  == TokenType.IDENTIFIER
    assert tokens[0].value == 'my_var_99'

run_test("Identifier with underscores and digits", test_lex_identifier)


def test_lex_comment():
    tokens = Lexer("/* this is a comment */ 42").tokenize()
    assert tokens[0].value == 42

run_test("Block comment is skipped", test_lex_comment)


def test_lex_multiline_comment():
    tokens = Lexer("/* line1\nline2\nline3 */ 7").tokenize()
    assert tokens[0].value == 7

run_test("Multi-line block comment is skipped", test_lex_multiline_comment)


def test_lex_unterminated_comment():
    expect_error("/* oops", LexerError)

run_test("Unterminated comment raises LexerError", test_lex_unterminated_comment)


def test_lex_unknown_char():
    expect_error("@", LexerError)

run_test("Unknown character raises LexerError", test_lex_unknown_char)


# ─────────────────────────────────────────────────────────────────────────────
# PARSER TESTS
# ─────────────────────────────────────────────────────────────────────────────
section("Parser Tests")


def test_parse_var_decl():
    tokens = Lexer("var x;").tokenize()
    ast    = Parser(tokens).parse()
    from parser_ import VarDeclNode
    assert isinstance(ast.statements[0], VarDeclNode)
    assert ast.statements[0].name == 'x'

run_test("var declaration parsed correctly", test_parse_var_decl)


def test_parse_assign():
    tokens = Lexer("var x; x = 5 + 3;").tokenize()
    ast    = Parser(tokens).parse()
    from parser_ import AssignNode, BinOpNode
    stmt = ast.statements[1]
    assert isinstance(stmt, AssignNode)
    assert isinstance(stmt.expr, BinOpNode)

run_test("Assignment with binary expression parsed", test_parse_assign)


def test_parse_output():
    tokens = Lexer("var x; x = 1; output x;").tokenize()
    ast    = Parser(tokens).parse()
    from parser_ import OutputNode
    assert isinstance(ast.statements[2], OutputNode)

run_test("output statement parsed", test_parse_output)


def test_parse_precedence():
    """2 + 3 * 4 must yield BinOp(2 + BinOp(3 * 4)), not BinOp(BinOp(2+3) * 4)"""
    tokens = Lexer("var r; r = 2 + 3 * 4;").tokenize()
    ast    = Parser(tokens).parse()
    from parser_ import BinOpNode
    expr = ast.statements[1].expr   # the right-hand side of r = ...
    assert isinstance(expr, BinOpNode) and expr.op == '+'
    assert isinstance(expr.right, BinOpNode) and expr.right.op == '*'

run_test("Operator precedence: * before +", test_parse_precedence)


def test_parse_parens():
    """(2 + 3) * 4 — parentheses override precedence"""
    tokens = Lexer("var r; r = (2 + 3) * 4;").tokenize()
    ast    = Parser(tokens).parse()
    from parser_ import BinOpNode
    expr = ast.statements[1].expr
    assert isinstance(expr, BinOpNode) and expr.op == '*'
    assert isinstance(expr.left, BinOpNode) and expr.left.op == '+'

run_test("Parentheses override precedence", test_parse_parens)


def test_parse_if_else():
    src = "var x; x = 1; if (x == 1) { output x; } else { output 0; }"
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    from parser_ import IfNode
    assert isinstance(ast.statements[2], IfNode)
    assert len(ast.statements[2].else_body) == 1

run_test("if-else parsed with both branches", test_parse_if_else)


def test_parse_while():
    src = "var i; i = 0; while (i < 3) { i = i + 1; }"
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    from parser_ import WhileNode
    assert isinstance(ast.statements[2], WhileNode)

run_test("while loop parsed", test_parse_while)


def test_parse_missing_semicolon():
    try:
        tokens = Lexer("var x").tokenize()
        Parser(tokens).parse()
        raise AssertionError("Expected ParserError")
    except ParserError:
        pass

run_test("Missing semicolon raises ParserError", test_parse_missing_semicolon)


# ─────────────────────────────────────────────────────────────────────────────
# SEMANTIC TESTS
# ─────────────────────────────────────────────────────────────────────────────
section("Semantic Analysis Tests")


def test_sem_undeclared_var():
    expect_error("x = 5;", SemanticError)

run_test("Assignment to undeclared variable raises SemanticError", test_sem_undeclared_var)


def test_sem_use_before_declare():
    expect_error("output x;", SemanticError)

run_test("Using undeclared variable in output raises SemanticError", test_sem_use_before_declare)


def test_sem_double_declare():
    expect_error("var x; var x;", SemanticError)

run_test("Double declaration raises SemanticError", test_sem_double_declare)


def test_sem_div_by_zero():
    expect_error("var x; x = 5 / 0;", SemanticError)

run_test("Literal division by zero detected at semantic phase", test_sem_div_by_zero)


def test_sem_valid_program():
    """A correct program should pass without error."""
    src = "var x; var y; x = 10; y = x + 5; output y;"
    tokens = Lexer(src).tokenize()
    ast    = Parser(tokens).parse()
    SemanticAnalyzer(ast).analyze()   # must not raise

run_test("Valid program passes semantic analysis", test_sem_valid_program)


# ─────────────────────────────────────────────────────────────────────────────
# INTERPRETER / EXECUTION TESTS
# ─────────────────────────────────────────────────────────────────────────────
section("Interpreter / Execution Tests")


def test_exec_arithmetic():
    src = "var r; r = 2 + 3 * 4; output r;"
    out = execute(src)
    assert out == ['14'], f"Expected ['14'] got {out}"

run_test("Arithmetic: 2 + 3 * 4 = 14", test_exec_arithmetic)


def test_exec_parens():
    src = "var r; r = (2 + 3) * 4; output r;"
    out = execute(src)
    assert out == ['20'], f"Expected ['20'] got {out}"

run_test("Arithmetic with parens: (2+3)*4 = 20", test_exec_parens)


def test_exec_integer_division():
    src = "var r; r = 7 / 2; output r;"
    out = execute(src)
    assert out == ['3'], f"Expected ['3'] (integer division) got {out}"

run_test("Integer division: 7 / 2 = 3", test_exec_integer_division)


def test_exec_input_output():
    src = "var x; input x; output x;"
    out = execute(src, inputs=['42'])
    assert out == ['42'], f"Got {out}"

run_test("input then output round-trips a value", test_exec_input_output)


def test_exec_if_true():
    src = "var x; x = 5; if (x > 3) { output 1; } else { output 0; }"
    out = execute(src)
    assert out == ['1'], f"Got {out}"

run_test("if-else: true branch taken", test_exec_if_true)


def test_exec_if_false():
    src = "var x; x = 2; if (x > 3) { output 1; } else { output 0; }"
    out = execute(src)
    assert out == ['0'], f"Got {out}"

run_test("if-else: false branch taken", test_exec_if_false)


def test_exec_while():
    src = "var i; var s; i = 1; s = 0; while (i <= 5) { s = s + i; i = i + 1; } output s;"
    out = execute(src)
    assert out == ['15'], f"Sum 1-5 should be 15, got {out}"

run_test("while loop: sum 1..5 = 15", test_exec_while)


def test_exec_negative_result():
    src = "var r; r = 3 - 10; output r;"
    out = execute(src)
    assert out == ['-7'], f"Got {out}"

run_test("Negative result: 3 - 10 = -7", test_exec_negative_result)


def test_exec_complex_program():
    """GCD via Euclidean algorithm."""
    src = """
    var a;
    var b;
    var tmp;
    input a;
    input b;
    while (b != 0) {
        tmp = b;
        b = a - (a / b) * b;
        a = tmp;
    }
    output a;
    """
    # gcd(48, 18) = 6
    out = execute(src, inputs=['48', '18'])
    assert out == ['6'], f"GCD(48,18) should be 6, got {out}"

run_test("GCD program: gcd(48, 18) = 6", test_exec_complex_program)


def test_exec_multiple_outputs():
    src = "var x; x = 1; output x; output x + 1; output x + 2;"
    out = execute(src)
    assert out == ['1', '2', '3'], f"Got {out}"

run_test("Multiple output statements", test_exec_multiple_outputs)


def test_exec_uninitialized_var():
    src = "var x; output x;"
    try:
        execute(src)
        raise AssertionError("Expected RuntimeError_")
    except RuntimeError_:
        pass

run_test("Using uninitialized variable raises RuntimeError_", test_exec_uninitialized_var)


# ─────────────────────────────────────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────────────────────────────────────

total = passed + failed
print(f"\n{'═'*55}")
print(f"  Results: {passed}/{total} tests passed", end="")
if failed == 0:
    print(f"  \033[92m🎉 All tests passed!\033[0m")
else:
    print(f"  \033[91m({failed} failed)\033[0m")
print(f"{'═'*55}\n")

sys.exit(0 if failed == 0 else 1)
