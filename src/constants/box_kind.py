"""判定領域の用途を、保存データでも使える整数の列挙値として定義する。"""

from enum import IntEnum

class BoxKind(IntEnum):
    """
    ボックスの種類を定義する列挙型
    """
    #: エンティティ同士の押し合いに使う判定領域。
    COLLISION = 0
    #: 攻撃を受ける側の判定領域。
    HURT = 1
    #: 攻撃を与える側の判定領域。
    ATTACK = 2
