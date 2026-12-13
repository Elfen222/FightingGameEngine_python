# 対戦処理のクラス図

確認日: 2026-11-01。現行ソースの `BattleLogic` を中心に記載する。
全画面・エディタを含む全クラスの網羅図ではなく、主要な属性・メソッドを抜粋している。
実線矢印は参照、黒菱形は所有、破線矢印は生成・利用、白三角は継承を表す。

namespaceは `src/` 配下のディレクトリに対応する。`data_runtime` は `data/runtime/`、`data_types` は `data/types/` を表す。

## 対戦の制御と状態の受け渡し

```mermaid
classDiagram
    direction TB
    namespace state {
        class AbstractState {
            <<abstract>>
        }
        class BattleState {
            +initialize(request)
            +handle_events(events)
            +update(dt)
            +draw()
            +on_exit()
        }
    }
    namespace logic {
        class BattleLogic {
            -Entity[2] __fighter_entities
            -Stage __stage
            -BattleResult __result
            +calc(key_inputs) BattleCollaborator
            +drain_sound_events() tuple
            +is_finished() bool
            -__param_change_by_request()
            -__change_motion()
            -__resolve_attack_hits()
            -__apply_enemy_reaction()
            -__make_fighter_snapshots()
        }
    }
    namespace data_runtime {
        class Entity {
            -Character __character
            -Position __position
            -Velocity __velocity
            -Acceleration __acceleration
            -int __current_hp
            -MotionKind __motion_kind
            +set_state(motion_kind)
            +decrease_hp(damage)
            +get_now_motion() Motion
            +make_snapshot() EntitySnapshot
        }
        class EntitySnapshot {
            <<frozen dataclass>>
            +str character_name
            +int current_hp
            +Position position
            +Velocity velocity
            +MotionKind motion_kind
            +int state_frame_idx
            +tuple now_box_list
            +tuple status_effects
        }
    }
    namespace collaborator {
        class BattleCollaborator {
            <<frozen dataclass>>
            +tuple entity_snapshots
            +tuple input_history
            +tuple succeed_motion_kind
            +tuple triggered_motion_kind
            +BattleResult result
        }
    }
    namespace view {
        class AbstractView {
            <<abstract>>
        }
        class BattleView {
            +update(dt, collaborator)
            +draw()
        }
        class BattleAudio {
            +play(events)
            +stop()
        }
    }
    namespace defs {
        class SoundEvent {
            <<frozen dataclass>>
            +Player player
            +str character_name
            +str sound_name
            +str motion_kind
        }
        class Stage {
            +get_width()
            +get_floor_height()
            +get_initial_position(player)
            +get_max_character_distance()
        }
    }
    AbstractState <|-- BattleState
    AbstractView <|-- BattleView
    BattleState *-- BattleLogic
    BattleState *-- BattleView
    BattleState *-- BattleAudio
    BattleState --> Stage
    BattleLogic *-- "2" Entity : 所有・更新
    BattleLogic --> Stage : 移動範囲を参照
    BattleLogic ..> BattleCollaborator : 生成して返す
    BattleLogic ..> SoundEvent : 生成・蓄積
    Entity ..> EntitySnapshot : 生成
    BattleCollaborator --> "2" EntitySnapshot : 保持
    BattleView --> BattleCollaborator : 保持・参照
    BattleView --> Stage
    BattleAudio ..> SoundEvent : 再生要求
```

## モーションの判断・命令・判定領域

```mermaid
classDiagram
    direction TB
    namespace logic {
        class BattleLogic
    }
    namespace data_runtime {
        class Entity
        class EntitySnapshot
    }
    namespace collaborator {
        class BattleCollaborator
    }
    namespace defs {
        class Character {
            -dict __motion_dict
            -dict __command_dict
            +get_motion(motion_kind) Motion
            +get_command_dict() dict
        }
        class Motion {
            -int __frame_length
            +MotionBehavior behavior
            +get_behavior()
            +get_frame_length() int
        }
        class MotionBehavior {
            <<abstract>>
            +on_enter(player, collaborator) tuple
            +on_frame_update(player, collaborator) tuple
            +on_transition(player, collaborator) tuple
            +on_exit(player, collaborator) tuple
        }
        class TimelineBehavior {
            +MotionBehavior behavior
            +MotionTimeline timeline
        }
        class MotionTimeline {
            +dict events
            +set sound_frames
            +merge(frame, commands)
        }
        class MotionCommand
        class SetVelocity
        class SetAcceleration
        class SetEnemyVelocity
        class SetEnemyAcceleration
        class SetFalling
        class SetControlable
        class ChangeMotion
        class RestartMotion
        class ChangeLayerIdx
        class ChangeFrameIndex
        class ChangeBoxList
        class PlaySound
        class AddVelocity
        class AttackBoxRequest {
            +AttackDefinition attack
        }
        class AttackDefinition {
            +int base_power
            +AttackHeight attack_height
            +int damage
            +int hit_stun
            +int guard_stun
            +int hit_stop
            +float combo_scaling
            +can_be_guarded(crouching) bool
        }
    }
    namespace data_types {
        class CalculatedAttack {
            +int power
            +AttackHeight attack_height
            +can_be_guarded(crouching) bool
        }
        class AbstractBox {
            <<abstract>>
            +Position startPosition
            +Position endPosition
            +get_kind() BoxKind
        }
        class CollisionBox
        class HurtBox
        class AttackBox {
            +CalculatedAttack attack
        }
    }
    Entity --> Character : 共有定義を参照
    Character *-- "*" Motion
    Motion --> MotionBehavior : フックを提供
    MotionBehavior <|-- TimelineBehavior
    TimelineBehavior --> MotionBehavior : 元の振る舞いへ委譲
    TimelineBehavior --> MotionTimeline
    MotionTimeline --> "*" MotionCommand : イベントを保持
    BattleLogic ..> MotionBehavior : フックを呼び出す
    MotionBehavior ..> BattleCollaborator : 状態・入力を参照
    MotionBehavior ..> MotionCommand : 返す
    BattleLogic ..> MotionCommand : 解釈・適用
    MotionCommand <|-- SetVelocity
    MotionCommand <|-- SetAcceleration
    MotionCommand <|-- SetEnemyVelocity
    MotionCommand <|-- SetEnemyAcceleration
    MotionCommand <|-- SetFalling
    MotionCommand <|-- SetControlable
    MotionCommand <|-- ChangeMotion
    MotionCommand <|-- RestartMotion
    MotionCommand <|-- ChangeLayerIdx
    MotionCommand <|-- ChangeFrameIndex
    MotionCommand <|-- ChangeBoxList
    MotionCommand <|-- PlaySound
    MotionCommand <|-- AddVelocity
    Entity --> "*" AbstractBox : 有効な判定領域
    EntitySnapshot --> "*" AbstractBox : 判定領域を参照
    ChangeBoxList --> "*" AbstractBox
    BattleLogic ..> AbstractBox : 接触判定
    AbstractBox <|-- CollisionBox
    AbstractBox <|-- HurtBox
    AbstractBox <|-- AttackBox
    AttackBox --> CalculatedAttack
    AbstractBox <|-- AttackBoxRequest
    AttackBoxRequest --> AttackDefinition
    MotionBehavior --> AttackDefinition : 固定仕様を保持
    ChangeBoxList --> AttackBoxRequest : 未計算の要求
    BattleLogic ..> AttackBoxRequest : 受け取る
    BattleLogic ..> CalculatedAttack : 等倍で計算して生成
```

