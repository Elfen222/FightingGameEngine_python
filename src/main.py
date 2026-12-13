#!/usr/bin/env python3
import pygame
import sys

from config import config
from constants import const
from constants.character_list import DEFAULT_CHARACTER
from state.state_manager import StateManager
from state.battle_state import BattleState
# import ipdb; ipdb.set_trace()

# 初期化
# TODO: 画面サイズやステージの設定を外部ファイルから読み込むようにする
const.get_asset_dir()
pygame.init()

screen: pygame.Surface = pygame.display.set_mode(config.window_size, flags=0)
pygame.display.set_caption("格闘ゲームエンジン")

# 背景の指定
stage = 'SeaStage'

#: 両プレイヤーに、現在の環境で利用できる初期キャラクターを指定する。
characters = [DEFAULT_CHARACTER, DEFAULT_CHARACTER]

# ステート管理の初期化
state_manager: StateManager = StateManager()
state_manager.push_state(BattleState(), {
    "characters": characters,
    "stage": stage,
    "screen": screen
})

# メインループ
clock = pygame.time.Clock()
running:     bool = True
frame_idx:   int = 0
frame_timer: int = 0
while running:
    dt: int = clock.tick(60)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    state_manager.handle_events(pygame.event.get())
    state_manager.update(dt)
    state_manager.draw()

    pygame.display.flip()

# 終了処理
pygame.event.clear()
pygame.display.quit()
pygame.quit()
sys.exit()
