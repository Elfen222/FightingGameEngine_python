from defs.attack import AttackDefinition
from defs.motion_behavior import MotionBehavior
from assets.characters.test_boxes import (
    make_attack_boxes,
    make_body_boxes,
    make_test_enemy_reaction,
)
from constants.attack_height import AttackHeight
from defs.motion_command import (
    ChangeBoxList, ChangeLayerIdx, ChangeMotion, MotionCommand,
    SetControlable, SetVelocity,
)
from data.types.velocity import Velocity
from constants.player import Player
from collaborator.battle_collaborator import BattleCollaborator



class Behavior(MotionBehavior):
    #: このモーションの固定攻撃仕様。計算結果は共有しない。
    attack_definition = AttackDefinition(AttackHeight.HIGH, base_power=100, engagement_super_meter=100)

    def on_enter(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return (
            ChangeLayerIdx(0),
            SetControlable(False),
            SetVelocity(Velocity(0, 0)),
            ChangeBoxList(make_body_boxes()),
        )

    def on_frame_update(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        frame = collaborator.entity_snapshots[player].state_frame_idx
        requests: list[MotionCommand] = []
        if frame == 4:
            requests.append(ChangeLayerIdx(1))
            requests.append(ChangeBoxList(make_attack_boxes(self.attack_definition)))
            requests.extend(make_test_enemy_reaction())
        if frame == 6:
            requests.append(SetVelocity(Velocity(-2, 0)))
        elif frame == 7:
            requests.append(SetVelocity(Velocity(0, 0)))
        if frame == 12:
            requests.append(ChangeMotion("stand"))
        return tuple(requests)

    def on_transition(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

    def on_exit(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

def create_behavior() -> MotionBehavior:
    return Behavior()
