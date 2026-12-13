from enum import Enum, auto


class BattleResult(Enum):
    ONGOING = auto()
    PLAYER_1_WIN = auto()
    PLAYER_2_WIN = auto()
    DOUBLE_KO = auto()
