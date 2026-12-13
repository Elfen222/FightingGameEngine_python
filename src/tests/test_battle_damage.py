"""Run from src: ../venv/bin/python -m unittest discover -s tests -p test_battle_damage.py"""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import unittest
from dataclasses import replace

import pygame
from constants.battle_result import BattleResult
from constants.character_list import DEFAULT_CHARACTER
from constants.attack_height import AttackHeight
from constants.player import Player
from constants import key
from defs.stage import Stage
from defs.attack import AttackDefinition, AttackBoxRequest
from data.types.calculated_attack import CalculatedAttack
from data.types.box import AttackBox
from defs.motion_command import ChangeBoxList, RestartMotion
from data.types.position import Position
from keyInput import KeyInput, make_command_input
from logic.battle_logic import BattleLogic
from state.battle_state import BattleState
from view.battle_view import BattleView
from assets.characters.test_boxes import make_body_boxes


class DamageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((640, 400))
        cls.stage = Stage("TrainingStage")

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.logic = BattleLogic(["TestCharacter", "TestCharacter"], self.stage)
        self.entities = self.logic._BattleLogic__fighter_entities
        self.entities[0].set_position(Position(200, 390))
        self.entities[1].set_position(Position(230, 390))

    def attack(self, player=0, power=25, height=AttackHeight.HIGH):
        box = AttackBox(Position(-53, -106), Position(53, 0),
                        CalculatedAttack(power, height))
        self.entities[player].set_box_list((*make_body_boxes(), box))
        return box

    def calc(self, first=None, second=None):
        return self.logic.calc((first or KeyInput(), second or KeyInput()))

    def test_attack_request_is_calculated_before_snapshot_and_hit(self):
        """基本威力を実行時データへ変換し、旧damageではなくその値で命中する。"""
        # 固定仕様を渡してもEntityとスナップショットには計算結果だけが残る。
        definition = AttackDefinition(AttackHeight.LOW, damage=999, base_power=31)
        request = AttackBoxRequest(Position(-53, -106), Position(53, 0), definition)
        self.logic._BattleLogic__param_change_by_request(
            Player.PLAYER_1, (ChangeBoxList((*make_body_boxes(), request)),), self.calc())
        box = self.entities[0].get_box_list()[-1]
        self.assertIsInstance(box, AttackBox)
        self.assertIsInstance(box.attack, CalculatedAttack)
        self.assertEqual(box.attack.power, 31)
        self.assertEqual(box.attack.attack_height, AttackHeight.LOW)
        result = self.calc()
        self.assertEqual(result.entity_snapshots[1].current_hp, 69)
        self.assertEqual(definition.base_power, 31)

    def test_hit_uses_power_and_updates_snapshot(self):
        self.attack(power=25)
        result = self.calc()
        self.assertEqual([e.current_hp for e in result.entity_snapshots], [100, 75])
        self.assertIs(result.result, BattleResult.ONGOING)

    def test_miss_and_zero_power(self):
        self.attack(power=25)
        self.entities[1].set_position(Position(400, 390))
        self.assertEqual(self.calc().entity_snapshots[1].current_hp, 100)
        self.entities[1].set_position(Position(230, 390))
        self.attack(power=0)
        self.assertEqual(self.calc().entity_snapshots[1].current_hp, 100)

    def test_guard_has_no_chip_and_does_not_hit_again_on_release(self):
        self.attack()
        # 2P faces left, so screen-right is back/guard.
        result = self.calc(second=make_command_input(key.RIGHT))
        self.assertEqual(result.entity_snapshots[1].current_hp, 100)
        self.assertEqual(self.calc().entity_snapshots[1].current_hp, 100)

    def test_guard_height_matches_attack_definition(self):
        for height, crouch, expected in ((AttackHeight.HIGH, False, 100),
                                         (AttackHeight.HIGH, True, 100),
                                         (AttackHeight.MIDDLE, True, 75),
                                         (AttackHeight.LOW, False, 75),
                                         (AttackHeight.LOW, True, 100)):
            with self.subTest(height=height, crouch=crouch):
                self.setUp()
                self.attack(height=height)
                result = self.calc(second=make_command_input(key.RIGHT | (key.DOWN if crouch else 0)))
                self.assertEqual(result.entity_snapshots[1].current_hp, expected)

    def test_continuous_attack_and_overlapping_boxes_damage_only_once(self):
        box = self.attack()
        self.entities[0].set_box_list((*make_body_boxes(), box, box))
        for _ in range(5):
            self.assertEqual(self.calc().entity_snapshots[1].current_hp, 75)

    def test_new_attack_window_can_hit_again(self):
        self.attack()
        self.calc()
        self.entities[0].set_box_list(make_body_boxes())
        self.calc()
        self.attack()
        self.assertEqual(self.calc().entity_snapshots[1].current_hp, 50)

    def test_attack_removed_and_readded_in_same_frame_can_hit_again(self):
        box = self.attack()
        collaborator = self.calc()
        self.logic._BattleLogic__param_change_by_request(
            Player.PLAYER_1, (ChangeBoxList(make_body_boxes()),
                              ChangeBoxList((*make_body_boxes(), box))), collaborator)
        self.assertEqual(self.calc().entity_snapshots[1].current_hp, 50)

    def test_restart_resets_hit_tracking(self):
        self.attack()
        collaborator = self.calc()
        self.logic._BattleLogic__param_change_by_request(Player.PLAYER_1, (RestartMotion(),), collaborator)
        self.attack()
        self.assertEqual(self.calc().entity_snapshots[1].current_hp, 50)

    def test_ko_clamps_hp_and_freezes_input_movement_and_frames(self):
        self.attack(power=150)
        result = self.calc()
        self.assertIs(result.result, BattleResult.PLAYER_1_WIN)
        self.assertEqual(result.entity_snapshots[1].current_hp, 0)
        self.assertTrue(self.logic.is_finished())
        self.assertFalse(any(e.is_controllable for e in result.entity_snapshots))
        for _ in range(10):
            frozen = self.calc(make_command_input(key.RIGHT | key.LOW_P))
            self.assertEqual(frozen.entity_snapshots, result.entity_snapshots)
            self.assertEqual(frozen.input_history, result.input_history)
            self.assertIs(frozen.result, BattleResult.PLAYER_1_WIN)

    def test_player_two_can_win(self):
        self.attack(player=1, power=100)
        self.assertIs(self.calc().result, BattleResult.PLAYER_2_WIN)

    def test_simultaneous_ko_is_draw(self):
        self.attack(player=0, power=100)
        self.attack(player=1, power=100)
        result = self.calc()
        self.assertEqual([e.current_hp for e in result.entity_snapshots], [0, 0])
        self.assertIs(result.result, BattleResult.DOUBLE_KO)

    def test_trade_applies_both_attacks_before_result(self):
        self.attack(player=0, power=100)
        self.attack(player=1, power=20)
        result = self.calc()
        self.assertEqual([e.current_hp for e in result.entity_snapshots], [80, 0])
        self.assertIs(result.result, BattleResult.PLAYER_1_WIN)

    def test_negative_damage_is_rejected_without_healing(self):
        with self.assertRaises(ValueError):
            self.entities[0].decrease_hp(-5)
        self.assertEqual(self.entities[0].get_current_hp(), 100)

    def test_hud_and_all_results_render(self):
        screen = pygame.Surface((640, 400))
        view = BattleView(self.stage, screen)
        snapshot = self.calc()
        for result in BattleResult:
            view.update(0, replace(snapshot, result=result))
            view.draw()
        self.attack(player=0, power=100)
        self.attack(player=1, power=100)
        view.update(0, self.calc())
        view.draw()
        pygame.image.save(screen, "/tmp/battle-ko-preview.png")

    def test_actual_character_inputs_reach_ko(self):
        # 起動時と同じキャラクターで、移動から攻撃、KOまでを検証する。
        logic = BattleLogic([DEFAULT_CHARACTER, DEFAULT_CHARACTER], self.stage)
        for _ in range(120):
            state = logic.calc((make_command_input(key.RIGHT), make_command_input(key.LEFT)))
            first, second = state.entity_snapshots
            if abs(first.position.x - second.position.x) < 60:
                break
        self.assertLess(abs(first.position.x - second.position.x), 60)
        # KO経路のテストは、編集可能な最大HPの値に依存させない。
        defender = logic._BattleLogic__fighter_entities[Player.PLAYER_2]
        defender.decrease_hp(defender.get_current_hp() - 1)
        logic.calc((make_command_input(key.LOW_P), KeyInput()))
        for _ in range(20):
            state = logic.calc((KeyInput(), KeyInput()))
            if logic.is_finished():
                break
        self.assertIs(state.result, BattleResult.PLAYER_1_WIN)
        self.assertEqual(state.entity_snapshots[1].current_hp, 0)

    def test_rematch_resets_hp_result_and_ignores_enter_during_match(self):
        state = BattleState()
        state.initialize({"characters": ["TestCharacter", "TestCharacter"],
                          "stage": "TrainingStage", "screen": pygame.Surface((640, 400))})
        event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        initial = state.logic
        state.handle_events([event])
        self.assertIs(state.logic, initial)
        self.attack(power=100)
        self.calc()
        state.logic = self.logic
        state.handle_events([event])
        self.assertIsNot(state.logic, self.logic)
        snapshot = state.logic.calc((KeyInput(), KeyInput()))
        self.assertIs(snapshot.result, BattleResult.ONGOING)
        self.assertEqual([e.current_hp for e in snapshot.entity_snapshots], [100, 100])


if __name__ == "__main__":
    unittest.main()
