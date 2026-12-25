"""Errors that the server turns into HTTP responses."""


class NotFoundError(KeyError):
    """Something the caller named does not exist (HTTP 404)."""

    def __str__(self) -> str:  # KeyError would add quotes around the message
        return str(self.args[0]) if self.args else "not found"


class DemoLimit(Exception):
    """A request the public demonstration server declines; a local installation accepts it."""
