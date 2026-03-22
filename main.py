#!/usr/bin/env python3
# =============================================================================
# main.py — Mini-Compiler Entry Point
# =============================================================================
# Wires the four phases together:
#   Lexer → Parser → Semantic Analyzer → Interpreter
#
# Usage (interactive):
#   python main.py
#   python main.py myprogram.txt
#
# Usage (embedded):
#   from main import compile_and_run
#   compile_and_run(source_code, input_values=['10', '5'])
# =============================================================================

import sys
import os

from lexer       import Lexer
from parser_     import Parser
from semantic    import SemanticAnalyzer
from interpreter import Interpreter
from errors      import LexerError, ParserError, SemanticError, RuntimeError_


# ─────────────────────────────────────────────────────────────────────────────
# Pretty-print helpers
# ─────────────────────────────────────────────────────────────────────────────

RESET  = '\033[0m'
BOLD   = '\033[1m'
RED    = '\033[91m'
GREEN  = '\033[92m'
YELLOW = '\033[93m'
CYAN   = '\033[96m'


def _header(text: str, color: str = CYAN):
    width = 60
    bar   = '─' * width
    print(f"\n{color}{BOLD}{bar}")
    print(f"  {text}")
    print(f"{bar}{RESET}")


def _ok(text: str):
    print(f"  {GREEN}✓  {text}{RESET}")


def _fail(text: str):
    print(f"  {RED}✗  {text}{RESET}")


# ─────────────────────────────────────────────────────────────────────────────
# Core pipeline
# ─────────────────────────────────────────────────────────────────────────────

def compile_and_run(
    source:       str,
    input_values: list = None,
    verbose:      bool = False,
) -> list:
    """
    Run the full compiler pipeline on 'source'.

    Parameters
    ----------
    source       : source code string
    input_values : list of strings to feed as user input (None = interactive)
    verbose      : if True, print tokens and AST after each phase

    Returns
    -------
    list of output strings produced by 'output' statements
    """

    # ── Phase 1: Lexical Analysis ─────────────────────────────────────
    _header("Phase 1 — Lexical Analysis")
    try:
        tokens = Lexer(source).tokenize()
        _ok(f"Tokenized successfully  ({len(tokens)-1} tokens)")
    except LexerError as e:
        _fail(str(e))
        sys.exit(1)

    if verbose:
        print()
        for tok in tokens:
            print(f"    {tok}")

    # ── Phase 2: Syntax Analysis ──────────────────────────────────────
    _header("Phase 2 — Syntax Analysis (Parsing)")
    try:
        ast = Parser(tokens).parse()
        _ok(f"Parsed successfully  ({len(ast.statements)} top-level statements)")
    except ParserError as e:
        _fail(str(e))
        sys.exit(1)

    if verbose:
        print()
        for stmt in ast.statements:
            print(f"    {stmt}")

    # ── Phase 3: Semantic Analysis ────────────────────────────────────
    _header("Phase 3 — Semantic Analysis")
    try:
        SemanticAnalyzer(ast).analyze()
        _ok("Semantic checks passed — no errors found")
    except SemanticError as e:
        _fail(str(e))
        sys.exit(1)

    # ── Phase 4: Execution ────────────────────────────────────────────
    _header("Phase 4 — Execution", color=YELLOW)
    try:
        interp  = Interpreter(ast, input_values=input_values)
        outputs = interp.run()
    except RuntimeError_ as e:
        _fail(str(e))
        sys.exit(1)

    _header("Done", color=GREEN)
    return outputs


# ─────────────────────────────────────────────────────────────────────────────
# CLI entry point
# ─────────────────────────────────────────────────────────────────────────────

_REPL_HELP = """\
Mini-Compiler REPL
──────────────────
Enter source code line by line.
Type 'RUN'  to compile and execute.
Type 'QUIT' to exit.
Type 'HELP' for this message.
"""

def _run_repl():
    """Simple multi-line REPL for interactive experimentation."""
    print(_REPL_HELP)
    lines = []
    while True:
        try:
            line = input("» ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        cmd = line.strip().upper()
        if cmd == 'QUIT':
            print("Bye!")
            break
        elif cmd == 'HELP':
            print(_REPL_HELP)
        elif cmd == 'RUN':
            source = '\n'.join(lines)
            lines  = []
            if source.strip():
                compile_and_run(source, verbose=False)
            else:
                print("  (no code to run)")
        else:
            lines.append(line)


def main():
    if len(sys.argv) == 2:
        path = sys.argv[1]
        if not os.path.exists(path):
            print(f"Error: file '{path}' not found.")
            sys.exit(1)
        with open(path) as f:
            source = f.read()
        compile_and_run(source, verbose='--verbose' in sys.argv)
    else:
        _run_repl()


if __name__ == '__main__':
    main()
