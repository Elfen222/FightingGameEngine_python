from defs.motion_behavior import MotionBehavior
from assets.characters.test_boxes import make_body_boxes
from defs.motion_command import (
    ChangeBoxList, ChangeFrameIndex, ChangeLayerIdx, ChangeMotion, MotionCommand,
    SetControlable, SetVelocity,
)
from data.types.velocity import Velocity
from constants.player import Player
from collaborator.battle_collaborator import BattleCollaborator



class Behavior(MotionBehavior):

    def on_enter(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return (
            ChangeLayerIdx(0),
            SetControlable(True),
            SetVelocity(Velocity(6, 0)),
            ChangeBoxList(make_body_boxes()),
        )

    def on_frame_update(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        frame = collaborator.entity_snapshots[player].state_frame_idx
        requests: list[MotionCommand] = []
        if frame in (0, 5):
            requests.append(ChangeLayerIdx(0 if frame == 0 else 1))
        if frame == 9 and "walk" in collaborator.succeed_motion_kind[player]:
            requests.append(ChangeFrameIndex(0))
        return tuple(requests)

    def on_transition(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        succeeded = collaborator.succeed_motion_kind[player]
        triggered = collaborator.triggered_motion_kind[player]
        attack_motion = next(
            (motion for motion in ("hadouken", "stand_low_punch") if motion in triggered),
            None,
        )
        if attack_motion is not None:
            return (ChangeMotion(attack_motion),)
        jump_motion = next(
            (motion for motion in ("jump_forward", "jump_backward", "jump") if motion in succeeded),
            None,
        )
        if jump_motion is not None and jump_motion in triggered:
            return (ChangeMotion(jump_motion),)
        if "crouch" in succeeded:
            return (ChangeMotion("crouch"),)
        if "walk" in succeeded:
            return ()
        next_motion = next(
            (motion for motion in succeeded if motion in ("back", "stand")),
            None,
        )
        if next_motion is not None:
            return (ChangeMotion(next_motion),)
        return ()

    def on_exit(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

def create_behavior() -> MotionBehavior:
    return Behavior()
