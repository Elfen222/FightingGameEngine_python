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
    def __init__(self) -> None:
        self.motion_priority: tuple[str, ...] = (
            "hadouken",
            "stand_low_punch",
            "jump_forward",
            "walk",
            "jump_backward",
            "back",
            "jump",
            "crouch",
        )

    def on_enter(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return (
            ChangeLayerIdx(0),
            SetControlable(True),
            SetVelocity(Velocity(0, 0)),
            ChangeBoxList(make_body_boxes()),
        )

    def on_frame_update(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        frame = collaborator.entity_snapshots[player].state_frame_idx
        layer_by_frame = {0: 0, 11: 1, 23: 2, 35: 3, 47: 4}
        requests: list[MotionCommand] = []
        if frame in layer_by_frame:
            requests.append(ChangeLayerIdx(layer_by_frame[frame]))
        if frame == 47 and "stand" in collaborator.succeed_motion_kind[player]:
            requests.append(ChangeFrameIndex(0))
        return tuple(requests)

    def on_transition(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        succeeded = collaborator.succeed_motion_kind[player]
        triggered = collaborator.triggered_motion_kind[player]
        repeatable_motions = ("walk", "back", "crouch")
        for motion in self.motion_priority:
            if (motion in succeeded
                    and (motion in repeatable_motions or motion in triggered)):
                return (ChangeMotion(motion),)
        return ()

    def on_exit(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

def create_behavior() -> MotionBehavior:
    return Behavior()
