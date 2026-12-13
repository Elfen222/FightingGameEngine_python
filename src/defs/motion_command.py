"""MotionBehaviorが発行し、BattleLogicが解釈する状態変更要求を定義する。"""

from abc import ABC
from dataclasses import dataclass

from constants.motion_kind import MotionKind
from data.types.acceleration import Acceleration
from data.types.velocity import Velocity
from data.types.box import AbstractBox
from defs.attack import AttackBoxRequest


class MotionCommand(ABC):
    """モーションから発行できる要求の共通基底型。

    各命令はパラメータのみを保持し、自身ではEntityを変更しない。
    Behaviorは命令をタプルにまとめて返し、BattleLogicが適用する。
    抽象メソッドは持たないため、基底型の直接生成は禁止されていない。
    """
    pass


@dataclass(frozen=True, slots=True)
class AddVelocity(MotionCommand):
    """現在速度への加算を要求する。現在のBattleLogicでは未対応。

    Attributes:
        velocity: 現在速度に加えたい速度差分。
    """
    velocity: Velocity


@dataclass(frozen=True, slots=True)
class SetVelocity(MotionCommand):
    """実行主体の速度を指定値に置き換える要求。

    Attributes:
        velocity: 前方を正のXとした速度。BattleLogicは左向きの場合に
            Xの符号を反転して適用し、Yはそのまま使用する。
    """
    velocity: Velocity


@dataclass(frozen=True, slots=True)
class SetAcceleration(MotionCommand):
    """実行主体の加速度を指定値に置き換える要求。

    Attributes:
        acceleration: 設定する加速度。現在のBattleLogicは向きによる
            Xの反転を行わず、そのまま適用する。
    """
    acceleration: Acceleration


@dataclass(frozen=True, slots=True)
class SetEnemyVelocity(MotionCommand):
    """命中結果に応じて相手へ適用する速度を予約する要求。

    BattleLogicは要求を保存し、攻撃の命中・ガードが確定した後に使う。
    空振り時には適用せず、Xは攻撃側の向きに応じて反転する。

    Attributes:
        velocity_hit: ガードされなかった命中時の速度。
        velocity_guard: ガードされた命中時の速度。
        is_unconditional: Trueなら命中前の速度に関係なく置き換える。
            Falseなら、命中前の相手速度がゼロのときだけ置き換える。
    """
    velocity_hit: Velocity
    velocity_guard: Velocity
    is_unconditional: bool


@dataclass(frozen=True, slots=True)
class SetEnemyAcceleration(MotionCommand):
    """命中結果に応じて相手へ適用する加速度を予約する要求。

    空振り時には適用せず、Xは攻撃側の向きに応じて反転する。

    Attributes:
        acceleration_hit: ガードされなかった命中時の加速度。
        acceleration_guard: ガードされた命中時の加速度。
        is_unconditional: Trueなら命中前の加速度に関係なく置き換える。
            Falseなら、命中前の相手加速度がゼロのときだけ置き換える。
    """
    acceleration_hit: Acceleration
    acceleration_guard: Acceleration
    is_unconditional: bool


@dataclass(frozen=True, slots=True)
class SetFalling(MotionCommand):
    """実行主体の落下状態フラグを変更する要求。

    Attributes:
        falling: 落下状態として扱う場合はTrue。
    """
    falling: bool


@dataclass(frozen=True, slots=True)
class SetControlable(MotionCommand):
    """実行主体の操作可能フラグを変更する要求。

    Attributes:
        controllable: プレイヤーの操作を許可する場合はTrue。
    """
    controllable: bool


@dataclass(frozen=True, slots=True)
class ChangeMotion(MotionCommand):
    """実行主体のモーション遷移を要求する。

    BattleLogicは旧モーションの終了処理と新モーションの開始処理を
    呼び、フレーム番号をリセットする。同じモーションへの要求は無視する。

    Attributes:
        motion_kind: 遷移先のモーション識別子。
    """
    motion_kind: MotionKind


@dataclass(frozen=True, slots=True)
class RestartMotion(MotionCommand):
    """現在のモーションを終了・開始処理を含めて先頭から再開始する要求。"""
    pass


@dataclass(frozen=True, slots=True)
class ChangeLayerIdx(MotionCommand):
    """描画に使うアニメーション画像のインデックスを変更する要求。

    Attributes:
        idx: モーション内の画像インデックス。
    """
    idx: int


@dataclass(frozen=True, slots=True)
class ChangeFrameIndex(MotionCommand):
    """現在のモーションフレーム番号を指定値へ変更する要求。

    Attributes:
        idx: 変更先のフレーム番号。現在値以下へ戻る場合は、
            BattleLogicがモーション効果音の再生済み記録も消去する。
    """
    idx: int


@dataclass(frozen=True, slots=True)
class ChangeBoxList(MotionCommand):
    """実行主体で有効な判定領域の集合を丸ごと置き換える要求。

    Attributes:
        box_list: 押し合い・被攻撃・計算済み攻撃判定とAttackBoxRequestのタプル。
            生成要求はBattleLogicが計算済みAttackBoxへ変換して適用する。
            AttackBoxを含まない集合へ変更すると、BattleLogicは
            連続命中防止用の命中済み対象記録を消去する。
    """
    box_list: tuple[AbstractBox | AttackBoxRequest, ...]


@dataclass(frozen=True, slots=True)
class PlaySound(MotionCommand):
    """効果音プリセットの再生を要求する。

    BattleLogicは同一モーションフレーム・同一名の要求を重複排除し、
    描画側へ音イベントを渡す。音声のロードと再生はBattleAudioが担当する。

    Attributes:
        sound_name: 効果音のプリセット名。common: / motion: の接頭辞は
            共通またはモーション固有のsoundsを指定する。
    """

    sound_name: str