`Motion.behavior` は動的に生成される。図は `MotionBehavior` の契約を表し、
実行時の型強制を表すものではない。`timeline.json` がある場合は
`TimelineBehavior` が元のBehaviorを包む。
`AddVelocity` は定義されているが、現行の `BattleLogic` では適用されない。

## アーキテクチャの所見

### 維持したい境界

- `BattleState` が入力・進行・描画・音声を接続し、`BattleLogic` は描画や音声再生を直接行わない。
- `BattleLogic` が可変な `Entity` を所有し、BehaviorとViewへはスナップショットを渡す。
- Behaviorはキャラクター固有の判断を行い、命令を返す。命中・ガードの結果と相手への影響は `BattleLogic` が確定する。
- 音声は `SoundEvent` として通知するため、ゲーム進行と再生処理を分けられている。

### 気になる点と改善の順序

1. **`defs` が仕様定義と読み込み・実行契約を兼ねている。**
   `Character` と `Stage` はコンストラクタでJSONを読み、`Motion` はBehaviorを動的importする。
   また `MotionBehavior → BattleCollaborator → EntitySnapshot → data.types.box` という参照があり、
   `defs` を独立した不変仕様層とする `ARCHITECTURE.md` の方針とはずれている。
   まずローダと定義の生成を分け、次にBehavior/Commandの契約の置き場所を整理するのが自然。
   現行のimportが直ちに循環エラーになるという意味ではない。
2. **`BattleLogic` に処理が集中している。**
   入力履歴・コマンド成立・命令適用・移動補正・命中・勝敗を担当する。
   進行順序を一か所で管理することには意味があり、行数だけで分割する必要はない。
   分離するなら、入力履歴から成立コマンドを求める処理など、入出力を限定できる部分から始める。
   相手への状態変更の確定責任は引き続き戦闘進行側に置く。
3. **命令の定義と適用に未接続部分がある。**
   `AddVelocity` の未対応に加え、状態異常用の非公開メソッドは未定義の
   `ApplyStatusEffect` と未実装の `Entity.apply_status_effect()` を参照し、`calc()` からも呼ばれていない。
   命令を追加するときは、適用処理まで接続できたものと構想段階のものを区別したい。
4. **設計文書と現行コードに差がある。**
   `DESIGN.md` は命中・ガードを未接続と記載し、旧フック名も残っている。
   現在は命中・ガード処理と `on_transition` / `on_frame_update` が存在する。
   本図は現行コードを基準とし、既存文書の記載をそのまま実装状況とはみなさない。

現段階では全面的な再設計より、命令の未接続部分の整理と、ローダ・定義の責務分離を優先したい。
キャラクター固有の行動判断をBehaviorに残す構造は維持する。

## Boxの配置方針

`data/types/box.py` は矩形と用途別の判定データを格納する入れ物である。
CharacterやMotionに固定された定義ではなく、生成してEntityへ設定する値として扱う。
スナップショットとの共有を保つため不変性は維持し、変更時は新しいBoxへ置き換える。
`AttackDefinition` はBehaviorが保持する基本威力などの固定仕様である。
`AttackBoxRequest` を含む `ChangeBoxList` を受けた `BattleLogic` が、
`CalculatedAttack` を作って `AttackBox` に設定する。`data.types → defs` の依存はない。
攻撃側補正は現状等倍であり、防御側に依存するHP減少量は命中時に確定する。
タイムラインは同じ生成要求を保持し、既存JSONの `power` を基本威力として読み書きする。
