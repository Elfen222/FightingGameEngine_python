"""二人対戦の入力解釈、モーション要求の適用、移動、命中、勝敗を処理する。

BattleLogicが可変なEntityを所有し、BehaviorとViewにはBattleCollaboratorを
通してスナップショットを渡す。音声も再生せず、SoundEventとして通知する。
このモジュールの幾何補助関数は、位置補正と判定領域の接触確認に使用する。
"""

from defs.attack import AttackBoxRequest
from data.types.calculated_attack import CalculatedAttack
from constants.battle_result import BattleResult
from constants.player import Player
from constants.side import Side
from constants.motion_kind import MotionKind
from constants import key
from keyInput import KeyInput, make_command_input
from data.types.input_history import InputHistory
from data.runtime.entity import Entity
from data.runtime.entity_snapshot import EntitySnapshot
from defs.stage import Stage
from defs.sound_event import SoundEvent
from data.types.box import AbstractBox, AttackBox, CollisionBox, HurtBox
from defs.motion_command import (
    ChangeBoxList, ChangeFrameIndex, ChangeLayerIdx, ChangeMotion, MotionCommand,
    PlaySound, RestartMotion, SetAcceleration, SetControlable, SetEnemyAcceleration,
    SetEnemyVelocity, SetFalling, SetVelocity,
)
from data.types.acceleration import Acceleration
from data.types.position import Position
from data.types.velocity import Velocity
from collaborator.battle_collaborator import BattleCollaborator

from icecream import ic


def constrain_character_distance(
    old_positions: tuple[Position, Position],
    new_positions: tuple[Position, Position],
    max_distance: float,
) -> tuple[Position, Position]:
    """移動候補の水平距離を制限し、二体が離れすぎないようにする。

    上限を超えた距離を、各ファイターの外向き移動量に比例して戻す。
    両者とも外向きに移動していない場合は、補正量を半分ずつ負担する。
    上下方向の位置は変更しない。

    Args:
        old_positions: 移動前の位置。1P、2Pの順で指定する。
        new_positions: 移動後の候補位置。old_positionsと同じ順で指定する。
        max_distance: 二体の原点間に許される最大水平距離。

    Returns:
        距離補正後の位置を、入力と同じプレイヤー順に並べたタプル。
    """
    # 移動候補の左右関係から、二体が離れる方向と現在の距離を求める。
    first, second = new_positions
    direction = 1 if second.x >= first.x else -1
    distance = abs(second.x - first.x)
    if distance <= max_distance:
        return new_positions

    # 上限超過分のうち、どちらがどれだけ外向き移動を行ったか調べる。
    excess = distance - max_distance
    first_outward = max(0, -direction * (first.x - old_positions[0].x))
    second_outward = max(0, direction * (second.x - old_positions[1].x))
    total_outward = first_outward + second_outward
    # 外向き移動の比率で戻し量を配分する。比率が取れなければ等分する。
    if total_outward == 0:
        first_share = excess / 2
    else:
        first_share = excess * first_outward / total_outward
    second_share = excess - first_share

    # Xだけを内側へ戻し、ジャンプなどによるYの変化は保持する。
    return (
        Position(first.x + direction * first_share, first.y),
        Position(second.x - direction * second_share, second.y),
    )


def resolve_pushbox_overlap(
    positions: tuple[Position, Position],
    collision_boxes: tuple[CollisionBox, CollisionBox],
    stage_width: int,
) -> tuple[Position, Position]:
    """押し合い判定の水平な重なりを、壁までの余裕に応じて解消する。

    上下に重なっていなければ押し返さない。左右の余裕が不足する場合は
    移動できる範囲だけ補正する。Boxの相対座標は向きによる反転をせずに使う。

    Args:
        positions: 移動候補位置。1P、2Pの順で指定する。
        collision_boxes: 各位置に対応する押し合い判定。
        stage_width: 左端を0としたステージ右端のX座標。

    Returns:
        押し返し後の位置。プレイヤー順とY座標は維持する。
    """
    # 先に上下方向の区間を比較する。辺が接するだけの場合も押し返さない。
    vertical_bounds = tuple(
        (
            position.y + box.get_start_position().y,
            position.y + box.get_end_position().y,
        )
        for position, box in zip(positions, collision_boxes)
    )
    if max(bound[0] for bound in vertical_bounds) >= min(
        bound[1] for bound in vertical_bounds
    ):
        return positions

    # プレイヤー番号ではなく、判定領域の中心位置で左右の担当を決める。
    horizontal_centers = tuple(
        position.x
        + (box.get_start_position().x + box.get_end_position().x) / 2
        for position, box in zip(positions, collision_boxes)
    )
    left_index, right_index = (
        (0, 1) if horizontal_centers[0] <= horizontal_centers[1] else (1, 0)
    )
    left_position = positions[left_index]
    right_position = positions[right_index]
    left_box = collision_boxes[left_index]
    right_box = collision_boxes[right_index]
    overlap = (
        left_position.x + left_box.get_end_position().x
        - right_position.x - right_box.get_start_position().x
    )
    if overlap <= 0:
        return positions

    # 判定領域が壁を越えない原点の限界位置を求める。
    left_limit = -left_box.get_start_position().x
    right_limit = stage_width - right_box.get_end_position().x
    # 左側へ半分を負担させ、壁で移動できない分も含めた残りを右側へ渡す。
    left_shift = min(overlap / 2, left_position.x - left_limit)
    remaining = overlap - left_shift
    right_shift = min(remaining, right_limit - right_position.x)
    remaining -= right_shift
    if remaining > 0:
        # 右側も壁で押せなかった場合は、左側に残っている余裕を使う。
        extra_left_shift = min(remaining, left_position.x - left_limit - left_shift)
        left_shift += extra_left_shift

    # 左右の位置関係にかかわらず、戻り値は元のプレイヤー順に戻す。
    resolved = list(positions)
    resolved[left_index] = Position(left_position.x - left_shift, left_position.y)
    resolved[right_index] = Position(right_position.x + right_shift, right_position.y)
    return resolved[0], resolved[1]


