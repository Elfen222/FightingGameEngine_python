from constants.motion_kind import MotionKind
import json
from pathlib import Path
from defs.motion_timeline import MotionTimeline, TimelineBehavior
import importlib


class Motion:
    def __init__(self, character_name: str, motion_kind: MotionKind, frame_length: int):
        # フレーム数
        self.__frame_length: int = frame_length

        # モーションごとの動き指示ファイルを読み込む
        module = importlib.import_module(f"assets.characters.{character_name}.motions.{motion_kind}.behavior")
        self.behavior = module.create_behavior()
        timeline_path = Path(module.__file__).with_name("timeline.json")
        if timeline_path.is_file():
            with timeline_path.open(encoding="utf-8") as source:
                timeline = MotionTimeline(json.load(source), frame_length)
            self.behavior = TimelineBehavior(self.behavior, timeline)

    def get_frame_length(self) -> int:
        """
        フレーム数を取得
        Returns:
            int: フレーム数
        """
        return self.__frame_length

    def get_now_layer_index(self, index: int) -> int:
        """
        指定されたインデックスの現在のレイヤーインデックスを取得
        Args:
            index (int): フレームインデックス
        Returns:
            int: レイヤーインデックス
        """
        return self.__trigger_controller.get_layer_index(index)

    def get_behavior(self):
        """
        モーションの動き指示を取得
        Returns:
            module: モーションの動き指示モジュール
        """
        return self.behavior
