"""Contract refusals contain only service-defined codes and field paths."""


class Refusal(Exception):
    def __init__(self, code: str, path: str = "", status: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.path = path
        self.status = status
