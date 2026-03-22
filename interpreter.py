# =============================================================================
# interpreter.py — Tree-Walk Interpreter
# =============================================================================
# Responsibility: Execute the validated AST directly.
#
# Strategy: "tree-walk" — recursively visit each node and return its value.
# No bytecode, no JIT — just Python function calls.  Simple and correct.
#
# Variable storage uses an ENVIRONMENT stack (list of dicts) mirroring the
# scope stack used during semantic analysis.
# =============================================================================

from parser_ import (
    ProgramNode, VarDeclNode, AssignNode, InputNode, OutputNode,
    IfNode, WhileNode, ConditionNode, BinOpNode, NumberNode, IdentifierNode
)
from errors import RuntimeError_ 


class Environment:
    """
    Hierarchical variable store.

    Variables live in 'frames' (dicts).  The innermost frame is checked first,
    then outer frames — matching Python's own scoping behaviour.
    """

    def __init__(self):
        self._frames = [{}]   # start with the global frame

    # ── Frame management ─────────────────────────────────────────────────

    def push(self):
        """Enter a new (inner) scope."""
        self._frames.append({})

    def pop(self):
        """Leave the current scope; its variables are destroyed."""
        if len(self._frames) > 1:
            self._frames.pop()

    # ── Variable operations ──────────────────────────────────────────────

    def declare(self, name: str):
        """Reserve a slot for 'name' in the current frame (value = None)."""
        self._frames[-1][name] = None

    def set(self, name: str, value: int, line: int):
        """
        Assign 'value' to 'name' in the nearest enclosing frame that holds it.
        Raises RuntimeError_ if the name is not found (should never happen
        after semantic analysis, but kept as a safety net).
        """
        for frame in reversed(self._frames):
            if name in frame:
                frame[name] = value
                return
        raise RuntimeError_(f"Variable '{name}' not found in environment", line)

    def get(self, name: str, line: int) -> int:
        """
        Look up 'name' through all frames.
        Raises RuntimeError_ if uninitialized (value is None).
        """
        for frame in reversed(self._frames):
            if name in frame:
                val = frame[name]
                if val is None:
                    raise RuntimeError_(
                        f"Variable '{name}' is used before being assigned a value",
                        line
                    )
                return val
        raise RuntimeError_(f"Variable '{name}' not found", line)


# =============================================================================
# Interpreter
# =============================================================================

class Interpreter:
    """
    Executes a semantically validated AST.

    Usage:
        Interpreter(ast).run()

    For testing without stdin you can supply a list of strings as 'input_values':
        Interpreter(ast, input_values=['10', '5']).run()
    """

    def __init__(self, ast: ProgramNode, input_values: list = None):
        self.ast          = ast
        self.env          = Environment()
        self.output       = []            # collected output lines
        # Allow callers to pre-supply input (useful for testing)
        self._input_queue = list(input_values) if input_values else None

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def run(self) -> list:
        """
        Execute the program.
        Returns the list of output strings (also printed to stdout).
        """
        self._exec_program(self.ast)
        return self.output

    # ------------------------------------------------------------------
    # Statement executors
    # ------------------------------------------------------------------

    def _exec_program(self, node: ProgramNode):
        for stmt in node.statements:
            self._exec_stmt(stmt)

    def _exec_stmt(self, node):
        """Dispatch to the right executor."""
        if   isinstance(node, VarDeclNode): self._exec_var_decl(node)
        elif isinstance(node, AssignNode):  self._exec_assign(node)
        elif isinstance(node, InputNode):   self._exec_input(node)
        elif isinstance(node, OutputNode):  self._exec_output(node)
        elif isinstance(node, IfNode):      self._exec_if(node)
        elif isinstance(node, WhileNode):   self._exec_while(node)
        else:
            raise RuntimeError_(f"Unknown statement: {type(node).__name__}", 0)

    def _exec_var_decl(self, node: VarDeclNode):
        """var x; — allocate a slot; variable starts as None (uninitialized)."""
        self.env.declare(node.name)

    def _exec_assign(self, node: AssignNode):
        """x = expr; — evaluate expr, store result."""
        value = self._eval_expr(node.expr)
        self.env.set(node.name, value, node.line)

    def _exec_input(self, node: InputNode):
        """input x; — read an integer from the user (or the input queue)."""
        if self._input_queue is not None:
            # Testing mode: consume the next pre-supplied value
            if not self._input_queue:
                raise RuntimeError_(
                    f"No more input values available for variable '{node.name}'",
                    node.line
                )
            raw = self._input_queue.pop(0)
        else:
            # Interactive mode: prompt the user
            raw = input(f"  → Enter value for '{node.name}': ")

        try:
            value = int(raw)
        except ValueError:
            raise RuntimeError_(
                f"Input for '{node.name}' must be an integer, got '{raw}'",
                node.line
            )
        self.env.set(node.name, value, node.line)

    def _exec_output(self, node: OutputNode):
        """output expr; — evaluate and print."""
        value = self._eval_expr(node.expr)
        line  = str(value)
        self.output.append(line)
        print(line)   # also echo to real stdout

    def _exec_if(self, node: IfNode):
        """if (cond) { ... } else { ... }"""
        if self._eval_condition(node.condition):
            self.env.push()
            for stmt in node.body:
                self._exec_stmt(stmt)
            self.env.pop()
        elif node.else_body:
            self.env.push()
            for stmt in node.else_body:
                self._exec_stmt(stmt)
            self.env.pop()

    def _exec_while(self, node: WhileNode):
        """while (cond) { ... }"""
        # Safety guard: prevent infinite loops from hanging the process
        MAX_ITERATIONS = 100_000
        iterations = 0
        while self._eval_condition(node.condition):
            iterations += 1
            if iterations > MAX_ITERATIONS:
                raise RuntimeError_(
                    f"Possible infinite loop detected (exceeded {MAX_ITERATIONS:,} iterations)",
                    node.line
                )
            self.env.push()
            for stmt in node.body:
                self._exec_stmt(stmt)
            self.env.pop()

    # ------------------------------------------------------------------
    # Expression evaluators — return int
    # ------------------------------------------------------------------

    def _eval_expr(self, node) -> int:
        if isinstance(node, NumberNode):
            return node.value

        if isinstance(node, IdentifierNode):
            return self.env.get(node.name, node.line)

        if isinstance(node, BinOpNode):
            left  = self._eval_expr(node.left)
            right = self._eval_expr(node.right)
            op    = node.op

            if op == '+': return left + right
            if op == '-': return left - right
            if op == '*': return left * right
            if op == '/':
                if right == 0:
                    raise RuntimeError_("Division by zero", node.line)
                return left // right   # integer division (no floats in our language)
            raise RuntimeError_(f"Unknown operator '{op}'", node.line)

        raise RuntimeError_(f"Unknown expression node: {type(node).__name__}", 0)

    # ------------------------------------------------------------------
    # Condition evaluator — returns bool
    # ------------------------------------------------------------------

    def _eval_condition(self, node: ConditionNode) -> bool:
        left  = self._eval_expr(node.left)
        right = self._eval_expr(node.right)
        op    = node.op

        if op == '==': return left == right
        if op == '!=': return left != right
        if op == '<':  return left <  right
        if op == '>':  return left >  right
        if op == '<=': return left <= right
        if op == '>=': return left >= right
        raise RuntimeError_(f"Unknown comparison operator '{op}'", node.line)
