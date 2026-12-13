import pygame
from collaborator.battle_collaborator import BattleCollaborator
from constants import const
from constants.side import Side
from constants.battle_result import BattleResult
from view.abstract_view import AbstractView
from data.types.position import Position
from data.types.input_history import InputHistory
from data.types.camera import Camera
from data.runtime.entity_snapshot import EntitySnapshot
from defs.stage import Stage
from data.types.box import AbstractBox, AttackBox, CollisionBox, HurtBox
from assets.layer import Layer
from assets.animation_cache import AnimationCache

from icecream import ic


def make_debug_box_surface(
    size: tuple[int, int],
    color: tuple[int, int, int],
) -> pygame.Surface:
    """透明度80%の面と、透明度0%の枠線を持つ判定表示を作る。"""
    surface = pygame.Surface(size, flags=pygame.SRCALPHA)
    surface.fill((*color, 51))
    pygame.draw.rect(surface, (*color, 255), surface.get_rect(), width=1)
    return surface


def get_debug_box_color(box: AbstractBox) -> tuple[int, int, int]:
    if isinstance(box, CollisionBox):
        return 0, 255, 0
    if isinstance(box, AttackBox):
        return 255, 0, 0
    if isinstance(box, HurtBox):
        return 0, 0, 255
    return 255, 255, 255


def calculate_camera_position(
    entity_positions: tuple[Position, ...],
    stage_size: tuple[int, int],
    camera_size: tuple[int, int],
) -> Position:
    """両キャラクターの中点を中心に収めるカメラ左上座標を返す。"""
    if not entity_positions:
        raise ValueError("Camera tracking requires at least one entity")

    tracked_positions = entity_positions[:2]
    center_x = sum(position.x for position in tracked_positions) / len(tracked_positions)
    center_y = sum(position.y for position in tracked_positions) / len(tracked_positions)
    camera_width, camera_height = camera_size
    stage_width, stage_height = stage_size
    max_x = max(0, stage_width - camera_width)
    max_y = max(0, stage_height - camera_height)

    return Position(
        int(min(max(0, center_x - camera_width / 2), max_x)),
        int(min(max(0, center_y - camera_height / 2), max_y)),
    )


def calculate_camera_size(
    entity_positions: tuple[Position, ...],
    stage_size: tuple[int, int],
    max_character_distance: float,
    minimum_size: tuple[int, int] = (320, 200),
) -> tuple[int, int]:
    """キャラクター間の水平距離に応じてカメラサイズを求める。"""
    if len(entity_positions) < 2:
        return minimum_size

    minimum_width, minimum_height = minimum_size
    aspect_ratio = minimum_width / minimum_height
    stage_width, stage_height = stage_size
    maximum_width = min(
        stage_width,
        int(stage_height * aspect_ratio),
        max(minimum_width, round(max_character_distance)),
    )
    minimum_width = min(minimum_width, maximum_width)
    distance = min(
        abs(entity_positions[0].x - entity_positions[1].x),
        max_character_distance,
    )
    camera_width = round(min(maximum_width, max(minimum_width, distance)))
    camera_height = round(camera_width / aspect_ratio)
    return camera_width, camera_height


