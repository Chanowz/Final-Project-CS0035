# =============================================================================
# server.py — Flask Web Server
# =============================================================================
# Connects the HTML frontend (index.html) to your Python compiler.
#
# How it works:
#   1. Serves index.html when you open the browser
#   2. Receives your code via POST /run
#   3. Runs it through the full compiler pipeline
#   4. Returns tokens, output, errors, symbol table as JSON
#
# Run with:
#   python server.py
# Then open:
#   http://localhost:5000
# =============================================================================

from flask import Flask, request, jsonify, send_from_directory
import os
import sys

# ── Import your existing compiler modules ─────────────────────────
from lexer       import Lexer, TokenType
from parser_     import Parser
from semantic    import SemanticAnalyzer
from interpreter import Interpreter
from errors      import LexerError, ParserError, SemanticError, RuntimeError_

# ── Flask app setup ───────────────────────────────────────────────
app = Flask(__name__, static_folder='.')


# =============================================================================
# ROUTES
# =============================================================================

@app.route('/')
def index():
    """Serve the HTML frontend."""
    return send_from_directory('.', 'index.html')


@app.route('/run', methods=['POST'])
def run_compiler():
    """
    Main endpoint — receives code + inputs, runs the compiler,
    returns a JSON object with:
      - tokens       : list of token strings for display
      - output       : list of output lines from 'output' statements
      - errors       : list of error message strings
      - symbol_table : dict of { variable_name: value or 'uninitialized' }
    """
    data        = request.get_json()
    source      = data.get('code', '')
    input_vals  = data.get('inputs', [])

    # Convert inputs to strings (the interpreter expects strings)
    input_strs  = [str(v) for v in input_vals]

    result = {
        'tokens':       [],
        'output':       [],
        'errors':       [],
        'symbol_table': {}
    }

    # ── Phase 1: Lexical Analysis ─────────────────────────────────
    try:
        tokens = Lexer(source).tokenize()
        # Format tokens as "(TYPE, value)" strings for the frontend
        result['tokens'] = _format_tokens(tokens)
    except LexerError as e:
        result['errors'].append(f'Lexical Error: {e.message} (line {e.line})')
        return jsonify(result)

    # ── Phase 2: Syntax Analysis ──────────────────────────────────
    try:
        ast = Parser(tokens).parse()
    except ParserError as e:
        result['errors'].append(f'Syntax Error: {e.message} (line {e.line})')
        return jsonify(result)

    # ── Phase 3: Semantic Analysis ────────────────────────────────
    try:
        SemanticAnalyzer(ast).analyze()
    except SemanticError as e:
        # SemanticError may contain multiple errors in the message
        for line in str(e.message).splitlines():
            line = line.strip()
            if line and 'Semantic errors found' not in line:
                result['errors'].append(f'Semantic Error: {line}')
        return jsonify(result)

    # ── Phase 4: Execution ────────────────────────────────────────
    try:
        interp = Interpreter(ast, input_values=input_strs)

        # Suppress print() output — we collect it via interp.output instead
        import io
        old_stdout = sys.stdout
        sys.stdout = io.StringIO()
        try:
            output_lines = interp.run()
        finally:
            sys.stdout = old_stdout

        result['output'] = output_lines

        # Build the symbol table from the interpreter's environment
        result['symbol_table'] = _build_symbol_table(interp.env)

    except RuntimeError_ as e:
        result['errors'].append(f'Runtime Error: {e.message} (line {e.line})')
        # Still return whatever was output before the error
        result['symbol_table'] = _build_symbol_table(interp.env)

    return jsonify(result)


# =============================================================================
# HELPERS
# =============================================================================

# Token types that map to "KEYWORD" category for the frontend color coding
_KEYWORD_TYPES = {
    TokenType.VAR, TokenType.INPUT, TokenType.OUTPUT,
    TokenType.IF, TokenType.ELSE, TokenType.WHILE
}

# Token types that map to "SYMBOL" category
_SYMBOL_TYPES = {
    TokenType.PLUS, TokenType.MINUS, TokenType.STAR, TokenType.SLASH,
    TokenType.ASSIGN, TokenType.EQ, TokenType.NEQ,
    TokenType.LT, TokenType.GT, TokenType.LTE, TokenType.GTE,
    TokenType.LPAREN, TokenType.RPAREN,
    TokenType.LBRACE, TokenType.RBRACE,
    TokenType.SEMICOLON
}


def _format_tokens(tokens: list) -> list:
    """
    Convert Token objects into strings the frontend can parse and colour-code.
    Format:  (CATEGORY, value)
    Categories: KEYWORD, IDENTIFIER, NUMBER, SYMBOL
    """
    result = []
    for tok in tokens:
        if tok.type == TokenType.EOF:
            continue   # don't show the EOF sentinel

        if tok.type in _KEYWORD_TYPES:
            category = 'KEYWORD'
        elif tok.type == TokenType.IDENTIFIER:
            category = 'IDENTIFIER'
        elif tok.type == TokenType.NUMBER:
            category = 'NUMBER'
        else:
            category = 'SYMBOL'

        result.append(f'({category}, {tok.value})')
    return result


def _build_symbol_table(env) -> dict:
    """
    Flatten the interpreter's Environment frame stack into a single dict.
    Variables that were declared but never assigned show as 'uninitialized'.
    """
    table = {}
    # Walk from outermost to innermost so inner values override outer ones
    for frame in env._frames:
        for name, value in frame.items():
            table[name] = value if value is not None else 'uninitialized'
    return table


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == '__main__':
    port = 5000
    print()
    print('  ┌─────────────────────────────────────────┐')
    print('  │        Mini Compiler — Web Server       │')
    print('  ├─────────────────────────────────────────┤')
    print(f'  │  Open your browser and go to:           │')
    print(f'  │  → http://localhost:{port}                 │')
    print('  │                                         │')
    print('  │  Press Ctrl+C to stop the server        │')
    print('  └─────────────────────────────────────────┘')
    print()
    app.run(debug=False, port=port)
