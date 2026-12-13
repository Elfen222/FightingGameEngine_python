from pygame.key import ScancodeWrapper
from constants import key
from config import config
from dataclasses import dataclass


INPUT_FIELDS: tuple[tuple[int, str, str], ...] = (
    (key.UP, "UP", "U"),
    (key.DOWN, "DOWN", "D"),
    (key.LEFT, "LEFT", "L"),
    (key.RIGHT, "RIGHT", "R"),
    (key.LOW_P, "LOW_P", "LP"),
    (key.MID_P, "MID_P", "MP"),
    (key.HIGH_P, "HIGH_P", "HP"),
    (key.LOW_K, "LOW_K", "LK"),
    (key.MID_K, "MID_K", "MK"),
    (key.HIGH_K, "HIGH_K", "HK"),
    (key.START, "START", "ST"),
)


@dataclass(frozen=True, slots=True)
class KeyInput:
    """
    """
    UP:     bool = False
    DOWN:   bool = False
    LEFT:   bool = False
    RIGHT:  bool = False
    LOW_P:  bool = False
    MID_P:  bool = False
    HIGH_P: bool = False
    LOW_K:  bool = False
    MID_K:  bool = False
    HIGH_K: bool = False
    START:  bool = False

    def is_pressed(self, required: "KeyInput") -> bool:
        """
        required に含まれる入力をすべて満たしているか判定する。

        Args:
            required: 

        Returns:
            
        """
        required_bits = required.to_bits()
        return self.to_bits() & required_bits == required_bits

    def to_bits(self) -> int:
        """
        従来のビットフラグ表現へ変換する。

        Returns:
            
        """
        return sum(
            input_kind
            for input_kind, field_name, _ in INPUT_FIELDS
            if getattr(self, field_name)
        )

    def to_str(self) -> str:
        """
        押されているキーをデバッグ表示用の文字列へ変換する。

        Returns:
            
        """
        return " ".join(
            label
            for _, field_name, label in INPUT_FIELDS
            if getattr(self, field_name)
        )

    def __str__(self) -> str:
        return self.to_str()

    def mirrored_horizontally(self) -> "KeyInput":
        """
        左右入力を交換したKeyInputを返す。

        Returns:
            左右交換後のKeyInput
        """
        return KeyInput(
            UP=self.UP,
            DOWN=self.DOWN,
            LEFT=self.RIGHT,
            RIGHT=self.LEFT,
            LOW_P=self.LOW_P,
            MID_P=self.MID_P,
            HIGH_P=self.HIGH_P,
            LOW_K=self.LOW_K,
            MID_K=self.MID_K,
            HIGH_K=self.HIGH_K,
            START=self.START,
        )

    def to_int(self) -> int:
        """
        KeyInput を整数に変換する。

        Returns:
            
        """
        return sum(
            (1 << idx) if getattr(self, field_name) else 0
            for idx, field_name in enumerate(self.__dataclass_fields__)
        )

    def to_bitset(self, KeyInput) -> set[int]:
        return {idx for idx, field_name in enumerate(KeyInput.__dataclass_fields__) if getattr(KeyInput, field_name)}

def make_command_input(input_kind: int) -> KeyInput:
    """
    config.json のコマンド要素を比較用の KeyInput に変換する。

    Args:
        input_kind: 

    Returns:
        
    """
    return KeyInput(
        key.UP     == input_kind & key.UP,
        key.DOWN   == input_kind & key.DOWN,
        key.LEFT   == input_kind & key.LEFT,
        key.RIGHT  == input_kind & key.RIGHT,
        key.LOW_P  == input_kind & key.LOW_P,
        key.MID_P  == input_kind & key.MID_P,
        key.HIGH_P == input_kind & key.HIGH_P,
        key.LOW_K  == input_kind & key.LOW_K,
        key.MID_K  == input_kind & key.MID_K,
        key.HIGH_K == input_kind & key.HIGH_K,
        key.START  == input_kind & key.START
    )

def make_key_input(
    input_key: ScancodeWrapper,
    key_config: dict[int, int] = config.key_config,
) -> KeyInput:
    """
    キー入力の作成

    Args:
        input_key: 入力したキー
        key_config: キー設定

    Returns:
        入力後のKeyInput
    """
    up: bool     = input_key[key_config[key.UP]]
    down: bool   = input_key[key_config[key.DOWN]]
    left: bool   = input_key[key_config[key.LEFT]]
    right: bool  = input_key[key_config[key.RIGHT]]
    low_p: bool  = input_key[key_config[key.LOW_P]]
    mid_p: bool  = input_key[key_config[key.MID_P]]
    high_p: bool = input_key[key_config[key.HIGH_P]]
    low_k: bool  = input_key[key_config[key.LOW_K]]
    mid_k: bool  = input_key[key_config[key.MID_K]]
    high_k: bool = input_key[key_config[key.HIGH_K]]
    start: bool  = input_key[key_config[key.START]]

    # 上下左右同時押し無効化
    if up and down:
        up = False
        down = False

    if left and right:
        left = False
        right = False

    return KeyInput(
        up, down, left, right,
        low_p, mid_p, high_p,
        low_k, mid_k, high_k,
        start
    )
