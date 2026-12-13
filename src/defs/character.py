import json
import os

from constants.motion_kind import MotionKind
from constants import const, key
from constants.status_effects_kind import StatusEffectsKind
from defs.motion import Motion

from icecream import ic
from keyInput import KeyInput, make_command_input

class Character:
    """
    キャラクター情報クラス

    Args:
        maxHp (int): 最大HP
        speed (list[int]): 各方向のの移動速度
        folder_name (str): キャラクターのフォルダ名
    """

    def __init__(self, character_name: str):
        """
        jsonファイルからキャラクターの情報を読み込む
        """
        with open(os.path.join(const.ASSETS_DIR, const.CHARACTERS_DIR, character_name, 'config.json')) as f:
            config = json.load(f)

        # キャラクターのフォルダー名
        self.__character_folder: str = character_name

        # キャラクターの最大HP
        self.__max_hp: int = config["max_hp"]

        # キャラクターのモーション情報
        self.__motion_dict: dict[MotionKind, Motion] = {}

        # キャラクターのコマンド情報
        self.__command_dict: dict[MotionKind, tuple[KeyInput, ...]] = {}

        # キャラクターのステータス効果発生率
        self.__status_effects_rate: dict[StatusEffectsKind, float] = {
            kind: 1.0 for kind in StatusEffectsKind
        }
        for name, rate in config.get("status_effects", {}).items():
            if name not in StatusEffectsKind.__members__:
                continue
            self.__status_effects_rate[StatusEffectsKind[name]] = rate

        for motion_kind in config["motion"]:
            motion = config["motion"][motion_kind]
            frame_length: int = motion["frame_length"]
            self.__motion_dict[motion_kind] = Motion(
                self.__character_folder,
                motion_kind,
                frame_length,
            )

            # コマンド情報の読み込み
            if "command" in config["motion"][motion_kind]:
                command = config["motion"][motion_kind]["command"]
                self.__command_dict[motion_kind] = tuple(
                    make_command_input(key.INPUT_MAP[input_name])
                    for input_name in command
                )

    def get_character_folder(self) -> str:
        """
        キャラクターのフォルダ名を取得
        Returns:
            str: キャラクターのフォルダ名
        """
        return self.__character_folder

    def get_max_hp(self) -> int:
        """
        キャラクターの最大HPを取得
        Returns:
            int: 最大HP
        """
        return self.__max_hp

    def get_command_dict(self) -> dict[MotionKind, tuple[KeyInput, ...]]:
        return self.__command_dict

    def get_motion_kind_list(self) -> list[MotionKind]:
        return list(self.__motion_dict.keys())

    def get_motion(self, motion_kind: str) -> Motion:
        """
        キャラクターのモーション情報を取得
        Args:
            motion (Motion): モーションの種類
        Returns:
            Motion: モーション情報
        """
        return self.__motion_dict[motion_kind]

    def has_motion(self, motion_kind: MotionKind) -> bool:
        """
        キャラクターが指定されたモーションを持っているかどうかを取得
        Args:
            motion_kind (MotionKind): モーションの種類
        Returns:
            bool: 指定されたモーションを持っているかどうか
        """
        return motion_kind in self.__motion_dict

    def get_status_effects_rate(self) -> dict[StatusEffectsKind, float]:
        return self.__status_effects_rate

    def get_status_effects_rate_for(self, status_effect_kind: StatusEffectsKind) -> float:
        return self.__status_effects_rate[status_effect_kind]
