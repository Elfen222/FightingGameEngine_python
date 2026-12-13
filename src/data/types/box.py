"""押し合い・被攻撃・攻撃に使用する、エンティティ相対の判定領域を格納する値型を提供する。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from constants.box_kind import BoxKind
from constants.side import Side
from data.types.position import Position
from data.types.calculated_attack import CalculatedAttack


@dataclass(frozen=True, slots=True)
class AbstractBox(ABC):
    """判定の用途に依存しない矩形情報を保持する抽象基底クラス。

    座標はエンティティの位置を原点とする相対値で保持する。
    ワールド座標への変換と左右反転は、描画・衝突判定側で行う。
    キャラクターに固定された定義ではなく、その時点の矩形情報の入れ物として使う。
    スナップショットでも共有するため、値を変更するときは新しいBoxに置き換える。
    Boxと座標のPositionはいずれも不変の値として保持する。

    Attributes:
        startPosition: 矩形の開始座標。通常は左上に相当する。
        endPosition: 矩形の終了座標。通常は右下に相当する。
    """

    startPosition: Position
    endPosition: Position

    def get_start_position(self) -> Position:
        """保持している開始座標を返す。返されたPositionは変更しないこと。"""
        return self.startPosition

    def get_end_position(self) -> Position:
        """保持している終了座標を返す。返されたPositionは変更しないこと。"""
        return self.endPosition

    def get_flont_x(self, side: Side) -> int:
        """向きに応じて矩形の前方端を選び、相対X座標を整数で返す。

        Args:
            side: エンティティの向き。RIGHTでは終了座標を選ぶ。

        Returns:
            前方端のX座標。左右反転やワールド座標への変換は行わない。

        Note:
            メソッド名のflontは既存の呼び出しとの互換性のため維持する。
        """
        if side == Side.RIGHT:
            return int(self.endPosition.x)
        return int(self.startPosition.x)

    def get_back_x(self, side: Side) -> int:
        """向きに応じて矩形の後方端を選び、相対X座標を整数で返す。

        Args:
            side: エンティティの向き。RIGHTでは開始座標を選ぶ。

        Returns:
            後方端のX座標。左右反転やワールド座標への変換は行わない。
        """
        if side == Side.RIGHT:
            return int(self.startPosition.x)
        return int(self.endPosition.x)

    def get_width(self) -> int:
        """終了X座標と開始X座標の差を整数化して返す。絶対値化はしない。"""
        return int(self.endPosition.x - self.startPosition.x)

    def get_height(self) -> int:
        """終了Y座標と開始Y座標の差を整数化して返す。絶対値化はしない。"""
        return int(self.endPosition.y - self.startPosition.y)

    @abstractmethod
    def get_kind(self) -> BoxKind:
        """派生クラスが担当する判定用途をBoxKindとして返す。"""
        raise NotImplementedError


@dataclass(frozen=True, slots=True)
class CollisionBox(AbstractBox):
    """エンティティ同士の押し合いに使用する判定領域。"""

    def get_kind(self) -> BoxKind:
        """押し合い判定を表すBoxKind.COLLISIONを返す。"""
        return BoxKind.COLLISION


@dataclass(frozen=True, slots=True)
class HurtBox(AbstractBox):
    """攻撃を受ける判定領域。"""

    def get_kind(self) -> BoxKind:
        """被攻撃判定を表すBoxKind.HURTを返す。"""
        return BoxKind.HURT


@dataclass(frozen=True, slots=True)
class AttackBox(AbstractBox):
    """矩形と計算済み攻撃性能を保持する。命中結果の適用はBattleLogicが行う。

    Attributes:
        attack: 攻撃側の補正を済ませた性能。固定の攻撃定義は参照しない。
    """

    attack: CalculatedAttack

    def get_kind(self) -> BoxKind:
        """攻撃判定を表すBoxKind.ATTACKを返す。"""
        return BoxKind.ATTACK


#: 既存の型参照向けの互換名。生成時には用途別の具象クラスを使う。
Box = AbstractBox
#: 複数の判定領域を格納するリスト型の互換名。
BoxList = list[AbstractBox]
