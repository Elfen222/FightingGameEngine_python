from pathlib import Path

from constants import const
from defs.character import Character

#: 同梱のテストキャラクターと、手元に素材があるキャラクターの一覧。
CHARACTER_LIST: dict[str, Character] = {
    'TestCharacter': Character('testCharacter')
}

# 個別に用意した素材がある場合だけ、従来の対戦キャラクターを登録する。
if Path(const.ASSETS_DIR, const.CHARACTERS_DIR, 'rosalinivie', 'config.json').is_file():
    CHARACTER_LIST['Rosalinivie'] = Character('rosalinivie')

#: 対戦開始時のキャラクター。追加素材がない環境でも同梱のキャラクターで遊べる。
DEFAULT_CHARACTER: str = 'Rosalinivie' if 'Rosalinivie' in CHARACTER_LIST else 'TestCharacter'
