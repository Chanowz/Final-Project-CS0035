# =============================================================================
# parser_.py — Syntax Analyzer + AST Node Definitions
# =============================================================================
# Responsibility:
#   1. Define AST node classes (one per grammar rule).
#   2. Consume the token stream produced by the Lexer and build the AST.
#
# The parser uses "recursive-descent" — each grammar rule becomes a method.
# =============================================================================

from lexer import TokenType, Token
from errors import ParserError


# =============================================================================
# AST NODE DEFINITIONS
# =============================================================================
# Every node is a tiny data class.  The interpreter/semantic analyser will
# walk the tree and act on each node type.

class ProgramNode:
    """Root of the AST — holds a list of statements."""
    def __init__(self, statements: list):
        self.statements = statements

    def __repr__(self):
        return f'ProgramNode({self.statements})'


# ── Statement nodes ───────────────────────────────────────────────────────────

class VarDeclNode:
    """var x;  — declares a new integer variable."""
    def __init__(self, name: str, line: int):
        self.name = name
        self.line = line

    def __repr__(self):
        return f'VarDecl({self.name})'


class AssignNode:
    """x = expr;  — assigns an expression value to a variable."""
    def __init__(self, name: str, expr, line: int):
        self.name = name   # variable name (string)
        self.expr = expr   # any expression node
        self.line = line

    def __repr__(self):
        return f'Assign({self.name} = {self.expr})'


class InputNode:
    """input x;  — reads an integer from stdin into variable x."""
    def __init__(self, name: str, line: int):
        self.name = name
        self.line = line

    def __repr__(self):
        return f'Input({self.name})'


class OutputNode:
    """output expr;  — prints the result of an expression to stdout."""
    def __init__(self, expr, line: int):
        self.expr = expr
        self.line = line

    def __repr__(self):
        return f'Output({self.expr})'


class IfNode:
    """if (condition) { body } [else { else_body }]  — conditional branch."""
    def __init__(self, condition, body: list, else_body: list, line: int):
        self.condition = condition   # ConditionNode
        self.body      = body        # list of statement nodes (true branch)
        self.else_body = else_body   # list of statement nodes (false branch, may be empty)
        self.line      = line

    def __repr__(self):
        return f'If({self.condition}, then={self.body}, else={self.else_body})'


class WhileNode:
    """while (condition) { body }  — loop."""
    def __init__(self, condition, body: list, line: int):
        self.condition = condition
        self.body      = body
        self.line      = line

    def __repr__(self):
        return f'While({self.condition}, body={self.body})'


# ── Condition node ────────────────────────────────────────────────────────────

class ConditionNode:
    """left  op  right   e.g.  x == 5   or   a < b + 1"""
    def __init__(self, left, op: str, right, line: int):
        self.left  = left   # expression node
        self.op    = op     # string: '==', '!=', '<', '>', '<=', '>='
        self.right = right  # expression node
        self.line  = line

    def __repr__(self):
        return f'Condition({self.left} {self.op} {self.right})'


# ── Expression nodes ─────────────────────────────────────────────────────────

class BinOpNode:
    """Binary arithmetic operation: left (+|-|*|/) right"""
    def __init__(self, left, op: str, right, line: int):
        self.left  = left
        self.op    = op     # '+', '-', '*', '/'
        self.right = right
        self.line  = line

    def __repr__(self):
        return f'BinOp({self.left} {self.op} {self.right})'


class NumberNode:
    """An integer literal."""
    def __init__(self, value: int, line: int):
        self.value = value
        self.line  = line

    def __repr__(self):
        return f'Num({self.value})'


class IdentifierNode:
    """A variable reference inside an expression."""
    def __init__(self, name: str, line: int):
        self.name = name
        self.line = line

    def __repr__(self):
        return f'Var({self.name})'


# =============================================================================
# PARSER
# =============================================================================

