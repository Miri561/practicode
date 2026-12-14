"""Domain errors. Every error carries a machine code and a hint for the model."""


class KeyboardFixerError(Exception):
    def __init__(self, code: str, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
