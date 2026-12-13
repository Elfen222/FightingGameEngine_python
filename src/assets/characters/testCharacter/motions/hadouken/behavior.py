from defs.attack import AttackDefinition
from defs.motion_behavior import MotionBehavior
from assets.characters.test_boxes import (
    make_attack_boxes,
    make_body_boxes,
    make_test_enemy_reaction,
)
from constants.attack_height import AttackHeight
from defs.motion_command import ChangeBoxList, ChangeMotion, MotionCommand
from constants.player import Player
from collaborator.battle_collaborator import BattleCollaborator



class Behavior(MotionBehavior):
    #: このモーションの固定攻撃仕様。計算結果は共有しない。
    attack_definition = AttackDefinition(AttackHeight.HIGH, base_power=100, engagement_super_meter=100)

    def on_enter(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return (ChangeBoxList(make_body_boxes()),)

    def on_frame_update(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        frame = collaborator.entity_snapshots[player].state_frame_idx
        if frame == 29:
            return (ChangeMotion("stand"),)
        if frame == 4:
            return (
                ChangeBoxList(make_attack_boxes(self.attack_definition)),
                *make_test_enemy_reaction(),
            )
        return ()

    def on_transition(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

    def on_exit(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        return ()

def create_behavior() -> MotionBehavior:
    return Behavior()