class BattleView(AbstractView):
    def __init__(self,
                 stage: Stage,
                 screen: pygame.Surface
                 ) -> None:
        super().__init__(screen)
        self.__stage = stage
        self.__dt = 0
        self.__font = pygame.font.SysFont(None, 15)
        self.__hud_font = pygame.font.SysFont(None, 24)
        self.__result_font = pygame.font.SysFont(None, 64)

    def update(self, dt: int, collaborator: BattleCollaborator) -> None:
        """
        更新処理
        """
        self.__dt = dt
        self.__collaborator = collaborator

    def draw(self) -> None:
        """
        描画処理
        """
        entity_snapshots: tuple[EntitySnapshot, ...] = self.__collaborator.entity_snapshots
        input_history = self.__collaborator.input_history

        super().draw()

        # TODO: bilt先をカメラ位置に応じて調整する
        # 背景を描画
        stage_layer_list: list[Layer] = list(map(lambda x:
                                                 AnimationCache.get_stage_layer(self.__stage.get_stage_name(), x),
                                                 self.__stage.get_image_file_name_list()))
        world = pygame.Surface(self.__stage.get_stage_size())
        world.fill((0, 0, 0))
        for stage_layer in stage_layer_list:
            world.blit(stage_layer.frames[0], (0, 0))

        # エンティティを描画
        for entity in entity_snapshots:
            #ic(entity)
            character_folder = entity.character_name
            motion_kind = entity.motion_kind
            layer = AnimationCache.get_character_layer(character_folder, motion_kind)

            if 1 <= len(layer.frames):
                frame_idx = entity.state_frame_idx
                layer_frame_idx = entity.layer_idx
                #if entity.get_motion_kind() == "STAND_LOW_PUNCH":
                #    ic("{}, {}".format(frame_idx, layer_frame_idx))
                #ic("{}, {}".format(frame_idx, layer_frame_idx))

                rect = layer.frames[0].get_rect()
                #ic(layer.frames[layer_frame_idx])

                if len(layer.frames) <= layer_frame_idx:
                    # レイヤーが超過してしまった場合
                    layer_frame_idx = 0
                #ic(layer_frame_idx)

                frame = layer.frames[layer_frame_idx]
                if entity.side == Side.LEFT:
                    frame = pygame.transform.flip(frame, True, False)

                world.blit(frame,
                            (entity.position.x - rect.width // 2,
                             entity.position.y - layer.get_height()))


                # ボックスの描画
                # TODO: デバッグ用。別メソッドに切り出す。
                box_list: tuple[AbstractBox, ...] = entity.now_box_list
                for box in box_list:
                    rect = pygame.Rect(
                        int(entity.position.x + box.get_start_position().x),
                        int(entity.position.y + box.get_start_position().y),
                        box.get_width(),
                        box.get_height()
                    )
                    debug_box = make_debug_box_surface(
                        (rect.width, rect.height),
                        get_debug_box_color(box),
                    )
                    world.blit(debug_box, rect)

        # TODO: カメラコントローラクラスを別途実装する。
        # カメラの位置を下記に応じて調整する。
        # 1. エンティティの位置
        # 2. ステージの端
        # 3. 超必殺技の演出時
        # 4. KO時
        entity_positions = tuple(entity.position for entity in entity_snapshots)
        camera_size = calculate_camera_size(
            entity_positions,
            self.__stage.get_stage_size(),
            self.__stage.get_max_character_distance(),
        )
        camera_position = calculate_camera_position(
            entity_positions,
            self.__stage.get_stage_size(),
            camera_size,
        )
        camera = Camera(camera_position, *camera_size)
        #ic(camera.position.to_tuple())
        #ic(camera)
        cut = world.subsurface(camera.to_rect())
        scaled = pygame.transform.scale(cut, (const.DEFAULT_SCREEN_WIDTH, const.DEFAULT_SCREEN_HEIGHT))
        self._screen.blit(scaled, (0, 0))

        # 入力履歴を描画
        # TODO: デバッグ用。別メソッドに切り出す。
        for player, player_history in enumerate(input_history):
            y: int = 72
            x = player * 200
            for i in player_history:
                history = self.__font.render(
                    f"P{player + 1} {i.keyInput.to_str()}: {i.frameCount}",
                    True,
                    (0, 0, 0),
                )
                self._screen.blit(history, (x, y))
                y += 20

        self.__draw_health_and_result()

    def __draw_health_and_result(self) -> None:
        width, height = self._screen.get_size()
        margin, gap = 16, 40
        bar_width = max(1, (width - margin * 2 - gap) // 2)
        for player, entity in enumerate(self.__collaborator.entity_snapshots):
            left = margin if player == 0 else width - margin - bar_width
            background = pygame.Rect(left, 32, bar_width, 20)
            pygame.draw.rect(self._screen, (30, 34, 44), background)
            ratio = max(0.0, min(1.0, entity.current_hp / max(1, entity.max_hp)))
            fill_width = round(bar_width * ratio)
            fill_left = left if player == 0 else left + bar_width - fill_width
            color = (70, 210, 130) if ratio > 0.25 else (240, 90, 80)
            pygame.draw.rect(self._screen, color, (fill_left, 32, fill_width, 20))
            pygame.draw.rect(self._screen, (235, 240, 245), background, width=1)
            label = self.__hud_font.render(
                f"P{player + 1}  {entity.current_hp} / {entity.max_hp}", True, (255, 255, 255))
            # 背景画像の明るさによらず体力値を読めるようにする。
            label_rect = label.get_rect(topleft=(left, 8))
            pygame.draw.rect(self._screen, (30, 34, 44), label_rect.inflate(6, 2))
            self._screen.blit(label, label_rect)

        result = self.__collaborator.result
        if result is BattleResult.ONGOING:
            return
        overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 130))
        self._screen.blit(overlay, (0, 0))
        title = "DOUBLE K.O." if result is BattleResult.DOUBLE_KO else "K.O."
        winner = {BattleResult.PLAYER_1_WIN: "PLAYER 1 WINS",
                  BattleResult.PLAYER_2_WIN: "PLAYER 2 WINS",
                  BattleResult.DOUBLE_KO: "DRAW"}[result]
        for text, font, offset in ((title, self.__result_font, -45),
                                   (winner, self.__hud_font, 10),
                                   ("Enter: Rematch", self.__hud_font, 45)):
            surface = font.render(text, True, (255, 240, 200))
            self._screen.blit(surface, surface.get_rect(center=(width // 2, height // 2 + offset)))
