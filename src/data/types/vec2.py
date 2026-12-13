from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar('T', int, float)

@dataclass(frozen=True, slots=True)
class Vec2(Generic[T]):
    x: T
    y: T

    def __add__(self, other):
        if not isinstance(other, Vec2):
            return NotImplemented
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        if not isinstance(other, Vec2):
            return NotImplemented
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float):
        return Vec2(int(self.x * scalar), int(self.y * scalar))

    def __truediv__(self, scalar: float):
        if not isinstance(scalar, (int, float)) or scalar == 0:
            return NotImplemented
        return Vec2(int(self.x / scalar), int(self.y / scalar))

    def __floordiv__(self, scalar: float):
        if not isinstance(scalar, (int, float)) or scalar == 0:
            return NotImplemented
        return Vec2(self.x // int(scalar), self.y // int(scalar))

    def to_tuple(self) -> tuple:
        return (self.x, self.y)

