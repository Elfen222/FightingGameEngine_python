from collaborator.battle_collaborator import BattleCollaborator
from constants.player import Player
from constants.motion_kind import MotionKind


def get_enemy_player(player: Player) -> Player:
    """指定プレイヤーの対戦相手を取得する。"""
    if player == Player.PLAYER_1:
        return Player.PLAYER_2
    elif player == Player.PLAYER_2:
        return Player.PLAYER_1
    else:
        raise ValueError(f"Invalid player: {player}")

def get_character_motion_kind(player: Player, collaborator: BattleCollaborator) -> MotionKind:
    return collaborator.entity_snapshots[player].motion_kind

def get_traggered_motion_kind(player: Player, collaborator: BattleCollaborator) -> tuple[MotionKind, ...]:
    return collaborator.triggered_motion_kind[player]

DIRECTION_MOTION_KINDS: tuple[MotionKind, ...] = (
    "crouch",
    "jump", "jump_forward", "jump_backward",
    "left", "right", "stand"
)
