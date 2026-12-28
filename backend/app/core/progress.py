"""Telling how far a long piece of work has come."""

from collections.abc import Callable

# What is being done now, and which step of how many it is
type Tell = Callable[[str, int, int], None]


def tell_no_one(step: str, number: int, of: int) -> None:
    """For work no one is waiting to see."""
