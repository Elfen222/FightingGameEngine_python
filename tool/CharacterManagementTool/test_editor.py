"""Run: venv/bin/python -m unittest discover -s tool/CharacterManagementTool -p test_editor.py"""
import copy
import importlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from editor_model import CharacterDocument
from constants.attack_height import AttackHeight
from constants.player import Player
from data.types.position import Position
from data.types.velocity import Velocity
from defs.attack import AttackDefinition, AttackBoxRequest
from data.types.box import AttackBox, CollisionBox
from defs.motion import Motion
from defs.motion_command import ChangeBoxList, ChangeLayerIdx, ChangeMotion, SetVelocity
from defs.motion_timeline import MotionTimeline, TimelineBehavior, box_from_data, box_to_data

BODY = {"kind": "collision", "start": [-10, -10], "end": [10, 10]}


class TimelineTests(unittest.TestCase):
    def test_all_attack_fields_round_trip(self):
        box = AttackBoxRequest(Position(-2, -80), Position(30, -20),
                               AttackDefinition(AttackHeight.LOW, 40, 12, 8, 4, .7, 90, 15))
        self.assertEqual(box_from_data(box_to_data(box)), box)

    def test_invalid_data_rejected(self):
        for event in ({"frame": -1}, {"frame": 4}, {"frame": 0, "boxes": []},
                      {"frame": 0, "boxes": [{**BODY, "end": [-10, 0]}]},
                      {"frame": 0, "boxes": [{**BODY, "start": [float('nan'), 0]}]}):
            with self.subTest(event=event), self.assertRaises(ValueError):
                MotionTimeline({"version": 1, "keyframes": [event]}, 4)
        with self.assertRaises(ValueError):
            MotionTimeline({"version": 1, "keyframes": [{"frame": 0}, {"frame": 0}]}, 4)

    def test_only_authored_frame_is_overridden_and_gameplay_is_preserved(self):
        original_box = CollisionBox(Position(-1, -1), Position(1, 1))
        velocity = SetVelocity(Velocity(3, 0))
        transition = ChangeMotion("stand")
        base = (ChangeBoxList((original_box,)), velocity, transition)
        timeline = MotionTimeline({"version": 1, "keyframes": [{"frame": 2, "boxes": [BODY]}]}, 8)
        self.assertEqual(timeline.merge(1, base), base)
        merged = timeline.merge(2, base)
        self.assertEqual(merged[0].box_list, (box_from_data(BODY),))
        self.assertEqual(merged[1:], (velocity, transition))
        self.assertEqual(timeline.merge(3, base), base)

    def test_hooks_delegate_and_are_player_independent(self):
        from unittest.mock import Mock
        behavior = Mock()
        behavior.on_enter.return_value = (SetVelocity(Velocity(2, 0)),)
        behavior.on_frame_update.return_value = (ChangeLayerIdx(3),)
        behavior.on_transition.return_value = (ChangeMotion("walk"),)
        behavior.on_exit.return_value = ()
        timeline = MotionTimeline({"version": 1, "keyframes": [{"frame": 0, "layer": 1}, {"frame": 2, "layer": 2}]}, 5)
        wrapped = TimelineBehavior(behavior, timeline)
        context = SimpleNamespace(entity_snapshots=(SimpleNamespace(state_frame_idx=2), SimpleNamespace(state_frame_idx=3)))
        self.assertEqual(wrapped.on_enter(Player.PLAYER_1, context)[0], ChangeLayerIdx(1))
        self.assertEqual(wrapped.on_frame_update(Player.PLAYER_1, context), (ChangeLayerIdx(2),))
        self.assertEqual(wrapped.on_frame_update(Player.PLAYER_2, context), (ChangeLayerIdx(3),))
        self.assertEqual(wrapped.on_transition(Player.PLAYER_1, context), (ChangeMotion("walk"),))
        self.assertEqual(wrapped.on_exit(Player.PLAYER_1, context), ())


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name) / "character"
        shutil.copytree(ROOT / "src/assets/characters/testCharacter", self.directory)
        self.path = self.directory / "config.json"
        self.doc = CharacterDocument(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_existing_behavior_and_gif_preview(self):
        self.assertFalse(self.doc.warnings)
        self.assertEqual(len(self.doc.visible("stand_low_punch", 0)[0]), 2)
        self.assertEqual(len(self.doc.visible("stand_low_punch", 4)[0]), 3)
        self.assertEqual(self.doc.visible("stand", 11)[1], 1)
        self.assertTrue(self.doc.images["stand"])
        self.assertEqual(self.doc.save(), 0)

    def test_save_reload_matches_runtime_and_does_not_rewrite_behavior(self):
        behavior_path = self.directory / "motions/stand/behavior.py"
        original = behavior_path.read_bytes()
        config_original = self.path.read_bytes()
        changed = {**BODY, "start": [-25, -30]}
        self.doc.event("stand", 2)["boxes"] = [changed]
        self.doc.save()
        reloaded = CharacterDocument(self.path)
        self.assertEqual(reloaded.visible("stand", 2)[0], [changed])
        self.assertEqual(behavior_path.read_bytes(), original)
        self.assertEqual(self.path.read_bytes(), config_original)
        # Exercise the real Motion loader against the actual saved sibling timeline.
        module = importlib.import_module("assets.characters.testCharacter.motions.stand.behavior")
        with patch.object(module, "__file__", str(behavior_path)):
            motion = Motion("testCharacter", "stand", 48)
        self.assertIsInstance(motion.get_behavior(), TimelineBehavior)
        context = SimpleNamespace(entity_snapshots=(SimpleNamespace(state_frame_idx=2),)*2,
                                  succeed_motion_kind=((), ()))
        commands = motion.get_behavior().on_frame_update(Player.PLAYER_1, context)
        self.assertEqual([box_to_data(b) for b in commands[0].box_list], reloaded.visible("stand", 2)[0])

    def test_original_later_event_still_takes_effect(self):
        changed = {**BODY, "start": [-25, -30]}
        self.doc.event("stand_low_punch", 2)["boxes"] = [changed]
        self.assertEqual(self.doc.visible("stand_low_punch", 3)[0], [changed])
        self.assertEqual(len(self.doc.visible("stand_low_punch", 4)[0]), 3)
        self.doc.event("stand_low_punch", 4)["boxes"] = [changed]
        self.assertEqual(self.doc.visible("stand_low_punch", 5)[0], [changed])

    def test_metadata_preserves_unknown_fields_and_priority_order(self):
        self.doc.config["future"] = {"keep": True}
        names = list(self.doc.config["motion"])
        self.doc.config["motion"] = {name: self.doc.config["motion"][name] for name in reversed(names)}
        self.doc.save()
        self.assertEqual(json.loads(self.path.read_text())["future"], {"keep": True})
        # Reorder alone must also mark the document dirty and save it.
        self.doc.config["motion"] = {name: self.doc.config["motion"][name] for name in names}
        self.assertTrue(self.doc.dirty)
        self.doc.save()
        self.assertEqual(list(json.loads(self.path.read_text())["motion"]), names)

    def test_undo_redo_and_reject_external_overwrite(self):
        self.doc.checkpoint()
        self.doc.event("stand", 2)["boxes"] = [BODY]
        self.doc.undo()
        self.assertFalse(self.doc.dirty)
        self.doc.undo(True)
        self.assertTrue(self.doc.dirty)
        self.doc.config["max_hp"] += 1
        self.path.write_text('{}')
        with self.assertRaisesRegex(ValueError, "別の操作"):
            self.doc.save()
        self.assertEqual(self.path.read_text(), '{}')
        self.assertFalse((self.directory / "motions/stand/timeline.json").exists())

    def test_failed_multifile_write_rolls_back(self):
        original = self.path.read_bytes()
        self.doc.config["max_hp"] += 1
        self.doc.event("stand", 2)["boxes"] = [BODY]
        write = self.doc.atomic_write
        def fail_timeline(path, data):
            if path.name == "timeline.json":
                raise OSError("simulated disk error")
            write(path, data)
        with patch.object(self.doc, "atomic_write", side_effect=fail_timeline):
            with self.assertRaises(OSError):
                self.doc.save()
        self.assertEqual(self.path.read_bytes(), original)
        self.assertTrue(self.doc.dirty)

    def test_motion_clone_saved_with_behavior_images_and_timeline(self):
        self.doc.clone_motion("stand_low_punch", "custom_punch")
        self.assertTrue(self.doc.dirty)
        self.assertFalse((self.directory / "motions/custom_punch").exists())
        self.doc.event("custom_punch", 8)["boxes"] = [BODY]
        self.doc.save()
        clone = self.directory / "motions/custom_punch"
        self.assertTrue((clone / "behavior.py").exists())
        self.assertTrue((clone / "animation.gif").exists())
        reloaded = CharacterDocument(self.path)
        self.assertEqual(reloaded.visible("custom_punch", 8)[0], [BODY])
        self.assertEqual(reloaded.config["motion"]["custom_punch"]["command"], [])
        self.assertEqual(self.doc.save(), 0)

    def test_saved_clone_can_be_undone_saved_and_redone(self):
        self.doc.clone_motion("stand", "new_stand")
        self.doc.save()
        self.doc.undo()
        self.doc.save()
        self.assertNotIn("new_stand", json.loads(self.path.read_text())["motion"])
        self.doc.undo(True)
        self.doc.save()
        self.assertIn("new_stand", json.loads(self.path.read_text())["motion"])

    def test_failed_clone_save_can_be_retried(self):
        self.doc.clone_motion("stand", "new_stand")
        original = self.path.read_bytes()
        write = self.doc.atomic_write
        def fail_animation(path, data):
            if path.name == "animation.gif":
                raise OSError("simulated disk error")
            write(path, data)
        with patch.object(self.doc, "atomic_write", side_effect=fail_animation):
            with self.assertRaises(OSError):
                self.doc.save()
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse((self.directory / "motions/new_stand").exists())
        self.doc.save()
        self.assertTrue((self.directory / "motions/new_stand/animation.gif").exists())

    def test_gif_replacement_saved_and_external_changes_rejected(self):
        source = self.directory / "motions/stand_low_punch/animation.gif"
        self.doc.imported_images["stand"] = str(source)
        self.doc.load_images("stand", source)
        self.doc.save()
        self.assertEqual((self.directory / "motions/stand/animation.gif").read_bytes(), source.read_bytes())
        self.assertEqual(self.doc.save(), 0)
        self.doc.imported_images["stand"] = str(self.directory / "motions/walk/animation.gif")
        (self.directory / "motions/stand/animation.gif").write_bytes(b"external")
        with self.assertRaisesRegex(ValueError, "別の操作"):
            self.doc.save()

    def test_sound_events_save_without_affecting_boxes_or_later_frames(self):
        boxes = self.doc.visible("stand", 3)[0]
        self.doc.checkpoint()
        self.doc.event("stand", 3)["sounds"] = ["common:hit.wav", "motion:voice.wav"]
        self.assertEqual(self.doc.visible("stand", 3)[0], boxes)
        self.assertEqual(self.doc.frame_sounds("stand", 4), [])
        self.doc.save()
        loaded = CharacterDocument(self.path)
        self.assertEqual(loaded.frame_sounds("stand", 3), ["common:hit.wav", "motion:voice.wav"])
        self.doc.undo()
        self.assertEqual(self.doc.frame_sounds("stand", 3), [])
        self.doc.undo(True)
        self.assertEqual(self.doc.frame_sounds("stand", 3), ["common:hit.wav", "motion:voice.wav"])

    def test_motion_clone_copies_sound_files(self):
        directory = self.directory / "motions/stand/sounds"
        directory.mkdir(exist_ok=True)
        (directory / "voice.wav").write_bytes(b"sound fixture")
        self.doc.event("stand", 3)["sounds"] = ["motion:voice.wav"]
        self.doc.clone_motion("stand", "new_stand")
        self.doc.save()
        self.assertEqual((self.directory / "motions/new_stand/sounds/voice.wav").read_bytes(), b"sound fixture")
        self.assertEqual(CharacterDocument(self.path).frame_sounds("new_stand", 3), ["motion:voice.wav"])

    def test_movement_keyframes_integrate_and_return_to_origin(self):
        """速度変更、加速度積算、フレーム巻き戻しの位置を確認する。"""
        self.doc.event("stand", 0).update(velocity=[1, 0], acceleration=[0.5, 0], falling=True)
        self.assertEqual(self.doc.movement_at("stand", 0)[0], Position(0, 0))
        self.assertEqual(self.doc.movement_at("stand", 2)[0], Position(3, 0))
        self.doc.event("stand", 2).update(velocity=[0, 0], acceleration=[0, 0])
        self.assertEqual(self.doc.movement_at("stand", 6)[0], Position(3, 0))
        self.assertEqual(self.doc.movement_at("stand", 0)[0], Position(0, 0))

    def test_movement_roundtrip_runtime_and_undo(self):
        """保存した移動設定がゲームの命令へ変換され、Undoでも戻せる。"""
        from defs.motion_command import SetAcceleration, SetFalling
        from data.types.acceleration import Acceleration
        self.doc.checkpoint()
        self.doc.event("stand", 2).update(velocity=[2, -3], acceleration=[0, 0.5], falling=True)
        self.doc.save()
        #: 保存したモーションを読み直した文書。
        loaded = CharacterDocument(self.path)
        #: ゲーム側と同じ変換器で得た命令列。
        commands = MotionTimeline(loaded.timelines["stand"], 48).merge(2, ())
        self.assertIn(SetVelocity(Velocity(2, -3)), commands)
        self.assertIn(SetAcceleration(Acceleration(0, 0.5)), commands)
        self.assertIn(SetFalling(True), commands)
        self.assertEqual(loaded.movement_at("stand", 3)[0], Position(2, -3))
        self.doc.undo()
        self.assertEqual(self.doc.movement_at("stand", 3)[0], Position(0, 0))

    def test_grounded_acceleration_and_invalid_vectors(self):
        """地上での加速度無効と、非有限値を保存しないことを確認する。"""
        self.doc.event("stand", 0).update(velocity=[2, 0], acceleration=[3, 0], falling=False)
        self.assertEqual(self.doc.movement_at("stand", 3)[0], Position(6, 0))
        #: 不正な成分や次元の例。
        for invalid in ([float("nan"), 0], [float("inf"), 0], [True, 0], [1], "1,2"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                MotionTimeline({"version": 1, "keyframes": [{"frame": 0, "velocity": invalid}]}, 48)

    def test_invalid_timeline_does_not_modify_disk(self):
        original = self.path.read_bytes()
        self.doc.config["max_hp"] += 1
        self.doc.event("stand", 2)["boxes"] = []
        with self.assertRaises(ValueError):
            self.doc.save()
        self.assertEqual(self.path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
