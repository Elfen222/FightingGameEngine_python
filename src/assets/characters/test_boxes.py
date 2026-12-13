from data.types.acceleration import Acceleration
from data.types.position import Position
from data.types.velocity import Velocity
from defs.attack import AttackDefinition, AttackBoxRequest
from data.types.box import AbstractBox, CollisionBox, HurtBox
from defs.motion_command import MotionCommand, SetEnemyAcceleration, SetEnemyVelocity


TEST_BOX_START = Position(-53, -106)
TEST_BOX_END = Position(53, 0)


def make_body_boxes() -> tuple[AbstractBox, ...]:
    return (
        CollisionBox(Position(-10, -10), Position(10, 10)),
        HurtBox(TEST_BOX_START, TEST_BOX_END),
    )


def make_attack_boxes(attack_definition: AttackDefinition) -> tuple[AbstractBox, ...]:
    """固定の攻撃仕様から、未計算の判定生成要求を組み立てる。"""
    return (
        *make_body_boxes(),
        AttackBoxRequest(
            TEST_BOX_START,
            TEST_BOX_END,
            attack_definition,
        ),
    )


def make_test_enemy_reaction() -> tuple[MotionCommand, ...]:
    """暫定のヒットバック／ガードバック要求を返す。"""
    return (
        SetEnemyVelocity(
            velocity_hit=Velocity(6, -3),
            velocity_guard=Velocity(3, 0),
            is_unconditional=True,
        ),
        SetEnemyAcceleration(
            acceleration_hit=Acceleration(0, 0.5),
            acceleration_guard=Acceleration(0, 0),
            is_unconditional=True,
        ),
    )
