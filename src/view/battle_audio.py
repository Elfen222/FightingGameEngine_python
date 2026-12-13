"""Effect playback for the battle presentation, independent of game calculation."""
import logging
from pathlib import Path

import pygame
from defs.sound_event import SoundEvent
from assets.sound_presets import resolve_sound

logger = logging.getLogger(__name__)


class BattleAudio:
    def __init__(self, characters_dir: Path | None = None, common_sounds_dir: Path | None = None):
        self.characters_dir = characters_dir or Path(__file__).resolve().parents[1] / "assets/characters"
        self.common_sounds_dir = common_sounds_dir or self.characters_dir.parent / "common/sounds"
        self.__sounds: dict[Path, pygame.mixer.Sound] = {}
        self.__failed: set[tuple[str, str, str]] = set()
        self.__available = True
        if pygame.mixer.get_init() is None:
            try:
                pygame.mixer.init()
            except pygame.error as error:
                logger.warning("効果音を初期化できません: %s", error)
                self.__available = False

    def play(self, events: tuple[SoundEvent, ...]) -> None:
        if not self.__available:
            return
        for event in events:
            key = (event.character_name, event.motion_kind, event.sound_name)
            if key in self.__failed:
                continue
            try:
                path = resolve_sound(event.sound_name, self.characters_dir, self.common_sounds_dir,
                                     event.character_name, event.motion_kind)
                if path not in self.__sounds:
                    self.__sounds[path] = pygame.mixer.Sound(str(path))
                self.__sounds[path].play()
            except (OSError, ValueError, pygame.error) as error:
                self.__failed.add(key)
                logger.warning("効果音を再生できません (%s / %s / %s): %s", *key, error)

    def stop(self) -> None:
        if pygame.mixer.get_init() is not None:
            for sound in self.__sounds.values():
                sound.stop()