def determine_facing_sides(
    positions: tuple[Position, Position],
    current_sides: tuple[Side, Side],
) -> tuple[Side, Side]:
    """二体のX座標から、互いに向き合う向きの候補を返す。

    Args:
        positions: 1P、2Pの順に並んだ現在位置。
        current_sides: X座標が同じときに維持する現在の向き。

    Returns:
        1P、2Pの向き。空中で向きを更新するかどうかは呼び出し側が決める。
    """
    # X座標が異なるときだけ向きを決定し、同じ位置では向きの反転を防ぐ。
    if positions[Player.PLAYER_1].x < positions[Player.PLAYER_2].x:
        # プレイヤー１が右向き、プレイヤー２が左向き
        return Side.RIGHT, Side.LEFT
    if positions[Player.PLAYER_1].x > positions[Player.PLAYER_2].x:
        # プレイヤー１が左向き、プレイヤー２が右向き
        return Side.LEFT, Side.RIGHT
    return current_sides


def get_world_box_bounds(
    position: Position,
    side: Side,
    box: AbstractBox,
) -> tuple[float, float, float, float]:
    """エンティティ相対の判定領域を、向きを反映したワールド座標へ変換する。

    Args:
        position: 判定領域を所有するエンティティの原点。
        side: エンティティの向き。左向きの場合はX方向を反転する。
        box: 右向きを基準とした相対座標の判定領域。

    Returns:
        ワールド座標の左端、上端、右端、下端の順に並んだタプル。
    """
    # 左向きでは開始・終了のXを反転し、反転後もleft <= rightになるよう交換する。
    start = box.get_start_position()
    end = box.get_end_position()
    if side == Side.RIGHT:
        left = position.x + start.x
        right = position.x + end.x
    else:
        left = position.x - end.x
        right = position.x - start.x
    # 上下方向は向きに依存しないため、原点のYを加えるだけでよい。
    return left, position.y + start.y, right, position.y + end.y


def boxes_overlap(
    first_position: Position,
    first_side: Side,
    first_box: AbstractBox,
    second_position: Position,
    second_side: Side,
    second_box: AbstractBox,
) -> bool:
    """
    二つのBoxが面積を持って重なっているか判定する。

    Args:
        first_position: 一つ目の領域を所有するエンティティの位置。
        first_side: 一つ目のエンティティの向き。
        first_box: 一つ目の判定領域。
        second_position: 二つ目の領域を所有するエンティティの位置。
        second_side: 二つ目のエンティティの向き。
        second_box: 二つ目の判定領域。

    Returns:
        両軸で面積を持って重なる場合はTrue。辺や角の接触だけならFalse。
    """
    # 二つの判定を同じワールド座標へ変換してから比較する。
    first_left, first_top, first_right, first_bottom = get_world_box_bounds(
        first_position, first_side, first_box
    )
    second_left, second_top, second_right, second_bottom = get_world_box_bounds(
        second_position, second_side, second_box
    )
    # 不等号を厳密比較にすることで、境界だけの接触を命中から除外する。
    return (
        first_left < second_right
        and second_left < first_right
        and first_top < second_bottom
        and second_top < first_bottom
    )


