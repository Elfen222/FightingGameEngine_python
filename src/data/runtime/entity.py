import re
from defs.character import Character
from constants.status_effects_kind import StatusEffectsKind
from defs.motion import Motion
from constants.motion_kind import MotionKind
from constants.character_list import CHARACTER_LIST
from data.types.position import Position
from data.types.acceleration import Acceleration
from data.types.velocity import Velocity
from data.types.box import AbstractBox, CollisionBox
from constants.side import Side
from constants.player import Player
from constants.const import Frame
from data.runtime.entity_snapshot import EntitySnapshot

from icecream import ic


class Entity:
    def __init__(self, character: str, player: Player, is_player: bool = False, side: Side = Side.LEFT):
        self.__position:  Position = Position(0, 0)
        self.__velocity:  Velocity = Velocity(0, 0)
        self.__character: Character = CHARACTER_LIST[character]
        self.__status_effects: list[Frame] = [0] * len(StatusEffectsKind)
        self.__motion_kind:     MotionKind = "stand"
        self.__box_list:        tuple[AbstractBox, ...] = ()
        self.__state_frame_idx: Frame = 0
        self.__layer_idx:       int = 0
        self.__acceleration:    Acceleration = Acceleration(0, 0)
        self.__is_falling:      bool = False
        self.__super_meter:     int = 0
        self.__is_player:       bool = is_player # ??? is_playableとかにしたほうがいいと思う
        self.__player:          Player = player
        self.__side:            Side = side
        self.__current_hp:      int = self.__character.get_max_hp()
        self.__is_controllable: bool = True

    def set_position(self, position: Position):
        self.__position = position

    def set_velocity(self, velocity: Velocity):
        self.__velocity = velocity

    def set_box_list(self, box_list: tuple[AbstractBox, ...]) -> None:
        self.__box_list = box_list

    def set_acceleration(self, acceleration: Acceleration) -> None:
        """
        キャラクターの加速度を設定
        Args:
            acceleration (Acceleration): 加速度
        """
        self.__acceleration = acceleration

    def set_falling(self, is_falling: bool) -> None:
        self.__is_falling = is_falling

    def set_side(self, side: Side):
        """
        キャラクターの向きを設定
        Args:
            side (Side): 向き
        """
        self.__side = side

    def set_state(self, motion_kind: MotionKind) -> None:
        """
        キャラクターの状態を設定
        Args:
            state (str): 状態
        """
        if self.__character.has_motion(motion_kind) is False:
            raise ValueError(f"Character don't has motion: {motion_kind}")

        self.__motion_kind = motion_kind
    
    def set_status_effects(self, status_effects_kind: StatusEffectsKind, frame: Frame) -> None:
        """
        キャラクターの指定されたステータス効果の残りフレーム数を設定
        Args:
            status_effects_kind (StatusEffectsKind): ステータス効果の種類
            frame (Frame): 残りフレーム数
        """
        self.__status_effects[status_effects_kind] = frame

    def decrease_hp(self, damage: int) -> None:
        """
        キャラクターの体力を減少させる
        Args:
            damage (int): 減少させる体力値
        """
        if type(damage) is not int or damage < 0:
            raise ValueError("damage must be a non-negative integer")
        self.__current_hp = max(0, self.__current_hp - damage)

    def get_current_hp(self) -> int:
        return self.__current_hp

    def increase_hp(self, heal: int) -> None:
        """
        キャラクターの体力を回復させる
        Args:
            heal (int): 回復させる体力値
        """
        self.__current_hp += heal
        max_hp = self.__character.get_max_hp()
        if self.__current_hp > max_hp:
            self.__current_hp = max_hp

    def decrease_super_meter(self, amount: int) -> None:
        """
        キャラクターのスーパーゲージを減少させる
        Args:
            amount (int): 減少させるスーパーゲージ値
        """
        self.__super_meter -= amount
        if self.__super_meter < 0:
            self.__super_meter = 0

    def reset_state_index(self) -> None:
        """
        キャラクターの状態フレームインデックスをリセット
        """
        self.__state_frame_idx = 0

    def increment_state_index(self) -> None:
        """
        キャラクターの状態フレームインデックスを終端まで進める。

        終端後の挙動はBehaviorがChangeFrameIndexまたはChangeMotionで決める。
        """
        last_frame = self.get_now_motion().get_frame_length() - 1
        self.__state_frame_idx = min(self.__state_frame_idx + 1, last_frame)

    def set_state_frame_index(self, frame_idx: int) -> None:
        frame_length = self.get_now_motion().get_frame_length()
        if not 0 <= frame_idx < frame_length:
            raise ValueError(
                f"frame index {frame_idx} is outside motion length {frame_length}"
            )
        self.__state_frame_idx = frame_idx

    def is_end_of_motion(self) -> bool:
        """モーションの最後のフレームに到達したかどうかを判定"""
        return self.__state_frame_idx == self.get_now_motion().get_frame_length() - 1

    def set_layer_index(self, layer_idx: int) -> None:
        """
        レイヤーのインデックスを設定する
        """
        self.__layer_idx = layer_idx

    def set_controllable(self, is_controllable: bool) -> None:
        """
        コントロール可能かどうかを設定
        """
        self.__is_controllable = is_controllable

    def get_position(self) -> Position:
        """
        キャラクターの位置を取得
        Returns:
            list[int, int]: 位置 (x, y)
        """
        return self.__position

    def get_velocity(self) -> Velocity:
        """
        キャラクターの速度を取得
        Returns:
            Velocity: 速度
        """
        return self.__velocity

    def get_box_list(self) -> tuple[AbstractBox, ...]:
        """
        キャラクターの当たり判定を取得
        Returns
            tuple[AbstractBox, ...]: 当たり判定情報リスト
        """
        return self.__box_list

    def get_acceleration(self) -> Acceleration:
        """
        キャラクターの加速度を取得
        Returns:
            Acceleration: 加速度
        """
        return self.__acceleration

    def is_falling(self) -> bool:
        return self.__is_falling

    def get_character(self) -> Character:
        """
        キャラクターの定義を取得
        Returns:
            Character: キャラクターの定義
        """
        return self.__character

    def get_motion(self, state: str) -> Motion:
        """
        キャラクターのモーションを取得
        """
        return self.__character.get_motion(state)

    def get_now_motion(self) -> Motion:
        """
        キャラクターの現在のモーションを取得
        Returns:
            Motion: 現在のモーション
        """
        return self.get_motion(self.__motion_kind)

    def get_motion_index(self) -> int:
        """
        キャラクターの現在の状態フレームインデックスを取得
        Returns:
            int: 状態フレームインデックス
        """
        return self.__state_frame_idx

    def get_layer_index(self) -> int:
        """
        レイヤーのインデックスを取得
        """
        return self.__layer_idx

    def is_controllable(self) -> bool:
        """
        キャラクターが操作可能かどうかを取得
        Returns:
            bool: 操作可能ならTrue、そうでなければFalse
        """
        return self.__is_controllable and self.__is_player

    def get_state_frame_idx(self) -> int:
        """
        キャラクターの現在の状態フレームインデックスを取得
        Returns:
            int: 状態フレームインデックス
        """
        return self.__state_frame_idx

    def get_motion_kind(self) -> MotionKind:
        """
        キャラクターの現在のモーション種類を取得
        Returns:
            MotionKind: 現在のモーション種類
        """
        return self.__motion_kind

    def get_player(self) -> Player:
        """
        キャラクターのプレイヤーサイドを取得
        Returns:
            Player: プレイヤーサイド
        """
        return self.__player

    def get_side(self) -> Side:
        """
        キャラクターの向きを取得
        Returns:
            Side: 向き
        """
        return self.__side

    def get_now_box_list(self):
        """
        キャラクターの現在の当たり判定情報を取得
        Returns:
            list[Box]: 当たり判定情報リスト
        """
        return self.__box_list

    def get_collision(self) -> CollisionBox:
        """
        キャラクターの現在の押し合い判定情報を取得
        Returns:
            CollisionBox: 押し合い判定情報
        """
        #ic(self.__box_list)
        collision = next(
            (box for box in self.__box_list if isinstance(box, CollisionBox)),
            None,
        )
        if collision is None:
            raise LookupError("Entity has no CollisionBox")
        return collision
    
    def get_status_effects(self) -> dict[StatusEffectsKind, Frame]:
        """
        キャラクターのステータス効果の残りフレーム数を取得
        Returns:
            dict[StatusEffectsKind, Frame]: ステータス効果の残りフレーム数
        """
        return self.__status_effects

    def get_status_effects_for(self, status_effect_kind: StatusEffectsKind) -> Frame:
        """
        キャラクターの指定されたステータス効果の残りフレーム数を取得
        Args:
            status_effect_kind (StatusEffectsKind): ステータス効果の種類
        Returns:
            Frame: ステータス効果の残りフレーム数
        """
        return self.__status_effects[status_effect_kind]

    def is_super_meter_at_least(self, threshold: int) -> bool:
        """
        キャラクターのスーパーゲージが閾値以上かどうかを取得
        Args:
            threshold (int): 閾値
        Returns:
            bool: 閾値以上であればTrue、そうでなければFalse
        """
        return self.__super_meter >= threshold

    def is_hp_ratio_at_most(self, threshold_ratio: float):
        """
        キャラクターの体力が閾値パーセント以下かどうかを取得
        Args:
            threshold_ratio (float): 閾値パーセント
        Returns:
            bool: 閾値パーセント以下であればTrue、そうでなければFalse
        """
        max_hp = self.__character.get_max_hp()
        hp_percent = (self.__current_hp / max_hp) * 100
        return hp_percent <= threshold_ratio

    def is_hp_ratio_at_least(self, threshold_ratio: float):
        """
        キャラクターの体力が閾値パーセント以上かどうかを取得
        Args:
            threshold_ratio (float): 閾値パーセント
        Returns:
            bool: 閾値パーセント以上であればTrue、そうでなければFalse
        """
        max_hp = self.__character.get_max_hp()
        hp_percent = (self.__current_hp / max_hp) * 100
        return hp_percent >= threshold_ratio

    def is_position_y_at_least(self, threshold_y: int):
        """
        キャラクターのy座標が閾値以上かどうかを取得
        Args:
            threshold_y (int): 閾値y座標
        Returns:
            bool: y座標が閾値以上であればTrue、そうでなければFalse
        """
        return self.__position.y >= threshold_y

    def is_position_y_at_most(self, threshold_y: int):
        """
        キャラクターのy座標が閾値以下かどうかを取得
        Args:
            threshold_y (int): 閾値y座標
        Returns:
            bool: y座標が閾値以下であればTrue、そうでなければFalse
        """
        return self.__position.y <= threshold_y

    def make_snapshot(self) -> EntitySnapshot:
        """
        エンティティのスナップショットを作成
        Returns:
            EntitySnapshot: エンティティのスナップショット
        """
        return EntitySnapshot(
            character_name=self.__character.get_character_folder(),
            status_effects=tuple(self.__status_effects[i] for i in range(len(StatusEffectsKind))),
            max_hp=self.__character.get_max_hp(),
            current_hp=self.__current_hp,
            position=self.__position,
            velocity=self.__velocity,
            motion_kind=self.__motion_kind,
            state_frame_idx=self.__state_frame_idx,
            layer_idx=self.__layer_idx,
            acceleration=self.__acceleration,
            is_falling=self.__is_falling,
            super_meter=self.__super_meter,
            now_box_list=self.__box_list,
            is_player=self.__is_player,
            player=self.__player,
            side=self.__side,
            is_controllable=self.is_controllable()
        )