class Parser:
    """
    Recursive-descent parser.

    Usage:
        ast = Parser(tokens).parse()
    """

    def __init__(self, tokens: list):
        self.tokens = tokens   # flat list from Lexer
        self.pos    = 0        # current index into tokens

    # ------------------------------------------------------------------
    # Token navigation helpers
    # ------------------------------------------------------------------

    def _current(self) -> Token:
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def _advance(self) -> Token:
        """Consume and return the current token."""
        tok = self.tokens[self.pos]
        if tok.type != TokenType.EOF:
            self.pos += 1
        return tok

    def _expect(self, token_type: str) -> Token:
        """
        Consume the current token only if its type matches.
        Raise a ParserError otherwise.
        """
        tok = self._current()
        if tok.type != token_type:
            raise ParserError(
                f"Expected '{token_type}' but got '{tok.type}' ('{tok.value}')",
                tok.line
            )
        return self._advance()

    def _match(self, *types) -> bool:
        """Return True (and advance) if the current token matches any type."""
        if self._current().type in types:
            self._advance()
            return True
        return False

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def parse(self) -> ProgramNode:
        """Parse the entire token stream and return the root ProgramNode."""
        statements = []
        while self._current().type != TokenType.EOF:
            statements.append(self._parse_statement())
        return ProgramNode(statements)

    # ------------------------------------------------------------------
    # Statement parsing — one method per grammar rule
    # ------------------------------------------------------------------

    def _parse_statement(self):
        tok = self._current()

        if tok.type == TokenType.VAR:
            return self._parse_var_decl()

        if tok.type == TokenType.INPUT:
            return self._parse_input()

        if tok.type == TokenType.OUTPUT:
            return self._parse_output()

        if tok.type == TokenType.IF:
            return self._parse_if()

        if tok.type == TokenType.WHILE:
            return self._parse_while()

        # Must be an assignment: IDENTIFIER = expr ;
        if tok.type == TokenType.IDENTIFIER:
            return self._parse_assign()

        raise ParserError(
            f"Unexpected token '{tok.value}' — expected a statement",
            tok.line
        )

    def _parse_var_decl(self) -> VarDeclNode:
        """var IDENTIFIER ;"""
        line = self._current().line
        self._expect(TokenType.VAR)
        name_tok = self._expect(TokenType.IDENTIFIER)
        self._expect(TokenType.SEMICOLON)
        return VarDeclNode(name_tok.value, line)

    def _parse_assign(self) -> AssignNode:
        """IDENTIFIER = expr ;"""
        name_tok = self._expect(TokenType.IDENTIFIER)
        self._expect(TokenType.ASSIGN)
        expr = self._parse_expr()
        self._expect(TokenType.SEMICOLON)
        return AssignNode(name_tok.value, expr, name_tok.line)

    def _parse_input(self) -> InputNode:
        """input IDENTIFIER ;"""
        line = self._current().line
        self._expect(TokenType.INPUT)
        name_tok = self._expect(TokenType.IDENTIFIER)
        self._expect(TokenType.SEMICOLON)
        return InputNode(name_tok.value, line)

    def _parse_output(self) -> OutputNode:
        """output expr ;"""
        line = self._current().line
        self._expect(TokenType.OUTPUT)
        expr = self._parse_expr()
        self._expect(TokenType.SEMICOLON)
        return OutputNode(expr, line)

    def _parse_if(self) -> IfNode:
        """if ( condition ) { statement* } [ else { statement* } ]"""
        line = self._current().line
        self._expect(TokenType.IF)
        self._expect(TokenType.LPAREN)
        condition = self._parse_condition()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.LBRACE)
        body = self._parse_block()
        self._expect(TokenType.RBRACE)

        # Optional else branch
        else_body = []
        if self._current().type == TokenType.ELSE:
            self._advance()   # consume 'else'
            self._expect(TokenType.LBRACE)
            else_body = self._parse_block()
            self._expect(TokenType.RBRACE)

        return IfNode(condition, body, else_body, line)

    def _parse_while(self) -> WhileNode:
        """while ( condition ) { statement* }"""
        line = self._current().line
        self._expect(TokenType.WHILE)
        self._expect(TokenType.LPAREN)
        condition = self._parse_condition()
        self._expect(TokenType.RPAREN)
        self._expect(TokenType.LBRACE)
        body = self._parse_block()
        self._expect(TokenType.RBRACE)
        return WhileNode(condition, body, line)

    def _parse_block(self) -> list:
        """Parse statements until we hit a closing brace or EOF."""
        stmts = []
        while self._current().type not in (TokenType.RBRACE, TokenType.EOF):
            stmts.append(self._parse_statement())
        return stmts

    # ------------------------------------------------------------------
    # Condition parsing
    # ------------------------------------------------------------------

    # Map token types to their operator string
    _CMP_OPS = {
        TokenType.EQ:  '==',
        TokenType.NEQ: '!=',
        TokenType.LT:  '<',
        TokenType.GT:  '>',
        TokenType.LTE: '<=',
        TokenType.GTE: '>=',
    }

    def _parse_condition(self) -> ConditionNode:
        """expr  cmp_op  expr"""
        line = self._current().line
        left = self._parse_expr()
        tok  = self._current()
        if tok.type not in self._CMP_OPS:
            raise ParserError(
                f"Expected a comparison operator (==, !=, <, >, <=, >=) "
                f"but got '{tok.value}'",
                tok.line
            )
        op = self._CMP_OPS[tok.type]
        self._advance()   # consume the operator
        right = self._parse_expr()
        return ConditionNode(left, op, right, line)

    # ------------------------------------------------------------------
    # Expression parsing  (respects operator precedence via layers)
    # ------------------------------------------------------------------
    # Precedence (low → high):
    #   addition / subtraction   → _parse_expr
    #   multiplication / division → _parse_term
    #   atoms                    → _parse_factor

    def _parse_expr(self):
        """expr → term (('+' | '-') term)*"""
        left = self._parse_term()
        while self._current().type in (TokenType.PLUS, TokenType.MINUS):
            op_tok = self._advance()
            right  = self._parse_term()
            left   = BinOpNode(left, op_tok.value, right, op_tok.line)
        return left

    def _parse_term(self):
        """term → factor (('*' | '/') factor)*"""
        left = self._parse_factor()
        while self._current().type in (TokenType.STAR, TokenType.SLASH):
            op_tok = self._advance()
            right  = self._parse_factor()
            left   = BinOpNode(left, op_tok.value, right, op_tok.line)
        return left

    def _parse_factor(self):
        """factor → NUMBER | IDENTIFIER | '(' expr ')'"""
        tok = self._current()

        if tok.type == TokenType.NUMBER:
            self._advance()
            return NumberNode(tok.value, tok.line)

        if tok.type == TokenType.IDENTIFIER:
            self._advance()
            return IdentifierNode(tok.value, tok.line)

        if tok.type == TokenType.LPAREN:
            self._advance()          # consume '('
            expr = self._parse_expr()
            self._expect(TokenType.RPAREN)
            return expr

        # Unary minus support: -expr
        if tok.type == TokenType.MINUS:
            self._advance()
            operand = self._parse_factor()
            # Represent as  0 - operand
            return BinOpNode(NumberNode(0, tok.line), '-', operand, tok.line)

        raise ParserError(
            f"Unexpected token '{tok.value}' in expression",
            tok.line
        )