class BattleLogic:
    """固定二体のファイターについて、一試合の戦闘状態を管理する。

    calcの一回をゲームの一フレームとして扱い、入力解釈、Behaviorへの
    問い合わせ、移動補正、命中、勝敗の順に処理する。Behaviorが返す命令を
    このクラスで適用し、外部にはEntitySnapshotとSoundEventを渡す。

    Attributes:
        __fighter_entities: Playerの添字順に所有する固定二体の可変Entity。
        __stage: 初期位置、床、移動範囲、距離上限を定めるステージ仕様。
        __result: 試合進行中、勝利、または相打ちKOを表す結果。
        __sound_events: 描画側へ引き渡す未処理の効果音要求。
        __played_motion_sounds: 各プレイヤーの再生済みフレーム・音名の組。
        __input_history: 向きを基準に変換し、攻撃入力を集約した入力履歴。
        __previous_attack_bits: 攻撃ボタンの新規押下検出に使う前回のビット。
        __pending_attack_bits: 同時押し猶予中に集めた攻撃ボタンのビット。
        __attack_buffer_frames: 各プレイヤーの攻撃入力集約の残りフレーム数。
        __hit_targets_by_attacker: 攻撃が有効な間の重複命中を防ぐ対象の記録。
        __enemy_velocity_commands: 命中時に相手へ適用する予約済み速度要求。
        __enemy_acceleration_commands: 命中時に相手へ適用する予約済み加速度要求。
    """

    def __init__(self, characters: list[str], stage: Stage) -> None:
        """ファイター、入力履歴、命中記録を作り、初期モーションを開始する。

        Args:
            characters: 1P、2Pの順に並んだキャラクター登録名。
            stage: 対戦に使用するステージ定義。
        """
        # 固定二体の操作キャラクターを初期化する。
        # 弾など寿命や更新規則が異なるエンティティは、このコンテナへ混在させない。
        self.__fighter_entities: tuple[Entity, Entity] = (
            Entity(
                characters[Player.PLAYER_1],
                Player.PLAYER_1,
                True,
                Side.RIGHT,
            ),
            Entity(
                characters[Player.PLAYER_2],
                Player.PLAYER_2,
                True,
                Side.LEFT,
            ),
        )
        # 試合結果と、音声再生の引き渡し・重複防止に使う記録を初期化する。
        self.__stage: Stage = stage
        self.__result = BattleResult.ONGOING
        self.__sound_events: list[SoundEvent] = []
        self.__played_motion_sounds: list[set[tuple[int, str]]] = [set() for _ in Player]

        # プレイヤーごとに独立した履歴を持ち、入力の相互混入を防ぐ。
        self.__input_history: tuple[list[InputHistory], list[InputHistory]] = ([], [])

        # 前フレームの生の攻撃入力を保持し、押し続けと新規押下を区別する。
        self.__previous_attack_bits: list[int] = [0 for _ in Player]

        # 猶予内の押下を集め、集約完了時にまとめてコマンド判定へ渡す。
        self.__pending_attack_bits: list[int] = [0 for _ in Player]

        # 攻撃入力の集約フレーム数をカウントする。0のときは集約中ではない。
        self.__attack_buffer_frames: list[int] = [0 for _ in Player]

        # ガードを含む命中済み対象を記録する。攻撃判定消滅やモーション変更で消去する。
        self.__hit_targets_by_attacker: list[set[Player]] = [set() for _ in Player]

        # 相手側のエンティティの速度・加速度の変更要求を保存するリスト。
        self.__enemy_velocity_commands: list[SetEnemyVelocity | None] = [
            None for _ in Player
        ]
        self.__enemy_acceleration_commands: list[SetEnemyAcceleration | None] = [
            None for _ in Player
        ]

        # ステージ定義に従ってファイターの初期位置を決める
        for player in Player:
            self.__fighter_entities[player].set_position(
                self.__stage.get_initial_position(player)
            )

        # 初期化時は成立入力がないため、空の候補列と初期スナップショットを渡す。
        succeed_motion_kind_list: tuple[tuple[MotionKind, ...], tuple[MotionKind, ...]] = ((),())
        triggered_motion_kind_list: tuple[tuple[MotionKind, ...], tuple[MotionKind, ...]] = ((),())
        collaborator: BattleCollaborator = BattleCollaborator(
            self.__make_fighter_snapshots(),
            tuple(tuple(history) for history in self.__input_history),
            succeed_motion_kind_list,
            triggered_motion_kind_list,
        )

        for player in Player:
            # 両者の開始命令を適用し、移動処理に必要なBoxなどを準備する。
            request = self.__fighter_entities[player].get_now_motion().get_behavior().on_enter(player, collaborator)
            self.__param_change_by_request(player, request, collaborator)

    def calc(self, key_inputs: tuple[KeyInput, KeyInput]) -> BattleCollaborator:
        """入力から戦闘を一フレーム進め、更新後の参照用状態を返す。

        入力判定、モーション遷移、フレーム固有要求の適用、移動補正、
        命中処理、KO判定の順に実行する。試合終了後は更新を行わない。
        時間差分は受け取らず、呼び出し一回を固定の一フレームとして扱う。

        Args:
            key_inputs: 1P、2Pの現在入力。左右は画面座標を基準として渡す。

        Returns:
            ファイタースナップショット、入力履歴、成立モーション候補、
            このフレームの新規成立候補、および試合結果を持つ参照用データ。
        """

        # ----------------------------------------------
        # 終了判定
        # ----------------------------------------------
        if self.is_finished():
            # 終了後は入力を無視して、結果だけを返す。
            return BattleCollaborator(
                self.__make_fighter_snapshots(),
                tuple(tuple(history) for history in self.__input_history),
                ((), ()), ((), ()), self.__result,
            )
        # 入力の前後方向を解釈する前に、地上ファイターの向きを位置に合わせる。
        self.__update_facing_sides()

        # ----------------------------------------------
        # コマンド判定
        # ----------------------------------------------
        # 向きを基準に左右を変換してから入力履歴へ保存
        for player in Player:
            history = self.__input_history[player]
            key_input = key_inputs[player]
            # 左向きの入力を反転し、RIGHTを前方、LEFTを後方として統一する。
            if self.__fighter_entities[player].get_side() == Side.LEFT:
                key_input = key_input.mirrored_horizontally()
            # 攻撃ボタンだけを同時押し猶予で集約し、方向入力は即時に渡す。
            key_input = self.__buffer_attack_input(player, key_input)
            # 同じ入力が続く間は新しい要素を作らず、継続フレーム数を増やす。
            if not history or history[-1].keyInput != key_input:
                history.append(InputHistory(key_input, 1))
            else:
                history[-1] = InputHistory(
                    history[-1].keyInput,
                    history[-1].frameCount + 1,
                )
            # 履歴の要素数ではなく、記録している総フレーム数に上限を設ける。
            self.__trim_input_history(history)

        # コマンドの成否を判定する。遷移の可否は各behaviorが決める。
        command_results = tuple(
            self.__judge_command(
                entity.get_character().get_command_dict(),
                self.__input_history[entity.get_player()],
            )
            for entity in self.__fighter_entities
        )
        # 押し続けで成立する候補と、このフレームに発火した候補を別々に渡す。
        succeed_motion_kind_list = tuple(result[0] for result in command_results)
        triggered_motion_kind_list = tuple(result[1] for result in command_results)

        # ----------------------------------------------
        # Behavior問合せ
        # ----------------------------------------------
        # 同一段階の開始時点のスナップショットを、両者の遷移判断へ渡す。
        collaborator: BattleCollaborator = BattleCollaborator(
            self.__make_fighter_snapshots(),
            tuple(tuple(history) for history in self.__input_history),
            succeed_motion_kind_list,
            triggered_motion_kind_list,
        )

        # 遷移の可否はBehaviorが判断し、実際の状態更新は命令解釈処理で行う。
        for entity in self.__fighter_entities:
            request = entity.get_now_motion().get_behavior().on_transition(entity.get_player(), collaborator)
            self.__param_change_by_request(entity.get_player(), request, collaborator)

        # on_transitionでモーションやフレームが変わるため、
        # on_frame_updateには更新後の状態を渡す。
        collaborator = BattleCollaborator(
            self.__make_fighter_snapshots(),
            tuple(tuple(history) for history in self.__input_history),
            succeed_motion_kind_list,
            triggered_motion_kind_list,
        )

        # 遷移後のBehaviorへ、現在フレームの判定・画像・速度などを問い合わせる。
        for entity in self.__fighter_entities:
            # 命令がモーションやフレームを変更したか、適用前後で比較する。
            motion_kind_before_update = entity.get_motion_kind()
            frame_idx_before_update = entity.get_state_frame_idx()
            request = entity.get_now_motion().get_behavior().on_frame_update(
                entity.get_player(), collaborator
            )
            self.__param_change_by_request(entity.get_player(), request, collaborator)
            if (entity.get_motion_kind() == motion_kind_before_update
                    and entity.get_state_frame_idx() == frame_idx_before_update):
                # モーションとフレームの値が変わらなかった場合だけ、通常の一フレーム進行を行う。
                entity.increment_state_index()

        # ----------------------------------------------
        # 位置更新
        # ----------------------------------------------
        # 補正前の位置を保持し、距離上限の計算に使う外向き移動量を測れるようにする。
        old_positions = tuple(entity.get_position() for entity in self.__fighter_entities)
        new_positions: list[Position] = []
        collision_boxes: list[CollisionBox] = []
        for entity in self.__fighter_entities:
            # 押し合い判定は、壁補正と二体間の重なり解消の両方に使う。
            collision: CollisionBox = entity.get_collision()
            collision_boxes.append(collision)

            # 落下状態のときだけ加速度を積算し、その速度で位置を進める。
            if entity.is_falling():
                entity.set_velocity(entity.get_velocity() + entity.get_acceleration())

            # まず各ファイター単独で、壁・画面上端・床の範囲へ候補位置を収める。
            new_position: Position = entity.get_position() + entity.get_velocity()
            new_position = self.__fix_position_over(new_position, collision)
            new_positions.append(new_position)

        # 外向き移動による離れすぎを抑えてから、押し合い判定の重なりを解消する。
        constrained_positions = constrain_character_distance(
            old_positions,
            (new_positions[Player.PLAYER_1], new_positions[Player.PLAYER_2]),
            self.__stage.get_max_character_distance(),
        )
        constrained_positions = resolve_pushbox_overlap(
            constrained_positions,
            (
                collision_boxes[Player.PLAYER_1],
                collision_boxes[Player.PLAYER_2],
            ),
            self.__stage.get_width(),
        )

        # プレイヤーの着地判定
        for player in Player:
            entity = self.__fighter_entities[player]
            new_position = constrained_positions[player]
            entity.set_position(new_position)
            floor_height = self.__stage.get_height() - self.__stage.get_floor_height()

            # 現在の着地条件は「落下フラグが有効かつ床に到達」である。
            if entity.is_falling() and new_position.y >= floor_height:
                # 地面に着地している場合、落下フラグを切り、Y軸速度を0にする。
                entity.set_falling(False)
                entity.set_velocity(Velocity(entity.get_velocity().x, 0))
            else:
                # 着地条件を満たさないフレームでは、落下フラグを有効にする。
                entity.set_falling(True)

        # 移動で左右が入れ替わった場合を反映してから、攻撃領域の左右反転に使う。
        self.__update_facing_sides()

        # ----------------------------------------------
        # 状態異常の更新処理
        # ----------------------------------------------
        # TODO: 持続時間の更新と効果の適用は、この位置ではまだ実装していない。

        # ----------------------------------------------
        # 命中処理と勝敗の確定
        # ----------------------------------------------
        # 移動後の判定領域で命中を収集し、ガード・HP減少・反動を適用する。
        self.__resolve_attack_hits(
            succeed_motion_kind_list,
            triggered_motion_kind_list,
        )

        # 両者のダメージをすべて適用した後で、通常KOと相打ちKOを区別する。
        self.__judge_ko()

        # 外部が可変Entityを直接参照しないよう、更新後のスナップショットを作る。
        return BattleCollaborator(
            self.__make_fighter_snapshots(),
            tuple(tuple(history) for history in self.__input_history),
            succeed_motion_kind_list,
            triggered_motion_kind_list,
            self.__result,
        )

    def drain_sound_events(self) -> tuple[SoundEvent, ...]:
        """未処理の効果音要求をまとめて取り出し、内部キューを空にする。

        Returns:
            前回取り出してから蓄積した音イベントのタプル。
            続けて呼んだ場合は空タプルを返す。
        """
        # キューの内容を固定してから消去し、同じイベントの再配送を防ぐ。
        events = tuple(self.__sound_events)
        self.__sound_events.clear()
        return events

    def is_finished(self) -> bool:
        """KO判定により、進行中以外の試合結果が確定していればTrueを返す。"""
        return self.__result is not BattleResult.ONGOING

    def __judge_ko(self) -> None:
        """両者のHPから勝敗を確定し、試合終了時には操作と移動を止める。

        両者のHPが0なら相打ちKO、一方だけなら残った側の勝利にする。
        勝敗を確定するとcalcは以後のフレーム更新を行わない。
        """
        # 相打ちの全ダメージを適用した後で、勝敗を一度だけ確定する。
        defeated = tuple(entity.get_current_hp() == 0 for entity in self.__fighter_entities)
        if all(defeated):
            self.__result = BattleResult.DOUBLE_KO
        elif defeated[Player.PLAYER_1]:
            self.__result = BattleResult.PLAYER_2_WIN
        elif defeated[Player.PLAYER_2]:
            self.__result = BattleResult.PLAYER_1_WIN
        # 試合後に入力や残留速度・加速度で動き続けないよう、両者を停止させる。
        if self.is_finished():
            for entity in self.__fighter_entities:
                entity.set_controllable(False)
                entity.set_velocity(Velocity(0, 0))
                entity.set_acceleration(Acceleration(0, 0))

    # ----------------------------------------------
    # コマンド判定用の関数群
    # ----------------------------------------------
    def __trim_input_history(self, input_history: list[InputHistory]) -> None:
        """入力履歴を、定数で指定した総フレーム数の範囲内へ切り詰める。

        Args:
            input_history: 古い順に並んだ圧縮済み履歴。このリストを直接更新する。
        """
        # 同じ入力の継続時間も合算し、保存上限を超えたフレーム数を求める。
        overflow = (
            sum(history.frameCount for history in input_history)
            - key.COMMAND_INPUT_HISTORY_FRAMES
        )
        while overflow > 0:
            oldest = input_history[0]
            if oldest.frameCount <= overflow:
                # 最古の履歴が丸ごと範囲外なら、要素ごと取り除く。
                overflow -= oldest.frameCount
                input_history.pop(0)
                continue
            # 最古の履歴が途中から範囲内に入る場合は、その継続時間だけ短くする。
            input_history[0] = InputHistory(
                oldest.keyInput,
                oldest.frameCount - overflow,
            )
            overflow = 0

    def __buffer_attack_input(
        self,
        player: Player,
        key_input: KeyInput,
    ) -> KeyInput:
        """攻撃ボタンの新規押下を同時押し猶予内で集め、一フレームだけ出力する。

        最初の押下から定数で指定したフレーム数を数え、後続の押下を同じ
        入力へまとめる。後続押下で期限を延長しない。押し続けは再発火しない。

        Args:
            player: 押下記録と集約時間を更新するプレイヤー。
            key_input: 向きによる左右変換を済ませた現在入力。

        Returns:
            方向などの非攻撃入力と、集約が完了した攻撃入力を合成した入力。
        """
        # 前回ビットとの差分を取り、今回新しく押された攻撃ボタンだけを検出する。
        input_bits = key_input.to_bits()
        attack_bits = input_bits & key.ATTACK_MASK
        pressed_bits = attack_bits & ~self.__previous_attack_bits[player]
        self.__previous_attack_bits[player] = attack_bits

        if pressed_bits:
            # 猶予中の追加押下はORで集め、最初の押下時だけカウントを開始する。
            self.__pending_attack_bits[player] |= pressed_bits
            if self.__attack_buffer_frames[player] == 0:
                self.__attack_buffer_frames[player] = key.ATTACK_INPUT_BUFFER_FRAMES

        # 開始フレームも一回分として数え、期限に達したフレームだけ攻撃を出力する。
        emitted_attack_bits = 0
        if self.__attack_buffer_frames[player] > 0:
            self.__attack_buffer_frames[player] -= 1
            if self.__attack_buffer_frames[player] == 0:
                emitted_attack_bits = self.__pending_attack_bits[player]
                self.__pending_attack_bits[player] = 0

        # 攻撃以外の入力は集約対象にせず、そのフレームの値をそのまま使う。
        non_attack_bits = input_bits & ~key.ATTACK_MASK
        return make_command_input(non_attack_bits | emitted_attack_bits)

    def __judge_command(self, command_dict: dict[MotionKind, tuple[KeyInput, ...]],
                        input_history: list[InputHistory]) -> tuple[
                            tuple[MotionKind, ...],
                            tuple[MotionKind, ...],
                        ]:
        """入力履歴とモーションのコマンド定義から、成立候補を列挙する。

        成立中のコマンドと、このフレームで成立したコマンドを分けて返す。
        単一入力の新規成立は、無関係なキーの変化では再発火しない。

        Args:
            command_dict: モーション名から要求入力列への対応。
                戻り値の候補順は、この辞書の反復順を保持する。
            input_history: 古い順に並んだ、空でない相対方向の入力履歴。

        Returns:
            成立中の候補列と、新規成立候補列の組。遷移の可否は決めない。
        """
        # 成立継続と新規成立を別々に記録し、ホールドと一回押しの判断を分ける。
        succeeded: list[MotionKind] = []
        triggered: list[MotionKind] = []
        current_input = input_history[-1]

        for motion_kind, command in command_dict.items():
            if not command:
                # 空の要求入力列は常時成立とし、新規成立候補には追加しない。
                succeeded.append(motion_kind)
                continue

            if len(command) == 1:
                # 単一入力は現在の押下で成立する。履歴開始時に前回不成立なら新規成立にも加える。
                required = command[0]
                if current_input.keyInput.is_pressed(required):
                    succeeded.append(motion_kind)
                    previous_input = (
                        input_history[-2].keyInput
                        if len(input_history) >= 2
                        else KeyInput()
                    )
                    if (current_input.frameCount == 1
                            and not previous_input.is_pressed(required)):
                        triggered.append(motion_kind)
                continue

            # 複数入力では、最新履歴がこのフレームに開始し、最終入力を満たすことが必要。
            if (current_input.frameCount != 1 or
                    not current_input.keyInput.is_pressed(command[-1])):
                continue

            # 古い履歴から要求列を順に照合する。間に無関係な入力があっても継続する。
            command_index = 0
            for history in input_history:
                if history.keyInput.is_pressed(command[command_index]):
                    command_index += 1
                    if command_index == len(command):
                        succeeded.append(motion_kind)
                        triggered.append(motion_kind)
                        break

        # 候補はここで一つに絞らず、現在のBehaviorが選べるようまとめて返す。
        return tuple(succeeded), tuple(triggered)

    def __status_effect_change_by_request(
        self,
        player: Player,
        request: tuple[MotionCommand, ...],
        collaborator: BattleCollaborator,
    ) -> None:
        """状態異常の適用要求を処理するために設けた、未接続の処理枠。

        Args:
            player: 状態異常の適用先プレイヤー。
            request: Behaviorが返した命令のタプル。
            collaborator: 戦闘状態の参照用データ。現在の本体では使用しない。

        Note:
            現在はcalcから呼ばれておらず、ApplyStatusEffectもこのモジュールで
            定義・importされていない。状態異常機能が完成した処理として扱わない。
        """
        # 適用先Entityを特定してから、状態異常命令だけを取り出す構成を想定する。
        entity: Entity = self.__fighter_entities[player]
        for motion_command in request:
            if isinstance(motion_command, ApplyStatusEffect):
                entity.apply_status_effect(motion_command.status_effect)

    def __param_change_by_request(
        self,
        player: Player,
        request: tuple[MotionCommand, ...],
        collaborator: BattleCollaborator,
    ) -> None:
        """Behaviorの命令列を順番に解釈し、対象の状態へ適用する。

        命令の並び順を維持するため、前の命令による変更は後の命令に影響する。
        モーション変更命令では、終了・開始フックから返る命令もこの処理で適用する。

        Args:
            player: 命令を発行したプレイヤー。通常の更新対象にもなる。
            request: 適用するMotionCommandのタプル。要求がなければ空タプル。
            collaborator: フックへ引き渡す参照用データ。命令ごとには作り直さない。

        Raises:
            TypeError: この処理が対応していない命令を受け取った場合。
        """
        # 命令自身には更新能力を持たせず、ここで可変Entityと対応づける。
        entity: Entity = self.__fighter_entities[player]
        for motion_command in request:
            if isinstance(motion_command, PlaySound):
                # 同じフレームで同じ音が要求されても、再生イベントは一度だけ作る。
                sound_key = (entity.get_state_frame_idx(), motion_command.sound_name)
                if sound_key not in self.__played_motion_sounds[player]:
                    self.__played_motion_sounds[player].add(sound_key)
                    self.__sound_events.append(SoundEvent(
                        player, entity.get_character().get_character_folder(), motion_command.sound_name,
                        entity.get_motion_kind()))
            elif isinstance(motion_command, ChangeBoxList):
                # 有効な判定集合を置き換える。攻撃判定が消えれば次の命中を許可する。
                # 固定仕様はここで値へ変換し、Entityには計算済みBoxだけを渡す。
                calculated_boxes = tuple(
                    self.__calculate_attack_box(box) if isinstance(box, AttackBoxRequest) else box
                    for box in motion_command.box_list
                )
                entity.set_box_list(calculated_boxes)
                if not any(isinstance(box, AttackBox) for box in calculated_boxes):
                    self.__hit_targets_by_attacker[player].clear()
            elif isinstance(motion_command, SetVelocity):
                # 命令の前方方向を、現在の向きに応じてワールドXへ変換する。
                velocity = motion_command.velocity
                if entity.get_side() == Side.LEFT:
                    velocity = Velocity(-velocity.x, velocity.y)
                entity.set_velocity(velocity)
            elif isinstance(motion_command, SetAcceleration):
                # 現在の実装では、主体の加速度は左右反転せず指定値を保持する。
                entity.set_acceleration(motion_command.acceleration)
            elif isinstance(motion_command, SetEnemyVelocity):
                # 敵の速度の変更
                # ヒット、ガード、空振りに応じて処理を分けるため、
                # 命令の保存だけを行う
                self.__enemy_velocity_commands[player] = motion_command
            elif isinstance(motion_command, SetEnemyAcceleration):
                # 敵の加速度の変更
                # ヒット、ガード、空振りに応じて処理を分けるため、
                # 命令の保存だけを行う
                self.__enemy_acceleration_commands[player] = motion_command
            elif isinstance(motion_command, SetFalling):
                # 落下状態を切り替え、位置更新時に加速度を積算するか制御する。
                entity.set_falling(motion_command.falling)
            elif isinstance(motion_command, SetControlable):
                # 入力による行動判断に使う操作可能状態を更新する。
                entity.set_controllable(motion_command.controllable)
            elif isinstance(motion_command, ChangeLayerIdx):
                # 描画側が参照する画像番号を変更する。画像の読み込みは行わない。
                entity.set_layer_index(motion_command.idx)
            elif isinstance(motion_command, ChangeFrameIndex):
                # フレームを戻すと音の発生位置も再訪するため、再生済み記録を消去する。
                previous_frame = entity.get_state_frame_idx()
                entity.set_state_frame_index(motion_command.idx)
                if motion_command.idx <= previous_frame:
                    self.__played_motion_sounds[player].clear()
            elif isinstance(motion_command, ChangeMotion):
                # 終了フック、状態切替、開始フックを含む通常の遷移処理へ委譲する。
                self.__change_motion(player, motion_command.motion_kind, collaborator)
            elif isinstance(motion_command, RestartMotion):
                # 同じモーションも最初からやり直せるよう、通常遷移とは分けて処理する。
                self.__restart_motion(player, collaborator)
            else:
                # 未対応命令を黙って捨てず、Behaviorと解釈側の契約不一致を知らせる。
                raise TypeError(f"Unsupported MotionCommand: {type(motion_command).__name__}")

    def __change_motion(
        self,
        player: Player,
        motion_kind: MotionKind,
        collaborator: BattleCollaborator,
    ) -> None:
        """別モーションへ遷移し、終了・開始フックの命令を適用する。

        Args:
            player: 遷移させるプレイヤー。
            motion_kind: 遷移先のモーション識別子。
            collaborator: 旧・新Behaviorへ渡す参照用データ。

        Note:
            同じモーションへの要求は何もしない。再開始にはRestartMotionを使う。
            collaboratorは遷移中に再作成せず、呼び出し元からの値を両フックへ渡す。
        """
        entity = self.__fighter_entities[player]
        # 同一モーションの継続では、判定記録やフレームをリセットしない。
        if entity.get_motion_kind() == motion_kind:
            return

        # 旧攻撃の命中記録と、旧モーションが予約した相手への反動を消去する。
        self.__hit_targets_by_attacker[player].clear()
        self.__enemy_velocity_commands[player] = None
        self.__enemy_acceleration_commands[player] = None
        # 旧モーションがまだ有効な間に終了命令を適用する。
        exit_requests = entity.get_now_motion().get_behavior().on_exit(player, collaborator)
        self.__param_change_by_request(player, exit_requests, collaborator)
        # 遷移先を設定し、フレームと効果音の再生済み記録を初期状態へ戻す。
        entity.set_state(motion_kind)
        entity.reset_state_index()
        self.__played_motion_sounds[player].clear()
        # 新モーションの初期命令を適用した後、立ち状態の省略値を補う。
        enter_requests = entity.get_now_motion().get_behavior().on_enter(player, collaborator)
        self.__param_change_by_request(player, enter_requests, collaborator)
        self.__apply_stand_motion_defaults(entity, motion_kind, enter_requests)

    def __restart_motion(
        self,
        player: Player,
        collaborator: BattleCollaborator,
    ) -> None:
        """現在のモーションを、終了・開始フックを含めて再開始する。

        Args:
            player: モーションを再開始するプレイヤー。
            collaborator: 終了・開始フックへ渡す参照用データ。
        """
        entity = self.__fighter_entities[player]
        # 同じ技の次の実行として扱うため、前回の命中記録と反動予約を取り除く。
        self.__hit_targets_by_attacker[player].clear()
        self.__enemy_velocity_commands[player] = None
        self.__enemy_acceleration_commands[player] = None
        # モーション識別子は切り替えず、終了処理後にフレームを先頭へ戻す。
        exit_requests = entity.get_now_motion().get_behavior().on_exit(player, collaborator)
        self.__param_change_by_request(player, exit_requests, collaborator)
        entity.reset_state_index()
        self.__played_motion_sounds[player].clear()
        # 再訪するフレームで音を鳴らせるよう記録を消し、開始命令を再度適用する。
        enter_requests = entity.get_now_motion().get_behavior().on_enter(player, collaborator)
        self.__param_change_by_request(player, enter_requests, collaborator)
        self.__apply_stand_motion_defaults(
            entity,
            entity.get_motion_kind(),
            enter_requests,
        )

    def __apply_stand_motion_defaults(
        self,
        entity: Entity,
        motion_kind: MotionKind,
        enter_requests: tuple[MotionCommand, ...],
    ) -> None:
        """立ちモーション開始時に、明示されなかった速度・加速度をゼロにする。

        Args:
            entity: 開始命令を適用済みのファイター。
            motion_kind: 開始したモーションの識別子。
            enter_requests: 初期値の明示指定を調べる開始命令列。
        """
        # 立ち以外では慣性や加速度を引き継げるよう、この補完を行わない。
        if motion_kind != "stand":
            return
        # Behaviorが指定した初期値は尊重し、省略された値だけを補う。
        if not any(isinstance(command, SetVelocity) for command in enter_requests):
            entity.set_velocity(Velocity(0, 0))
        if not any(isinstance(command, SetAcceleration) for command in enter_requests):
            entity.set_acceleration(Acceleration(0, 0))

    # ----------------------------------------------
    # ファイター操作用の関数群
    # ----------------------------------------------
    def __calculate_attack_box(self, request: AttackBoxRequest) -> AttackBox:
        """固定仕様から攻撃側の計算済み性能を作る。現状の攻撃側補正は等倍。

        防御・ガードなど命中相手に依存する計算は命中解決側で行う。
        """
        # 将来の攻撃側補正はこの境界に置き、Behaviorへ計算結果を保存しない。
        definition = request.attack
        return AttackBox(request.startPosition, request.endPosition, CalculatedAttack(
            power=definition.base_power,
            attack_height=definition.attack_height,
            engagement_super_meter=definition.engagement_super_meter,
            hit_stun=definition.hit_stun,
            guard_stun=definition.guard_stun,
            hit_stop=definition.hit_stop,
            combo_scaling=definition.combo_scaling,
        ))

    def __resolve_attack_hits(
        self,
        succeed_motion_kind_list: tuple[tuple[MotionKind, ...], ...],
        triggered_motion_kind_list: tuple[tuple[MotionKind, ...], ...],
    ) -> None:
        """移動後の判定領域から命中を収集し、ダメージと命中反応を適用する。

        全命中を収集してからHPを更新することで、片側を先に倒しても相打ちを
        消さない。攻撃が有効な間は同じ相手への二重命中を記録で防ぐ。

        Args:
            succeed_motion_kind_list: 反応モーションのフックへ渡す成立中候補列。
            triggered_motion_kind_list: 同じく渡す、このフレームの新規成立候補列。
        """
        # 攻撃側、被攻撃側、命中したAttackBox、ガード成否を一件の命中として保持する。
        hit_events: list[tuple[Player, Player, AttackBox, bool]] = []
        for attacker in Player:
            # 押し合いや被攻撃の領域を除き、攻撃用途の領域だけを取り出す。
            attacker_entity = self.__fighter_entities[attacker]
            attack_boxes = tuple(
                box
                for box in attacker_entity.get_box_list()
                if isinstance(box, AttackBox)
            )
            if not attack_boxes:
                # 攻撃判定が消えたら、次の攻撃で同じ相手へ再び命中できるようにする。
                self.__hit_targets_by_attacker[attacker].clear()
                continue

            for defender in Player:
                # 自分自身と、今回の攻撃ですでに命中した相手は調べない。
                if defender == attacker:
                    continue
                if defender in self.__hit_targets_by_attacker[attacker]:
                    continue
                defender_entity = self.__fighter_entities[defender]
                hurt_boxes = tuple(
                    box
                    for box in defender_entity.get_box_list()
                    if isinstance(box, HurtBox)
                )
                # 複数領域が重なっても、最初のAttackBox一つだけを命中として採用する。
                hit_attack = next(
                    (
                        attack_box
                        for attack_box in attack_boxes
                        for hurt_box in hurt_boxes
                        if boxes_overlap(
                            attacker_entity.get_position(),
                            attacker_entity.get_side(),
                            attack_box,
                            defender_entity.get_position(),
                            defender_entity.get_side(),
                            hurt_box,
                        )
                    ),
                    None,
                )
                if hit_attack is None:
                    continue
                # ガードされた命中も記録し、持続中の攻撃が毎フレーム当たることを防ぐ。
                self.__hit_targets_by_attacker[attacker].add(defender)
                guarded = self.__is_guarding(defender, hit_attack)
                hit_events.append((attacker, defender, hit_attack, guarded))

        # 命中がなければHP変更や反応モーションの処理へ進まない。
        if not hit_events:
            return

        # 先に収集した命中をすべて適用する。先にHPが0になっても相打ちを消さない。
        for attacker, defender, attack_box, guarded in hit_events:
            # 現在はガード時の削りを扱わず、通常命中だけpower分のHPを減らす。
            if not guarded:
                self.__fighter_entities[defender].decrease_hp(attack_box.attack.power)

        # 全ダメージを反映したスナップショットを、被弾反応のフックへ渡す。
        collaborator = BattleCollaborator(
            self.__make_fighter_snapshots(),
            tuple(tuple(history) for history in self.__input_history),
            succeed_motion_kind_list,
            triggered_motion_kind_list,
        )
        for attacker, defender, attack_box, guarded in hit_events:
            defender_entity = self.__fighter_entities[defender]
            # hurtの開始処理が速度を変えても、予約命令の条件判定には命中前の値を使う。
            velocity_before_hit = defender_entity.get_velocity()
            acceleration_before_hit = defender_entity.get_acceleration()
            # TODO: 上段・中段・下段に応じた専用やられ／ガードモーションへ分岐する。
            # 通常命中時だけ、キャラクターに存在するhurtモーションへ遷移する。
            if (not guarded
                    and defender_entity.get_character().has_motion("hurt")):
                self.__change_motion(defender, "hurt", collaborator)
            # モーションの開始命令を適用した後で、攻撃側が指定した反動を適用する。
            self.__apply_enemy_reaction(
                attacker,
                defender,
                guarded,
                velocity_before_hit,
                acceleration_before_hit,
            )

    def __is_guarding(self, defender: Player, attack_box: AttackBox) -> bool:
        """後方入力と攻撃属性に対する姿勢の相性から、ガード成否を返す。

        Args:
            defender: 防御側のプレイヤー。
            attack_box: 接触した攻撃領域。攻撃属性の判定に使用する。

        Returns:
            最新入力が後方を含み、立ち・しゃがみ姿勢が属性に対応すればTrue。
            現在の処理は操作可能状態や硬直によるガード制限を判定しない。
        """
        # 履歴がない場合はガード入力を観測できないため、不成立とする。
        history = self.__input_history[defender]
        if not history:
            return False
        # 入力は相対方向へ変換済みなので、LEFTは左右の向きによらず後方を表す。
        current_input = history[-1].keyInput
        if not current_input.LEFT:
            return False
        # 後方入力があれば、DOWNの有無で姿勢を選び、上段・中段・下段との相性を調べる。
        return attack_box.attack.can_be_guarded(crouching=current_input.DOWN)

    def __apply_enemy_reaction(
        self,
        attacker: Player,
        defender: Player,
        guarded: bool,
        velocity_before_hit: Velocity,
        acceleration_before_hit: Acceleration,
    ) -> None:
        """攻撃側が予約した相手の速度・加速度要求を、命中結果に応じて適用する。

        条件付き要求は命中前の値がゼロのときだけ適用する。適用条件を満たさない
        予約要求がある場合は、反応モーションによる変更を命中前の値へ戻す。

        Args:
            attacker: 反動要求を予約した攻撃側プレイヤー。
            defender: 反動を受ける被攻撃側プレイヤー。
            guarded: ガードされた命中ならTrue。
            velocity_before_hit: 反応モーションの開始処理より前の速度。
            acceleration_before_hit: 同じ時点の加速度。
        """
        # 予約値の正のXを攻撃側の前方とし、ワールド座標へ変換する符号を決める。
        attacker_entity = self.__fighter_entities[attacker]
        defender_entity = self.__fighter_entities[defender]
        direction = 1 if attacker_entity.get_side() == Side.RIGHT else -1

        # 速度の予約がある場合だけ、無条件指定または命中前速度ゼロの条件を確認する。
        velocity_command = self.__enemy_velocity_commands[attacker]
        if (velocity_command is not None
                and (velocity_command.is_unconditional
                     or velocity_before_hit == Velocity(0, 0))):
            # ガードと通常命中で別の反動値を選び、左右方向を変換して適用する。
            velocity = (
                velocity_command.velocity_guard
                if guarded
                else velocity_command.velocity_hit
            )
            defender_entity.set_velocity(
                Velocity(direction * velocity.x, velocity.y)
            )
            if velocity.y != 0:
                # 上下の反動がある場合は、以後の移動で加速度が働く落下状態にする。
                defender_entity.set_falling(True)
        elif velocity_command is not None:
            # 条件付き要求が却下された場合、命中前の慣性を維持する。
            defender_entity.set_velocity(velocity_before_hit)

        # 加速度も速度とは独立して、命中前の値と予約条件で適用可否を決める。
        acceleration_command = self.__enemy_acceleration_commands[attacker]
        if (acceleration_command is not None
                and (acceleration_command.is_unconditional
                     or acceleration_before_hit == Acceleration(0, 0))):
            acceleration = (
                acceleration_command.acceleration_guard
                if guarded
                else acceleration_command.acceleration_hit
            )
            defender_entity.set_acceleration(
                Acceleration(direction * acceleration.x, acceleration.y)
            )
            if acceleration.y != 0:
                # Y加速度による空中の反動を、以後の位置更新で積算できるようにする。
                defender_entity.set_falling(True)
        elif acceleration_command is not None:
            # 加速度を置き換えられない場合も、反応モーションより前の値へ戻す。
            defender_entity.set_acceleration(acceleration_before_hit)

    def __update_facing_sides(self) -> None:
        """二体の位置から向きを決め、落下状態でないファイターだけに反映する。

        空中で相手を飛び越えても、その場では向きを変えず着地後に更新する。
        X座標が同じ場合は現在の向きを維持する。
        """
        # 両者の位置から候補を同時に求め、片側の更新順に依存しないようにする。
        sides = determine_facing_sides(
            tuple(entity.get_position() for entity in self.__fighter_entities),
            tuple(entity.get_side() for entity in self.__fighter_entities),
        )
        for player in Player:
            # 現在の落下フラグを基準に、地上のファイターへだけ向きを反映する。
            if self.__fighter_entities[player].is_falling() is False:
                self.__fighter_entities[player].set_side(sides[player])

    def __make_fighter_snapshots(
        self,
    ) -> tuple[EntitySnapshot, EntitySnapshot]:
        """
        Playerの添字順を保った固定二体のスナップショットを返す。

        Returns:
            各キャラクターエンティティのスナップショット
        """
        # 常に1P、2Pの固定順に複製し、Playerを添字として参照できる契約を保つ。
        return (
            self.__fighter_entities[Player.PLAYER_1].make_snapshot(),
            self.__fighter_entities[Player.PLAYER_2].make_snapshot(),
        )

    def __fix_position_over(self, position: Position, collision: CollisionBox) -> Position:
        """移動候補をステージの左右端、上端、床の範囲へ補正する。

        左右は押し合い判定の端を基準にし、上下はエンティティ原点を基準にする。
        相対Boxはこの処理では左右反転しない。入力Positionは直接書き換えない。

        Args:
            position: 速度を加算した後の移動候補位置。
            collision: 壁との距離を測る押し合い判定領域。

        Returns:
            範囲内に補正した位置。補正不要なら入力のPositionをそのまま返す。
        """
        # 床のYは、ステージ全体の高さから床部分の高さを引いて求める。
        floor_height = self.__stage.get_height() - self.__stage.get_floor_height()
        new_position = position
        # 判定領域の左右端がステージ外へ出た分だけ、原点のXを戻す。
        collision_left = position.x + collision.get_start_position().x
        collision_right = position.x + collision.get_end_position().x
        if collision_left < 0:
            new_position = Position(
                -collision.get_start_position().x,
                new_position.y,
            )
        if collision_right > self.__stage.get_width():
            new_position = Position(
                self.__stage.get_width() - collision.get_end_position().x,
                new_position.y,
            )
        # Yは原点が上端または床を越えないように収め、着地処理へ渡す。
        if position.y < 0:
            new_position = Position(new_position.x, 0)
        if position.y > floor_height:
            new_position = Position(new_position.x, floor_height)
        return new_position
