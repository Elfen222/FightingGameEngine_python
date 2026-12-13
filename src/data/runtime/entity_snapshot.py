from dataclasses import dataclass

from data.types.box import AbstractBox
from constants.motion_kind import MotionKind
from data.types.position import Position
from data.types.acceleration import Acceleration
from data.types.velocity import Velocity
from constants.side import Side
from constants.player import Player
from constants.status_effects_kind import StatusEffectsKind

@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    character_name: str
    max_hp: int
    current_hp: int
    position: Position
    velocity: Velocity
    motion_kind: MotionKind
    state_frame_idx: int
    layer_idx: int
    acceleration: Acceleration
    is_falling: bool
    super_meter: int
    now_box_list: tuple[AbstractBox, ...]
    is_player: bool
    player: Player
    side: Side
    is_controllable: bool
    # 種類と残りフレームを保存し、Entity側の辞書を共有しない。
    status_effects: tuple[tuple[StatusEffectsKind, int], ...] = ()
