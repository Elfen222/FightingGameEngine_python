from assets.characters.testCharacter.motions.jump.behavior import Behavior as JumpBehavior
from collaborator.battle_collaborator import BattleCollaborator
from constants.player import Player
from defs.motion_behavior import MotionBehavior
from defs.motion_command import MotionCommand, SetVelocity
from data.types.velocity import Velocity


class Behavior(JumpBehavior):
    def on_enter(
        self,
        player: Player,
        collaborator: BattleCollaborator,
    ) -> tuple[MotionCommand, ...]:
        return tuple(
            SetVelocity(Velocity(-3, command.velocity.y))
            if isinstance(command, SetVelocity)
            else command
            for command in super().on_enter(player, collaborator)
        )


def create_behavior() -> MotionBehavior:
    return Behavior()
