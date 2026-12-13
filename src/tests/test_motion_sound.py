"""From src: ../venv/bin/python -m unittest discover -s tests -p test_motion_sound.py"""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave
import pygame
from constants.player import Player
from defs.stage import Stage
from defs.motion_command import PlaySound, RestartMotion, ChangeFrameIndex
from defs.sound_event import SoundEvent
from keyInput import KeyInput
from logic.battle_logic import BattleLogic
from view.battle_audio import BattleAudio
from assets.sound_presets import list_sound_presets, resolve_sound
from defs.motion_timeline import MotionTimeline, TimelineBehavior


class MotionSoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.logic = BattleLogic(["TestCharacter", "TestCharacter"], Stage("TrainingStage"))
        self.entity = self.logic._BattleLogic__fighter_entities[0]

    def calc(self):
        return self.logic.calc((KeyInput(), KeyInput()))

    def test_frame_request_is_once_per_player_and_consumed(self):
        behavior = self.entity.get_now_motion().get_behavior()
        def update(player, collaborator):
            return (PlaySound("swing.wav"),) if collaborator.entity_snapshots[player].state_frame_idx == 3 else ()
        with patch.object(behavior, "on_frame_update", side_effect=update):
            for _ in range(3):
                self.calc()
                self.assertEqual(self.logic.drain_sound_events(), ())
            self.calc()
            self.assertEqual(self.logic.drain_sound_events(), (
                SoundEvent(Player.PLAYER_1, "testCharacter", "swing.wav", "stand"),
                SoundEvent(Player.PLAYER_2, "testCharacter", "swing.wav", "stand")))
            self.assertEqual(self.logic.drain_sound_events(), ())

    def test_held_last_frame_does_not_repeat(self):
        self.entity.set_state_frame_index(self.entity.get_now_motion().get_frame_length() - 1)
        behavior = self.entity.get_now_motion().get_behavior()
        with patch.object(behavior, "on_frame_update", side_effect=lambda p, c: (PlaySound("end.wav"),) if p == 0 else ()):
            self.calc()
            self.assertEqual(len(self.logic.drain_sound_events()), 1)
            for _ in range(4):
                self.calc()
                self.assertEqual(self.logic.drain_sound_events(), ())

    def test_restart_and_rewind_allow_replay(self):
        collaborator = self.calc()
        apply = self.logic._BattleLogic__param_change_by_request
        for reset in (RestartMotion(), ChangeFrameIndex(0)):
            with self.subTest(reset=reset):
                apply(Player.PLAYER_1, (ChangeFrameIndex(0), PlaySound("a.wav")), collaborator)
                self.assertEqual(len(self.logic.drain_sound_events()), 1)
                apply(Player.PLAYER_1, (PlaySound("a.wav"),), collaborator)
                self.assertEqual(self.logic.drain_sound_events(), ())
                apply(Player.PLAYER_1, (reset, PlaySound("a.wav")), collaborator)
                self.assertEqual(len(self.logic.drain_sound_events()), 1)

    def test_initial_on_enter_request_is_preserved(self):
        behavior = self.entity.get_now_motion().get_behavior()
        original = behavior.on_enter
        with patch.object(behavior, "on_enter", side_effect=lambda p, c: original(p, c) + (PlaySound("start.wav"),)):
            logic = BattleLogic(["TestCharacter", "TestCharacter"], Stage("TrainingStage"))
        logic.calc((KeyInput(), KeyInput()))
        self.assertEqual(len(logic.drain_sound_events()), 2)

    def test_wav_playback_cache_stop_and_missing_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "testCharacter/sounds"
            directory.mkdir(parents=True)
            with wave.open(str(directory / "test.wav"), "wb") as stream:
                stream.setnchannels(1)
                stream.setsampwidth(2)
                stream.setframerate(22050)
                stream.writeframes(b'\0\0' * 2205)
            audio = BattleAudio(Path(temporary))
            with patch("view.battle_audio.pygame.mixer.Sound", wraps=pygame.mixer.Sound) as loader:
                event = SoundEvent(Player.PLAYER_1, "testCharacter", "test.wav")
                audio.play((event, event))
                self.assertEqual(loader.call_count, 1)
            audio.stop()
            self.assertFalse(pygame.mixer.get_busy())
            with self.assertLogs("view.battle_audio", level="WARNING") as logs:
                missing = SoundEvent(Player.PLAYER_1, "testCharacter", "missing.wav")
                audio.play((missing, missing))
            self.assertEqual(len(logs.output), 1)

    def test_common_motion_and_legacy_paths_do_not_collide(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            characters = root / "characters"
            common = root / "common/sounds"
            character = characters / "testCharacter"
            motion = character / "motions/stand"
            for directory in (common, motion / "sounds", character / "sounds"):
                directory.mkdir(parents=True, exist_ok=True)
                (directory / "same.wav").write_bytes(b"")
            presets = list_sound_presets(character, motion, common)
            self.assertEqual(set(presets.values()), {"common:same.wav", "motion:same.wav", "same.wav"})
            paths = {resolve_sound(name, characters, common, "testCharacter", "stand") for name in presets.values()}
            self.assertEqual(len(paths), 3)
            with self.assertRaises(ValueError):
                resolve_sound("motion:../../../outside.wav", characters, common, "testCharacter", "stand")

    def test_sound_timeline_override_mute_and_frame_only(self):
        timeline = MotionTimeline({"version": 1, "keyframes": [
            {"frame": 2, "sounds": ["common:hit.wav", "motion:voice.wav"]},
            {"frame": 4, "sounds": []}]}, 10)
        base = (PlaySound("legacy.wav"),)
        self.assertEqual(timeline.merge(2, base), (PlaySound("common:hit.wav"), PlaySound("motion:voice.wav")))
        self.assertEqual(timeline.merge(3, base), base)
        self.assertEqual(timeline.merge(4, base), ())
        with self.assertRaises(ValueError):
            MotionTimeline({"version": 1, "keyframes": [{"frame": 2, "sounds": "bad"}]}, 10)

    def test_timeline_sound_preserves_emitting_motion(self):
        behavior = self.entity.get_now_motion().get_behavior()
        timeline = MotionTimeline({"version": 1, "keyframes": [{"frame": 2, "sounds": ["motion:voice.wav"]}]}, 48)
        original = behavior.on_frame_update
        with patch.object(behavior, "on_frame_update", side_effect=lambda p, c: timeline.merge(
                c.entity_snapshots[p].state_frame_idx, original(p, c))):
            for _ in range(3):
                self.calc()
            events = self.logic.drain_sound_events()
        self.assertEqual(len(events), 2)
        self.assertTrue(all(e.motion_kind == "stand" and e.sound_name == "motion:voice.wav" for e in events))
