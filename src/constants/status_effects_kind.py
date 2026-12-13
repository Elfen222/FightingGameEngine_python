from enum import IntEnum

class StatusEffectsKind(IntEnum):
    POISON = 1     # 毒状態
    BURN = 2       # 火傷状態
    FREEZE = 3     # 凍結状態
    STUN = 4       # 気絶状態
    CONFUSION = 6  # 混乱状態
    PARALYSIS = 7  # 麻痺状態
    RAGE = 8       # 怒り状態
    SPOOK = 9      # 恐怖状態
    SHAME = 10     # 恥辱状態
    AWAKEN = 11    # 覚醒状態
    MEDITATE = 12  # 瞑想状態