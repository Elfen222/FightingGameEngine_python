from enum import Enum
from typing import Self
from dataclasses import dataclass
from data.types.motion_kind import MotionKind


class ConditionType(Enum):
    HP_RATIO    = 0,
    SUPER_METER = 1,
    POSITION_X  = 2,
    POSITION_Y  = 3,

class ConditionOperator(Enum):
    AT_LEAST  = 0,
    AT_MOST   = 1,
    EQUAL     = 2,
    NOT_EQUAL = 3

class AndOr(Enum):
    AND = 0,
    OR = 1

@dataclass(frozen=True)
class Condition:
    condition_type: ConditionType
    operator: ConditionOperator
    threshold: int | float | bool | MotionKind

    def __post_init__(self):
        if((self.operator == ConditionOperator.AT_LEAST or self.operator == ConditionOperator.AT_MOST)
            and (type(self.threshold) == bool) or type(self.threshold) == MotionKind):
            raise ValueError(f"Invalid threshold type for operator {self.operator}: {type(self.threshold)}")

@dataclass(frozen=True)
class ConditionList:
    and_or: AndOr
    conditions: tuple[Condition | Self, ...]
