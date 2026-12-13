from data.types.vec2 import Vec2
from data.types.velocity import Velocity
from typing import Self
from dataclasses import dataclass
from math import floor


@dataclass(frozen=True, slots=True)
class Position(Vec2):
    x: int
    y: int

    def __add__(self, other: Self | Velocity):
        return Position(self.x + floor(other.x), self.y + floor(other.y))

    def __sub__(self, other: Self | Velocity):
        return Position(self.x - floor(other.x), self.y - floor(other.y))

    def __mul__(self, scalar: float):
        return Position(floor(self.x * scalar), floor(self.y * scalar))

    def __truediv__(self, scalar: float):
        if not isinstance(scalar, (int, float)) or scalar == 0:
            return NotImplemented
        return Position(floor(self.x / scalar), floor(self.y / scalar))

    def __floordiv__(self, scalar: float):
        if not isinstance(scalar, (int, float)) or scalar == 0:
            return NotImplemented
        return Position(self.x // floor(scalar), self.y // floor(scalar))

    def to_tuple(self) -> tuple[int, int]:
        return (self.x, self.y)

