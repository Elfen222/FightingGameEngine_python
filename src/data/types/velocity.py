from data.types.vec2 import Vec2
from data.types.acceleration import Acceleration
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True, slots=True)
class Velocity(Vec2):
    x: float
    y: float

    def __add__(self, other: Self):
        return Velocity(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Self):
        return Velocity(self.x - other.x, self.y - other.y)

    def __mul__(self, other: Self | Acceleration):
        return Velocity(int(self.x * other.x), int(self.y * other.y))

    def __truediv__(self, scalar: float):
        if not isinstance(scalar, (int, float)) or scalar == 0:
            return NotImplemented
        return Velocity(int(self.x / scalar), int(self.y / scalar))

    def __floordiv__(self, scalar: float):
        if not isinstance(scalar, (int, float)) or scalar == 0:
            return NotImplemented
        return Velocity(self.x // int(scalar), self.y // int(scalar))

    def to_tuple(self) -> tuple:
        return (self.x, self.y)

