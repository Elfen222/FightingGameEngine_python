"""Character documents, preview sampling and lossless file persistence."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from dataclasses import replace

from PIL import Image, ImageSequence
from collaborator.battle_collaborator import BattleCollaborator
from constants.player import Player
from constants.side import Side
from constants.key import INPUT_MAP
from data.runtime.entity_snapshot import EntitySnapshot
from data.types.position import Position
from data.types.velocity import Velocity
from data.types.acceleration import Acceleration
from defs.motion_command import PlaySound, ChangeBoxList, ChangeLayerIdx, SetFalling, SetVelocity, SetAcceleration, SetControlable
from defs.motion_timeline import MotionTimeline, box_to_data, box_from_data, integer


class CharacterDocument:
    def __init__(self, config_path):
        self.path = Path(config_path).resolve()
        self.config = json.loads(self.path.read_text(encoding="utf-8"))
        self.timelines = {}
        self.original_files = {self.path: self.path.read_bytes()}
        self.images = {}
        self.base = {}
        self.warnings = {}
        self.undo_stack = []
        self.redo_stack = []
        self.imported_images = {}
        self.new_motions = {}
        self.validate_config()
        for name, motion in self.config["motion"].items():
            directory = self.path.parent / "motions" / name
            timeline_path = directory / "timeline.json"
            raw = timeline_path.read_bytes() if timeline_path.exists() else None
            self.original_files[timeline_path] = raw
            self.timelines[name] = json.loads(raw) if raw else {"version": 1, "keyframes": []}
            MotionTimeline(self.timelines[name], motion["frame_length"])
            self.original_files[directory / "animation.gif"] = (directory / "animation.gif").read_bytes() if (directory / "animation.gif").exists() else None
            self.load_images(name, directory / "animation.gif")
            self.sample(name)
        self.saved_state = self.state()

    def validate_config(self):
        integer(self.config["max_hp"], "最大HP", 1)
        if not isinstance(self.config.get("motion"), dict) or not self.config["motion"]:
            raise ValueError("motionには1つ以上のモーションが必要です")
        for name, motion in self.config["motion"].items():
            if not name.isidentifier():
                raise ValueError(f"モーション名が不正です: {name}")
            integer(motion["frame_length"], "フレーム数", 1)
            if not isinstance(motion.get("command", []), list) or any(
                key not in INPUT_MAP for key in motion.get("command", [])
            ):
                raise ValueError(f"{name}: commandに不明な入力があります")

    def load_images(self, name, path):
        self.images[name] = []
        if Path(path).exists():
            with Image.open(path) as source:
                self.images[name] = [frame.convert("RGBA").copy() for frame in ImageSequence.Iterator(source)]

    def sample(self, name):
        """No-input, fixed-position preview. Do not execute transitions or simulate a match."""
        length = self.config["motion"][name]["frame_length"]
        states = []
        path = self.motion_directory(name) / "behavior.py"
        try:
            spec = importlib.util.spec_from_file_location(f"_character_editor_{name}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            behavior = module.create_behavior()
            snapshot = EntitySnapshot(
                self.path.parent.name, self.config["max_hp"], self.config["max_hp"],
                Position(0, 0), Velocity(0, 0), name, 0, 0, Acceleration(0, 0),
                False, 0, (), True, Player.PLAYER_1, Side.RIGHT, True)
            boxes, layer = [], 0
            for frame in range(length):
                snapshot = replace(snapshot, state_frame_idx=frame)
                collaborator = BattleCollaborator((snapshot, replace(snapshot, player=Player.PLAYER_2)),
                                                  ((), ()), ((), ()), ((), ()))
                event = {}
                for hook in ((behavior.on_enter, behavior.on_frame_update) if frame == 0 else (behavior.on_frame_update,)):
                    for command in hook(Player.PLAYER_1, collaborator):
                        if isinstance(command, PlaySound):
                            event.setdefault("sounds", []).append(command.sound_name)
                        elif isinstance(command, ChangeBoxList):
                            boxes = [box_to_data(box) for box in command.box_list]
                            event["boxes"] = copy.deepcopy(boxes)
                            snapshot = replace(snapshot, now_box_list=command.box_list)
                        elif isinstance(command, ChangeLayerIdx):
                            layer = command.idx
                            event["layer"] = layer
                            snapshot = replace(snapshot, layer_idx=layer)
                        elif isinstance(command, SetFalling):
                            event["falling"] = command.falling
                            snapshot = replace(snapshot, is_falling=command.falling)
                        elif isinstance(command, SetVelocity):
                            event["velocity"] = [command.velocity.x, command.velocity.y]
                            snapshot = replace(snapshot, velocity=command.velocity)
                        elif isinstance(command, SetAcceleration):
                            event["acceleration"] = [command.acceleration.x, command.acceleration.y]
                            snapshot = replace(snapshot, acceleration=command.acceleration)
                        elif isinstance(command, SetControlable):
                            snapshot = replace(snapshot, is_controllable=command.controllable)
                    collaborator = replace(collaborator, entity_snapshots=(snapshot, collaborator.entity_snapshots[1]))
                states.append(event)
            self.warnings.pop(name, None)
        except Exception as error:
            self.warnings[name] = f"元の動作をプレビューできません: {type(error).__name__}: {error}"
        self.base[name] = states

    def state(self):
        return copy.deepcopy((self.config, self.timelines, self.imported_images, self.new_motions))

    @property
    def dirty(self):
        return json.dumps(self.state()) != json.dumps(self.saved_state)

    def checkpoint(self):
        self.undo_stack.append(self.state())
        self.undo_stack = self.undo_stack[-100:]
        self.redo_stack.clear()

    def restore(self, state):
        self.config, self.timelines, self.imported_images, self.new_motions = copy.deepcopy(state)
        for name in self.config["motion"]:
            self.load_images(name, self.imported_images.get(name, self.motion_directory(name) / "animation.gif"))
            self.sample(name)

    def undo(self, redo=False):
        source, target = (self.redo_stack, self.undo_stack) if redo else (self.undo_stack, self.redo_stack)
        if source:
            target.append(self.state())
            self.restore(source.pop())

    def visible(self, name, frame):
        boxes, layer = [], 0
        authored = {event["frame"]: event for event in self.timelines[name]["keyframes"]}
        for index in range(frame + 1):
            base = self.base[name][index] if index < len(self.base[name]) else {}
            event = {**base, **authored.get(index, {})}
            boxes = event.get("boxes", boxes)
            layer = event.get("layer", layer)
        return copy.deepcopy(boxes), layer

    def movement_at(self, name, frame):
        """初期位置から指定フレームの開始位置と移動設定を再計算する。

        入力なしで採取したBehaviorの要求と編集イベントを合成する。
        壁・床・相手は扱わず、加速度の適用条件と座標の丸めをゲームに合わせる。
        0Fは原点で、そのフレームの移動は次のフレームの開始位置へ反映する。
        """
        #: モーション開始時の原点・速度・加速度・空中状態。
        position, velocity, acceleration, falling = Position(0, 0), Velocity(0, 0), Acceleration(0, 0), False
        #: 編集されたフレームの明示的な要求。
        authored = {event["frame"]: event for event in self.timelines[name]["keyframes"]}
        #: 先頭から現在フレームまでを順番に評価するインデックス。
        for index in range(frame + 1):
            #: 入力なしのBehaviorから採取した当該フレームの要求。
            base = self.base[name][index] if index < len(self.base[name]) else {}
            #: 同じ種類の要求は、編集したフレームだけ編集値を優先する。
            event = {**base, **authored.get(index, {})}
            if "velocity" in event:
                velocity = Velocity(*event["velocity"])
            if "acceleration" in event:
                acceleration = Acceleration(*event["acceleration"])
            falling = event.get("falling", falling)
            if index < frame:
                if falling:
                    velocity = velocity + acceleration
                position = position + velocity
        return position, velocity, acceleration, falling

    def frame_sounds(self, name, frame):
        for event in self.timelines[name]["keyframes"]:
            if event["frame"] == frame and "sounds" in event:
                return list(event["sounds"])
        base = self.base[name]
        return list(dict.fromkeys(base[frame].get("sounds", []))) if frame < len(base) else []

    def event(self, name, frame):
        events = self.timelines[name]["keyframes"]
        for event in events:
            if event["frame"] == frame:
                return event
        event = {"frame": frame}
        events.append(event)
        events.sort(key=lambda item: item["frame"])
        return event

    def motion_directory(self, name):
        directory = self.path.parent / "motions" / name
        if name in self.new_motions and directory / "behavior.py" not in self.original_files:
            directory = self.path.parent / "motions" / self.new_motions[name]
        return directory

    def clone_motion(self, source, name):
        if not name.isascii() or not name.isidentifier():
            raise ValueError("英字またはアンダースコアで始まる名前にしてください")
        if name in self.config["motion"] or (self.path.parent / "motions" / name).exists():
            raise ValueError("同名のモーションが既にあります")
        self.checkpoint()
        self.config["motion"][name] = copy.deepcopy(self.config["motion"][source])
        self.config["motion"][name]["command"] = []
        self.timelines[name] = copy.deepcopy(self.timelines[source])
        self.new_motions[name] = self.new_motions.get(source, source)
        if source in self.imported_images:
            self.imported_images[name] = self.imported_images[source]
        self.images[name] = self.images[source][:]
        self.sample(name)

    def validate(self):
        self.validate_config()
        for name, data in self.timelines.items():
            MotionTimeline(data, self.config["motion"][name]["frame_length"])
            count = len(self.images[name])
            for event in data["keyframes"]:
                if "layer" in event and not 0 <= event["layer"] < count:
                    raise ValueError(f"{name}: 表示画像番号がGIFの範囲外です")

    def save(self):
        self.validate()
        changes = {}
        encode = lambda data: (json.dumps(data, ensure_ascii=False, indent=4) + "\n").encode("utf-8")
        if json.dumps(self.config) != json.dumps(self.saved_state[0]):
            changes[self.path] = encode(self.config)
        for name, source in self.new_motions.items():
            if name in self.saved_state[3]:
                continue
            directory = self.path.parent / "motions" / name
            if directory.exists():
                if directory / "behavior.py" in self.original_files:
                    continue
                raise ValueError(f"モーションの保存先が既に存在します: {name}")
            source_directory = self.path.parent / "motions" / source
            for path in source_directory.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts and not path.name.endswith(".bak"):
                    changes[directory / path.relative_to(source_directory)] = path.read_bytes()
        for name, data in self.timelines.items():
            if data != self.saved_state[1].get(name):
                changes[self.path.parent / "motions" / name / "timeline.json"] = encode(data)
        for name, source in self.imported_images.items():
            if source != self.saved_state[2].get(name):
                changes[self.path.parent / "motions" / name / "animation.gif"] = Path(source).read_bytes()
        # Detect external changes before any write. Keep exact originals for rollback.
        originals = {}
        for path in changes:
            originals[path] = path.read_bytes() if path.exists() else None
            if path in self.original_files and originals[path] != self.original_files[path]:
                raise ValueError(f"別の操作で変更されています。開き直してください: {path}")
        written = []
        created_directories = set()
        try:
            for path, raw in changes.items():
                parent = path.parent
                while not parent.exists():
                    created_directories.add(parent)
                    parent = parent.parent
                path.parent.mkdir(parents=True, exist_ok=True)
                if originals[path] is not None:
                    self.atomic_write(path.with_name(path.name + ".bak"), originals[path])
                self.atomic_write(path, raw)
                written.append(path)
        except OSError:
            for path in reversed(written):
                if originals[path] is None:
                    path.unlink()
                else:
                    self.atomic_write(path, originals[path])
            for directory in sorted(created_directories, key=lambda p: len(p.parts), reverse=True):
                try:
                    directory.rmdir()
                except OSError:
                    pass
            raise
        self.original_files.update(changes)
        self.saved_state = self.state()
        return len(changes)

    @staticmethod
    def atomic_write(path, raw):
        name = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
                name = stream.name
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            if name and os.path.exists(name):
                os.unlink(name)
