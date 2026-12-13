import json
import os

from enum import Enum
from constants import const
from constants.player import Player
from data.types.position import Position


class Stage:
    """
    ステージ情報を管理するクラス

    Args:
        stage (str): ステージ名

    """

    def __init__(self, stage_name: str):
        with open(os.path.join(const.ASSETS_DIR, const.STAGES_DIR, stage_name, 'config.json')) as f:
            config = json.load(f)

        self.__stage_name:   str = stage_name
        self.__stage_size:   tuple[int, int] = config["stage_size"]
        self.__floor_height: int = config["floor_height"]
        self.__max_character_distance: float = config["max_character_distance"]
        if self.__max_character_distance <= 0:
            raise ValueError("max_character_distance must be greater than zero")
        initial_positions = config["initial_positions"]
        if len(initial_positions) != len(Player):
            raise ValueError(
                f"Stage {stage_name} requires {len(Player)} initial positions"
            )
        self.__initial_positions = tuple(
            Position(position[0], position[1])
            for position in initial_positions
        )
        initial_distance = abs(
            self.__initial_positions[Player.PLAYER_1].x
            - self.__initial_positions[Player.PLAYER_2].x
        )
        if initial_distance > self.__max_character_distance:
            raise ValueError(
                f"Stage {stage_name} initial distance exceeds max_character_distance"
            )
        self.__image_file_name_list: list[str] = config["image_file_name_list"]

    def get_stage_name(self):
        """
        ステージ名を取得
        Returns:
            str: ステージ名
        """
        return self.__stage_name

    def get_image_file_name_list(self) -> list[str]:
        """
        ステージのレイヤーファイル名を取得
        Returns:
            list[str]: ステージのレイヤーファイル名のリスト
        """
        return self.__image_file_name_list

    def get_stage_size(self):
        """
        ステージのサイズを取得
        Returns:
            tuple[int, int]: ステージのサイズ (幅, 高さ)
        """
        return self.__stage_size

    def get_width(self):
        """
        ステージの幅を取得
        Returns:
            int: ステージの幅
        """
        return self.__stage_size[0]

    def get_height(self):
        """
        ステージの高さを取得
        Returns:
            int: ステージの高さ
        """
        return self.__stage_size[1]

    def get_floor_height(self):
        """
        ステージの床の高さを取得
        Returns:
            int: 床の高さ
        """
        return self.__floor_height

    def get_initial_position(self, player: Player) -> Position:
        """指定プレイヤーの対戦開始位置を取得する。"""
        return self.__initial_positions[player]

    def get_max_character_distance(self) -> float:
        """両キャラクター間に許容する最大水平距離を取得する。"""
        return self.__max_character_distance
