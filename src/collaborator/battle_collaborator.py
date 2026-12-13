from constants.player import Player
from constants.battle_result import BattleResult
from dataclasses import dataclass
from data.runtime.entity_snapshot import EntitySnapshot
from data.types.input_history import InputHistory
from constants.motion_kind import MotionKind

@dataclass(frozen=True)
class BattleCollaborator:
    """
    エンティティ情報や入力情報の橋渡しを行う。
    いかなる場合においても、この中の値を書き換えないこと！
    """
    # 固定二体のファイタースナップショット。
    # 既存Behavior/Viewとの互換性のためフィールド名は維持する。
    # 弾など別の寿命を持つものは、専用のスナップショット列として追加すること。
    entity_snapshots: tuple[EntitySnapshot, EntitySnapshot]
    # TODO:不要かも？検討を加速させる
    input_history: tuple[tuple[InputHistory, ...], tuple[InputHistory, ...]]
    # 成立したモーション一覧(1P、2P)
    # モーションはすでに優先度順に並べ替えられているものとする
    succeed_motion_kind: tuple[tuple[MotionKind, ...], tuple[MotionKind, ...]]
    # このフレームで新たに成立したモーション一覧
    triggered_motion_kind: tuple[tuple[MotionKind, ...], tuple[MotionKind, ...]]

    result: BattleResult = BattleResult.ONGOING
