from dataclasses import dataclass
from constants.player import Player


@dataclass(frozen=True, slots=True)
class SoundEvent:
    player: Player
    character_name: str
    sound_name: str
    motion_kind: str = ""
