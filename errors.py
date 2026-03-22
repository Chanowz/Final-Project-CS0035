# =============================================================================
# errors.py — Custom Exception Classes
# =============================================================================
# Centralising errors lets us display them with consistent formatting and
# catch each phase's failures independently in main.py.
# =============================================================================


class CompilerError(Exception):
    """Base class for all compiler errors."""

    def __init__(self, message: str, line):
        self.message = message
        self.line    = line
        super().__init__(str(self))

    def __str__(self):
        if self.line:
            return f"[Line {self.line}] {self.phase}: {self.message}"
        return f"{self.phase}: {self.message}"

    # Subclasses set this to identify the compilation phase
    phase = "Error"


class LexerError(CompilerError):
    phase = "Lexer Error"


class ParserError(CompilerError):
    phase = "Parser Error"


class SemanticError(CompilerError):
    phase = "Semantic Error"


# We name our runtime error with a trailing underscore to avoid shadowing
# Python's own built-in RuntimeError.
class RuntimeError_(CompilerError):
    phase = "Runtime Error"
