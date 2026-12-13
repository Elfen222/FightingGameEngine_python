"""判定生成時に確定した攻撃側の性能を格納する。"""
from dataclasses import dataclass
from constants.attack_height import AttackHeight


@dataclass(frozen=True, slots=True)
class CalculatedAttack:
    """攻撃側の補正済み性能。防御・ガードによるHP減少量は命中時に決める。

    Attributes:
        power: 攻撃側の補正済み威力。
        attack_height: ガード姿勢との相性を決める属性。
        engagement_super_meter: ゲージ量。現在は状態への反映が未実装。
        hit_stun: 命中硬直。現在は状態への反映が未実装。
        guard_stun: ガード硬直。現在は状態への反映が未実装。
        hit_stop: 停止時間。現在は状態への反映が未実装。
        combo_scaling: コンボ補正率。現在はダメージへの反映が未実装。
    """

    power: int
    attack_height: AttackHeight
    engagement_super_meter: int = 0
    hit_stun: int = 0
    guard_stun: int = 0
    hit_stop: int = 0
    combo_scaling: float = 1.0

    def can_be_guarded(self, crouching: bool) -> bool:
        """指定された防御姿勢でガードできる属性か返す。"""
        return self.attack_height.can_be_guarded(crouching)
