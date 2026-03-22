# =============================================================================
# lexer.py — Lexical Analyzer (Tokenizer)
# =============================================================================
# Responsibility: Read raw source code → produce a stream of tokens.
# A token is a (type, value, line) triple.  The parser consumes this stream.
# =============================================================================

import re
from errors import LexerError

# ---------------------------------------------------------------------------
# Token types — every meaningful "word" in our language gets one of these
# ---------------------------------------------------------------------------
class TokenType:
    # Literals & identifiers
    NUMBER     = 'NUMBER'       # integer literal, e.g. 42
    IDENTIFIER = 'IDENTIFIER'   # variable name, e.g. myVar

    # Keywords (reserved words the user cannot use as variable names)
    VAR    = 'VAR'
    INPUT  = 'INPUT'
    OUTPUT = 'OUTPUT'
    IF     = 'IF'
    ELSE   = 'ELSE'
    WHILE  = 'WHILE'

    # Arithmetic operators
    PLUS   = 'PLUS'    # +
    MINUS  = 'MINUS'   # -
    STAR   = 'STAR'    # *
    SLASH  = 'SLASH'   # /

    # Assignment
    ASSIGN = 'ASSIGN'  # =

    # Comparison operators (for if / while conditions)
    EQ  = 'EQ'   # ==
    NEQ = 'NEQ'  # !=
    LT  = 'LT'   # <
    GT  = 'GT'   # >
    LTE = 'LTE'  # <=
    GTE = 'GTE'  # >=

    # Grouping & structure
    LPAREN    = 'LPAREN'    # (
    RPAREN    = 'RPAREN'    # )
    LBRACE    = 'LBRACE'    # {
    RBRACE    = 'RBRACE'    # }
    SEMICOLON = 'SEMICOLON' # ;

    # Sentinel
    EOF = 'EOF'             # end of input


# Map reserved words to their token type so we can detect them quickly
KEYWORDS = {
    'var':   TokenType.VAR,
    'input': TokenType.INPUT,
    'output':TokenType.OUTPUT,
    'if':    TokenType.IF,
    'else':  TokenType.ELSE,
    'while': TokenType.WHILE,
}


# ---------------------------------------------------------------------------
# Token — a simple data container
# ---------------------------------------------------------------------------
class Token:
    def __init__(self, type_: str, value, line: int):
        self.type  = type_    # one of the TokenType constants
        self.value = value    # the actual text / numeric value
        self.line  = line     # source line number (for error messages)

    def __repr__(self):
        return f'Token({self.type}, {self.value!r}, line={self.line})'


# ---------------------------------------------------------------------------
# Lexer — the main tokenizer class
# ---------------------------------------------------------------------------
class Lexer:
    """
    Converts a source-code string into a list of Token objects.

    Usage:
        tokens = Lexer(source_code).tokenize()
    """

    def __init__(self, source: str):
        self.source = source   # full source code string
        self.pos    = 0        # current character index
        self.line   = 1        # current line (for error reporting)
        self.tokens = []       # output list

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------
    def tokenize(self) -> list:
        """Walk the source code and return the complete token list."""
        while self.pos < len(self.source):
            self._next_token()

        # Append a sentinel so the parser never reads past the end
        self.tokens.append(Token(TokenType.EOF, None, self.line))
        return self.tokens

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _current(self) -> str:
        """Return current character without advancing."""
        return self.source[self.pos] if self.pos < len(self.source) else ''

    def _peek(self) -> str:
        """Look one character ahead without advancing."""
        next_pos = self.pos + 1
        return self.source[next_pos] if next_pos < len(self.source) else ''

    def _advance(self) -> str:
        """Consume and return the current character."""
        ch = self.source[self.pos]
        self.pos += 1
        if ch == '\n':
            self.line += 1
        return ch

    def _add(self, type_: str, value):
        """Append a new token to the output list."""
        self.tokens.append(Token(type_, value, self.line))

    # ------------------------------------------------------------------
    # Core dispatch — called once per "start of token"
    # ------------------------------------------------------------------
    def _next_token(self):
        ch = self._current()

        # ── Skip whitespace ──────────────────────────────────────────
        if ch in ' \t\r\n':
            self._advance()
            return

        # ── Skip block comments  /* ... */ ───────────────────────────
        if ch == '/' and self._peek() == '*':
            self._skip_comment()
            return

        # ── Integer literals ─────────────────────────────────────────
        if ch.isdigit():
            self._read_number()
            return

        # ── Identifiers & keywords ───────────────────────────────────
        if ch.isalpha() or ch == '_':
            self._read_identifier()
            return

        # ── Two-character comparison operators ───────────────────────
        two = ch + self._peek()
        if two == '==': self._advance(); self._advance(); self._add(TokenType.EQ,  '=='); return
        if two == '!=': self._advance(); self._advance(); self._add(TokenType.NEQ, '!='); return
        if two == '<=': self._advance(); self._advance(); self._add(TokenType.LTE, '<='); return
        if two == '>=': self._advance(); self._advance(); self._add(TokenType.GTE, '>='); return

        # ── Single-character tokens ───────────────────────────────────
        single_map = {
            '+': TokenType.PLUS,
            '-': TokenType.MINUS,
            '*': TokenType.STAR,
            '/': TokenType.SLASH,
            '=': TokenType.ASSIGN,
            '<': TokenType.LT,
            '>': TokenType.GT,
            '(': TokenType.LPAREN,
            ')': TokenType.RPAREN,
            '{': TokenType.LBRACE,
            '}': TokenType.RBRACE,
            ';': TokenType.SEMICOLON,
        }
        if ch in single_map:
            self._advance()
            self._add(single_map[ch], ch)
            return

        # ── Unknown character → lexer error ──────────────────────────
        raise LexerError(f"Unexpected character '{ch}'", self.line)

    # ------------------------------------------------------------------
    # Specialised readers
    # ------------------------------------------------------------------
    def _skip_comment(self):
        """Consume everything from /* up to and including */."""
        start_line = self.line
        self._advance()  # '/'
        self._advance()  # '*'
        while self.pos < len(self.source):
            if self._current() == '*' and self._peek() == '/':
                self._advance()  # '*'
                self._advance()  # '/'
                return
            self._advance()
        # If we reach here the comment was never closed
        raise LexerError("Unterminated block comment", start_line)

    def _read_number(self):
        """Consume a sequence of digits and emit a NUMBER token."""
        start = self.pos
        while self.pos < len(self.source) and self._current().isdigit():
            self._advance()
        value = int(self.source[start:self.pos])
        self._add(TokenType.NUMBER, value)

    def _read_identifier(self):
        """Consume a word and emit either a KEYWORD or IDENTIFIER token."""
        start = self.pos
        while self.pos < len(self.source) and (
            self._current().isalnum() or self._current() == '_'
        ):
            self._advance()
        word = self.source[start:self.pos]
        # Check if the word is a reserved keyword; otherwise it's an identifier
        token_type = KEYWORDS.get(word, TokenType.IDENTIFIER)
        self._add(token_type, word)
