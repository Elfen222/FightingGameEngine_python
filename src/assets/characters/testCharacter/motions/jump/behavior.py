from defs.motion_behavior import MotionBehavior
from assets.characters.test_boxes import make_body_boxes
from defs.motion_command import (
    ChangeBoxList, ChangeLayerIdx, ChangeMotion, MotionCommand,
    RestartMotion, SetAcceleration, SetControlable, SetFalling, SetVelocity,
)
from data.types.acceleration import Acceleration
from data.types.velocity import Velocity
from constants.player import Player
from collaborator.battle_collaborator import BattleCollaborator



class Behavior(MotionBehavior):

    def on_enter(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return (
            ChangeLayerIdx(0),
            SetControlable(True),
            SetVelocity(Velocity(0, -3)),
            SetAcceleration(Acceleration(0, 0.25)),
            SetFalling(True),
            ChangeBoxList(make_body_boxes()),
        )

    def on_frame_update(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

    def on_transition(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        if not collaborator.entity_snapshots[player].is_falling:
            succeeded = collaborator.succeed_motion_kind[player]
            next_motion = next(
                (
                    motion
                    for motion in (
                        "jump_forward", "jump_backward", "jump",
                        "crouch", "walk", "back",
                    )
                    if motion in succeeded
                ),
                "stand",
            )
            if next_motion == collaborator.entity_snapshots[player].motion_kind:
                return (RestartMotion(),)
            return (ChangeMotion(next_motion),)
        return ()

    def on_exit(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

def create_behavior() -> MotionBehavior:
    return Behavior()
