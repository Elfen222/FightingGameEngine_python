"""Optional, frame-indexed visual and sound commands authored by CharacterManagementTool."""
import math
from dataclasses import asdict

from constants.attack_height import AttackHeight
from data.types.position import Position
from data.types.velocity import Velocity
from data.types.acceleration import Acceleration
from defs.attack import AttackDefinition, AttackBoxRequest
from data.types.box import AttackBox, CollisionBox, HurtBox
from defs.motion_behavior import MotionBehavior
from defs.motion_command import ChangeBoxList, ChangeLayerIdx, PlaySound, SetVelocity, SetAcceleration, SetFalling


def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label}: {minimum}以上の整数が必要です")
    return value


def movement_vector(value, label):
    """速度・加速度のXY成分が有限の数値であることを確認する。"""
    if not isinstance(value, list) or len(value) != 2 or any(
        type(component) not in (int, float) or not math.isfinite(component)
        for component in value  # 各軸の成分を個別に検証する。
    ):
        raise ValueError(f"{label}: 有限の数値をX・Yの2つ指定してください")
    return value


def box_from_data(data):
    kinds = {"collision": CollisionBox, "hurt": HurtBox, "attack": AttackBox}
    if data.get("kind") not in kinds:
        raise ValueError("不明な判定の種類です")
    points = []
    for key in ("start", "end"):
        point = data.get(key)
        if not isinstance(point, list) or len(point) != 2 or any(
            type(v) not in (int, float) or not math.isfinite(v) for v in point
        ):
            raise ValueError(f"{key}: 有限の座標を2つ指定してください")
        points.append(Position(*point))
    start, end = points
    if start.x >= end.x or start.y >= end.y:
        raise ValueError("判定の幅と高さは0より大きくしてください")
    if data["kind"] != "attack":
        return kinds[data["kind"]](start, end)
    attack = dict(data.get("attack", {}))
    try:
        attack["attack_height"] = AttackHeight[attack["attack_height"]]
    except (KeyError, TypeError):
        raise ValueError("攻撃属性はHIGH / MIDDLE / LOWです") from None
    for key in ("damage", "hit_stun", "guard_stun", "hit_stop"):
        integer(attack.get(key, 0), key)
    scaling = attack.get("combo_scaling", 1.0)
    if type(scaling) not in (int, float) or not math.isfinite(scaling) or not 0 <= scaling <= 1:
        raise ValueError("combo_scalingは0〜1です")
    # 既存JSONのpowerを基本威力として読み、実行時の計算はLogicに委ねる。
    attack["base_power"] = integer(data.get("power", 0), "power")
    attack["engagement_super_meter"] = integer(data.get("engagement_super_meter", 0), "engagement_super_meter")
    return AttackBoxRequest(start, end, AttackDefinition(**attack))


def box_to_data(box):
    data = {"kind": "collision" if isinstance(box, CollisionBox) else
            "attack" if isinstance(box, (AttackBox, AttackBoxRequest)) else "hurt",
            "start": [box.startPosition.x, box.startPosition.y],
            "end": [box.endPosition.x, box.endPosition.y]}
    if isinstance(box, AttackBoxRequest):
        # 保存形式を維持し、基本威力は従来のpower欄へ戻す。
        attack_data = asdict(box.attack)
        data.update(power=attack_data.pop("base_power"),
                    engagement_super_meter=attack_data.pop("engagement_super_meter"),
                    attack=attack_data)
        data["attack"]["attack_height"] = box.attack.attack_height.name
    return data


class MotionTimeline:
    def __init__(self, data, frame_length):
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("未対応のtimeline形式です（version: 1が必要です）")
        self.events = {}
        self.sound_frames = set()
        for event in data.get("keyframes", []):
            frame = integer(event["frame"], "frame")
            if frame >= frame_length or frame in self.events:
                raise ValueError(f"フレーム{frame}: 範囲外または重複しています")
            commands = []
            if "boxes" in event:
                boxes = tuple(box_from_data(box) for box in event["boxes"])
                if not any(isinstance(box, CollisionBox) for box in boxes):
                    raise ValueError(f"フレーム{frame}: 押し合い判定を1つ以上残してください")
                commands.append(ChangeBoxList(boxes))
            if "layer" in event:
                commands.append(ChangeLayerIdx(integer(event["layer"], "layer")))
            if "velocity" in event:
                commands.append(SetVelocity(Velocity(*movement_vector(event["velocity"], "速度"))))
            if "acceleration" in event:
                commands.append(SetAcceleration(Acceleration(*movement_vector(event["acceleration"], "加速度"))))
            if "falling" in event:
                if type(event["falling"]) is not bool:
                    raise ValueError("空中状態はtrueまたはfalseで指定してください")
                commands.append(SetFalling(event["falling"]))
            if "sounds" in event:
                sounds = event["sounds"]
                if not isinstance(sounds, list) or any(not isinstance(name, str) or not name.strip() for name in sounds):
                    raise ValueError("soundsには音声プリセット名の配列を指定してください")
                self.sound_frames.add(frame)
                commands.extend(PlaySound(name) for name in dict.fromkeys(sounds))
            self.events[frame] = tuple(commands)

    def merge(self, frame, commands):
        overrides = self.events.get(frame, ())
        replaced = tuple(type(command) for command in overrides)
        if frame in self.sound_frames:
            replaced += (PlaySound,)
        # Apply before ChangeMotion/RestartMotion so the next motion's on_enter wins.
        return overrides + tuple(c for c in commands if not isinstance(c, replaced))


class TimelineBehavior(MotionBehavior):
    """Keep gameplay hooks intact; override only explicitly authored frame events."""
    def __init__(self, behavior, timeline):
        self.behavior = behavior
        self.timeline = timeline

    @property
    def attack_definition(self) -> AttackDefinition | None:
        """元のBehaviorが持つ不変の既定攻撃仕様を返す。"""
        return self.behavior.attack_definition

    def on_enter(self, player, collaborator):
        return self.timeline.merge(0, self.behavior.on_enter(player, collaborator))

    def on_frame_update(self, player, collaborator):
        frame = collaborator.entity_snapshots[player].state_frame_idx
        return self.timeline.merge(frame, self.behavior.on_frame_update(player, collaborator))

    def on_transition(self, player, collaborator):
        return self.behavior.on_transition(player, collaborator)

    def on_exit(self, player, collaborator):
        return self.behavior.on_exit(player, collaborator)
