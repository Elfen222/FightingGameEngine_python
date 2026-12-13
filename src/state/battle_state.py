from typing import Any, Iterable, Optional
import pygame
from pygame.key import ScancodeWrapper
from constants.stage_list import STAGE_LIST
from logic.battle_logic import BattleLogic
from collaborator.battle_collaborator import BattleCollaborator
from view.battle_view import BattleView
from view.battle_audio import BattleAudio
from state.abstruct_state import AbstractState
from keyInput import KeyInput, make_key_input
from defs.stage import Stage
from constants import key

#from icecream import ic


class BattleState(AbstractState):
    """バトル画面のステート。ロジック・ビュー・入力を束ねる。"""

    def __init__(self) -> None:
        super().__init__()

    def initialize(self, request: Optional[Any] = None) -> None:
        """
        request の想定:
        {
          "characters": list[str],
          "stage": str,
          "screen": pygame.Surface
        }
        """
        if request is None:
            raise ValueError("BattleState.initialize requires request parameter")

        stage: Stage = STAGE_LIST[request.get("stage")]
        self.key_inputs = (KeyInput(), KeyInput())
        self.screen = request.get("screen")
        self.characters = list(request.get("characters"))
        self.stage = stage
        self.logic = BattleLogic(self.characters, self.stage)

        self.view = BattleView(stage, self.screen)
        self.audio = BattleAudio()

    def handle_events(self, events: Iterable[Any]) -> None:
        if self.logic.is_finished():
            if any(event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER)
                   for event in events):
                self.audio.stop()
                self.logic = BattleLogic(self.characters, self.stage)
            self.key_inputs = (KeyInput(), KeyInput())
            return
        # ここではキーの押下状態だけ KeyInput に反映
        pressed: ScancodeWrapper = pygame.key.get_pressed()
        player_2_key_config = {
            key.UP: pygame.K_UP,
            key.DOWN: pygame.K_DOWN,
            key.LEFT: pygame.K_LEFT,
            key.RIGHT: pygame.K_RIGHT,
            key.LOW_P: pygame.K_KP1,
            key.MID_P: pygame.K_KP2,
            key.HIGH_P: pygame.K_KP3,
            key.LOW_K: pygame.K_KP4,
            key.MID_K: pygame.K_KP5,
            key.HIGH_K: pygame.K_KP6,
            key.START: pygame.K_KP_ENTER,
        }
        self.key_inputs = (
            make_key_input(pressed),
            make_key_input(pressed, player_2_key_config),
        )

    def update(self, dt: int = 0) -> None:
        collaborator: BattleCollaborator = self.logic.calc(self.key_inputs)
        self.audio.play(self.logic.drain_sound_events())
        self.view.update(dt, collaborator)

    def draw(self) -> None:
        self.view.draw()

    def on_exit(self) -> None:
        self.audio.stop()
