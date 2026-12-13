class Motion:
    def __init__(self, motion_kind: str, frame_length: int, command, holdable, is_loop,
                 layer_frame_step_trigger, cancelerable_change_motion_trigger,
                 controllable_change_trigger, velocity_change_trigger, hitbox_change_trigger):
        self.name = motion_kind
        self.frame_length = frame_length
        self.command = command
        self.holdable = holdable
        self.is_loop = is_loop
        self.layer_frame_step_trigger = layer_frame_step_trigger
        self.cancelerable_change_motion_trigger = cancelerable_change_motion_trigger
        self.controllable_change_trigger = controllable_change_trigger
        self.velocity_change_trigger = velocity_change_trigger
        self.hitbox_change_trigger = hitbox_change_trigger

    def to_json(self) -> dict:
        return {
            "frame_length": self.frame_length,
            "command": self.command,
            "holdable": self.holdable,
            "is_loop": self.is_loop,
            "layer_frame_step_trigger": self.layer_frame_step_trigger,
            "cancelerable_change_motion_trigger": self.cancelerable_change_motion_trigger,
            "controllable_change_trigger": self.controllable_change_trigger,
            "velocity_change_trigger": self.velocity_change_trigger,
            "hitbox_change_trigger": self.hitbox_change_trigger
        }

    @classmethod
    def from_json(cls, name, data):
        return cls(
            motion_kind=name,
            frame_length=data.get("frame_length", 0),
            command=data.get("command", []),
            holdable=data.get("holdable", False),
            is_loop=data.get("is_loop", False),
            layer_frame_step_trigger=data.get("layer_frame_step_trigger", []),
            cancelerable_change_motion_trigger=data.get("cancelerable_change_motion_trigger", []),
            controllable_change_trigger=data.get("controllable_change_trigger", []),
            velocity_change_trigger=data.get("velocity_change_trigger", []),
            hitbox_change_trigger=data.get("hitbox_change_trigger", [])
        )

MotionKind = str
