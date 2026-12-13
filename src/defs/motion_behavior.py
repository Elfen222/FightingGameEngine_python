"""モーション開始・フレーム更新・遷移判断・終了の要求窓口を定義する。"""

import abc
from defs.attack import AttackDefinition
from defs.motion_command import MotionCommand
from constants.player import Player
from collaborator.battle_collaborator import BattleCollaborator

class MotionBehavior(abc.ABC):
    """モーション固有の判断を行い、状態変更要求を返す抽象基底クラス。

    各メソッドはBattleCollaboratorを読み取り専用として参照する。
    状態変更はMotionCommandのタプルとして返し、BattleLogicに委ねる。
    要求がない場合もNoneではなく空タプルを返す。
    """

    #: Behaviorが共有する不変の既定攻撃仕様。非攻撃モーションはNone。
    attack_definition: AttackDefinition | None = None

    @abc.abstractmethod
    def on_enter(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        """モーション開始時に適用する初期設定の要求を返す。

        Args:
            player: このモーションを実行するプレイヤー。
            collaborator: 戦闘状態と入力判定結果を参照する窓口。

        Returns:
            開始時に適用する命令のタプル。
        """
        return ()

    @abc.abstractmethod
    def on_frame_update(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        """現在のモーションフレームに対応する状態変更要求を返す。

        Args:
            player: このモーションを実行するプレイヤー。
            collaborator: 現在フレームや判定領域などを参照する窓口。

        Returns:
            画像・判定領域・速度などを変更する命令のタプル。
        """
        return ()

    @abc.abstractmethod
    def on_transition(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        """成立した入力や戦闘状態から、通常遷移・キャンセルを判断する。

        Args:
            player: このモーションを実行するプレイヤー。
            collaborator: 成立コマンドと戦闘状態を参照する窓口。

        Returns:
            モーション遷移などを要求する命令のタプル。
        """
        return ()

    @abc.abstractmethod
    def on_exit(self, player: Player, collaborator: BattleCollaborator) -> tuple[MotionCommand, ...]:
        """モーション終了時に必要な後始末の要求を返す。

        Args:
            player: このモーションを終了するプレイヤー。
            collaborator: 終了時の戦闘状態を参照する窓口。

        Returns:
            終了時に適用する命令のタプル。
        """
        return ()
