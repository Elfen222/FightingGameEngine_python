from enum import Enum, auto


class AttackHeight(Enum):
    """ガード姿勢との相性を表す攻撃属性。"""

    HIGH = auto()
    MIDDLE = auto()
    LOW = auto()

    def can_be_guarded(self, crouching: bool) -> bool:
        if self is AttackHeight.MIDDLE:
            return not crouching
        if self is AttackHeight.LOW:
            return crouching
        return True
