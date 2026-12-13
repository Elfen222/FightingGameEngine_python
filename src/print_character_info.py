#!/usr/bin/env python3

from defs.character import Character
from icecream import ic
import sys

# キャラクター名を取得
character_name = sys.argv[1] if len(sys.argv) > 1 else 'testCharacter'

character = Character(character_name)
