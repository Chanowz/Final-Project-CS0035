# =============================================================================
# semantic.py — Semantic Analyzer
# =============================================================================
# Responsibility: Walk the AST and enforce rules that the grammar alone
# cannot catch:
#   1. A variable must be declared (with 'var') before it is used.
#   2. A variable cannot be declared twice in the same scope.
#   3. The target of 'input' and 'assign' must be a declared variable.
#
# The analyser uses a simple SYMBOL TABLE (set of declared names).
# For bonus if/while support we maintain a SCOPE STACK so inner blocks
# can reference outer variables but not the other way around.
# =============================================================================

from parser_ import (
    ProgramNode, VarDeclNode, AssignNode, InputNode, OutputNode,
    IfNode, WhileNode, ConditionNode, BinOpNode, NumberNode, IdentifierNode
)
from errors import SemanticError


class SymbolTable:
    """
    A thin wrapper around a set of declared variable names.
    Supports nested scopes via a stack of sets.
    """

    def __init__(self):
        # Stack of scopes; each scope is a set of names declared in that scope
        self._scopes = [set()]   # global scope is always present

    # ── Scope management ────────────────────────────────────────────────

    def enter_scope(self):
        """Push a new (inner) scope onto the stack."""
        self._scopes.append(set())

    def exit_scope(self):
        """Pop the innermost scope — variables declared inside are forgotten."""
        if len(self._scopes) > 1:
            self._scopes.pop()

    # ── Symbol operations ────────────────────────────────────────────────

    def declare(self, name: str, line: int):
        """
        Add 'name' to the current (innermost) scope.
        Raise SemanticError if it was already declared in this exact scope.
        """
        current_scope = self._scopes[-1]
        if name in current_scope:
            raise SemanticError(
                f"Variable '{name}' has already been declared in this scope",
                line
            )
        current_scope.add(name)

    def is_declared(self, name: str) -> bool:
        """Return True if 'name' is declared in any enclosing scope."""
        for scope in reversed(self._scopes):
            if name in scope:
                return True
        return False

    def check(self, name: str, line: int):
        """Assert that 'name' has been declared; raise if not."""
        if not self.is_declared(name):
            raise SemanticError(
                f"Variable '{name}' used before declaration",
                line
            )


# =============================================================================
# SemanticAnalyzer
# =============================================================================

class SemanticAnalyzer:
    """
    Walks the AST nodes and validates semantic rules.

    Usage:
        SemanticAnalyzer(ast).analyze()   # raises SemanticError on problems
    """

    def __init__(self, ast: ProgramNode):
        self.ast    = ast
        self.table  = SymbolTable()
        self.errors = []   # collect all errors before aborting (nice UX)

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def analyze(self):
        """
        Run semantic analysis on the entire program.
        Collects ALL errors rather than stopping at the first one,
        so the user sees the complete list in one go.
        """
        self._visit_program(self.ast)
        if self.errors:
            # Re-raise the collected errors as one combined message
            messages = '\n'.join(str(e) for e in self.errors)
            raise SemanticError(f"Semantic errors found:\n{messages}", line=None)

    # ------------------------------------------------------------------
    # Visitor methods — one per AST node type
    # ------------------------------------------------------------------

    def _visit_program(self, node: ProgramNode):
        for stmt in node.statements:
            self._visit_stmt(stmt)

    def _visit_stmt(self, node):
        """Dispatch to the correct handler based on node type."""
        if   isinstance(node, VarDeclNode): self._visit_var_decl(node)
        elif isinstance(node, AssignNode):  self._visit_assign(node)
        elif isinstance(node, InputNode):   self._visit_input(node)
        elif isinstance(node, OutputNode):  self._visit_output(node)
        elif isinstance(node, IfNode):      self._visit_if(node)
        elif isinstance(node, WhileNode):   self._visit_while(node)
        else:
            self.errors.append(SemanticError(f"Unknown statement node: {type(node).__name__}", 0))

    def _visit_var_decl(self, node: VarDeclNode):
        """var x; — add 'x' to the current scope's symbol table."""
        try:
            self.table.declare(node.name, node.line)
        except SemanticError as e:
            self.errors.append(e)

    def _visit_assign(self, node: AssignNode):
        """x = expr; — 'x' must be declared; validate expr too."""
        try:
            self.table.check(node.name, node.line)
        except SemanticError as e:
            self.errors.append(e)
        self._visit_expr(node.expr)

    def _visit_input(self, node: InputNode):
        """input x; — 'x' must be declared."""
        try:
            self.table.check(node.name, node.line)
        except SemanticError as e:
            self.errors.append(e)

    def _visit_output(self, node: OutputNode):
        """output expr; — validate the expression."""
        self._visit_expr(node.expr)

    def _visit_if(self, node: IfNode):
        """if (cond) { ... } else { ... } — check cond and both branches."""
        self._visit_condition(node.condition)

        # Each branch gets its own inner scope
        self.table.enter_scope()
        for stmt in node.body:
            self._visit_stmt(stmt)
        self.table.exit_scope()

        if node.else_body:
            self.table.enter_scope()
            for stmt in node.else_body:
                self._visit_stmt(stmt)
            self.table.exit_scope()

    def _visit_while(self, node: WhileNode):
        """while (cond) { ... } — check cond and body."""
        self._visit_condition(node.condition)
        self.table.enter_scope()
        for stmt in node.body:
            self._visit_stmt(stmt)
        self.table.exit_scope()

    def _visit_condition(self, node: ConditionNode):
        """left op right — both sides are expressions."""
        self._visit_expr(node.left)
        self._visit_expr(node.right)

    def _visit_expr(self, node):
        """Recursively validate an expression node."""
        if isinstance(node, NumberNode):
            pass   # always valid

        elif isinstance(node, IdentifierNode):
            try:
                self.table.check(node.name, node.line)
            except SemanticError as e:
                self.errors.append(e)

        elif isinstance(node, BinOpNode):
            self._visit_expr(node.left)
            self._visit_expr(node.right)
            # Division by a literal zero is a semantic warning
            if node.op == '/' and isinstance(node.right, NumberNode) and node.right.value == 0:
                self.errors.append(
                    SemanticError("Division by zero detected", node.line)
                )

        else:
            self.errors.append(
                SemanticError(f"Unknown expression node: {type(node).__name__}", 0)
            )
