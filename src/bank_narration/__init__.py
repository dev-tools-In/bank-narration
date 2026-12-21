"""Turn Indian bank statement narrations into structured fields."""

from ._parse import Channel, Direction, Narration, parse

__all__ = ["Channel", "Direction", "Narration", "parse"]
__version__ = "0.1.0"
