"""攻撃領域から参照される、ガード属性と攻撃性能の仕様を定義する。"""

from dataclasses import dataclass

from constants.attack_height import AttackHeight
from constants.box_kind import BoxKind
from data.types.box import AbstractBox


@dataclass(frozen=True, slots=True)
class AttackDefinition:
    """Behaviorが保持する不変の攻撃仕様。状態の更新処理は持たない。

    Attributes:
        attack_height: 立ち・しゃがみガードとの相性を決める攻撃属性。
        damage: 互換用のダメージ値。旧データの往復保存用。攻撃威力にはbase_powerを使う。
        hit_stun: 命中時の硬直フレーム数。現在の戦闘処理への適用は未実装。
        guard_stun: ガード時の硬直フレーム数。現在の適用は未実装。
        hit_stop: 命中時の停止フレーム数。現在の適用は未実装。
        combo_scaling: 技固有のコンボ補正率。1.0を補正なしとする想定値で、
            現在のダメージ計算への適用は未実装。
    """

    attack_height: AttackHeight
    damage: int = 0  # 互換性のため保持。攻撃威力はbase_powerを使う。
    hit_stun: int = 0
    guard_stun: int = 0
    hit_stop: int = 0
    combo_scaling: float = 1.0
    #: 攻撃側補正を行う前の基本威力。
    base_power: int = 0
    #: 攻撃に伴うゲージ量（状態への反映は未実装）。
    engagement_super_meter: int = 0

    def can_be_guarded(self, crouching: bool) -> bool:
        """攻撃属性に対して、指定された姿勢でガードできるか返す。

        Args:
            crouching: 防御側がしゃがんでいる場合はTrue。

        Returns:
            姿勢が攻撃属性に対応する場合はTrue。ガード入力の有無や
            現在の硬直は判定せず、AttackHeightの姿勢判定に委譲する。
        """
        return self.attack_height.can_be_guarded(crouching)


@dataclass(frozen=True, slots=True)
class AttackBoxRequest(AbstractBox):
    """Behaviorから渡す攻撃領域の生成要求。実行時Boxとは分離する。

    Attributes:
        attack: Behaviorが選んだ不変の攻撃仕様。
    """

    attack: AttackDefinition

    def get_kind(self) -> BoxKind:
        """編集・保存時にも攻撃領域として扱う。"""
        return BoxKind.ATTACK
