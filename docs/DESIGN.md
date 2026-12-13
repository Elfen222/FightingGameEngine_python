# FightingGameEngine 現行設計書

- 対象版: 開発中スナップショット
- 更新日: 2026-08-23
- 実装言語/基盤: Python 3 / Pygame 2

## 1. 文書の目的

本書は、現在の実装から読み取れる責務、データフロー、モーション実行モデルを記録する。完成後の理想仕様ではなく、「現在動いている境界」と「まだ接続されていない構想」を分けて示す。

格闘ゲームにおけるモーションは、単なる画像再生ではない。行動を選んだ主体が、その結果と不自由を引き受ける時間単位である。そのため、入力判定、遷移の可否、行動の結果を分離し、キャラクター固有の思想を `behavior.py` に残す。

## 2. システム境界

現行版はローカルで実行する2D格闘ゲームのプロトタイプである。起動後は `BattleState` を直接開始し、60 FPSを目安に入力取得、ロジック更新、描画を繰り返す。

現在の主な対象範囲は次の通り。

- 2プレイヤー分の `Entity` 生成
- キー入力と最大20件の入力履歴
- モーションコマンド判定
- モーション固有の振る舞いと遷移
- 位置、速度、レイヤ、操作可否、判定領域の更新
- ステージとキャラクターの描画
- 画面ステートのスタック管理

攻撃命中、ガード、ヒットストップ、コンボ補正、ラウンド進行は実行系に未接続である。

## 3. 全体構成

```text
main.py
  └─ StateManager
       └─ BattleState
            ├─ KeyInput
            ├─ BattleLogic
            │    ├─ Entity (runtime state)
            │    ├─ Character / Motion (definitions)
            │    └─ MotionBehavior -> MotionCommand
            └─ BattleView
                 └─ AnimationCache / Layer / Pygame Surface
```

### 3.1 ディレクトリ責務

| 場所 | 現在の責務 |
| --- | --- |
| `constants/` | キー、プレイヤー、向き、判定種別、登録済みキャラクター/ステージ |
| `data/types/` | `Position`、`Velocity`、`Vec2`、`InputHistory`、判定領域のBoxなどの値型 |
| `defs/` | `Character`、`Motion`、攻撃仕様、Behavior/Commandの契約 |
| `data/runtime/` | 実行中に変化する `Entity` の状態 |
| `logic/` | 入力履歴、コマンド成立、Behavior実行、Command適用、移動範囲補正 |
| `collaborator/` | LogicからBehavior/Viewへ渡すスナップショット形式の共有情報 |
| `state/` | 画面単位のライフサイクルと遷移 |
| `view/` | 実行時状態の読み取りとPygame描画 |
| `assets/` | JSON/GIFなどの実データ、アニメーションローダ、モーション固有Behavior |

## 4. 起動とフレーム更新

### 4.1 起動

1. `main.py` がPygameとウィンドウを初期化する。
2. 登録済みステージとキャラクター名を `BattleState` へ渡す。
3. `BattleState` が `KeyInput`、`BattleLogic`、`BattleView` を生成する。
4. `BattleLogic` が2体の `Entity` を生成し、初期モーション `stand` の `on_enter` を呼ぶ。

### 4.2 1フレームの順序

```text
Pygame入力
  -> BattleState.handle_events
  -> BattleLogic.calc
       1. 入力履歴を追加/継続フレーム数を更新
       2. 成立コマンド一覧を作成
       3. 現在Behavior.on_loopで遷移要求を問い合わせ
       4. 現在Behavior.on_updateでフレーム依存要求を問い合わせ
       5. MotionCommandをEntityへ適用
       6. モーションフレームを進める
       7. 速度を位置に加算し、ステージ内へ補正
  -> BattleCollaborator
  -> BattleView.update / draw
```

`dt` はViewへ渡されるが、現在のLogicはフレーム固定で動き、秒単位の時間積分には使用しない。

## 5. キャラクターとモーション

### 5.1 静的定義

`assets/characters/<character>/config.json` は次の静的情報だけを持つ。

```json
{
  "max_hp": 100,
  "motion": {
    "stand": {
      "frame_length": 48,
      "command": [],
      "holdable": true,
      "is_loop": true
    }
  }
}
```

- `frame_length`: Logic上のモーション長
- `command`: そのモーションを成立させる入力列
- `holdable`: 単一入力を押し続けたときに成立を継続するか
- `is_loop`: アニメーションをループする意図を表す定義値

JSONを読む `Character` は、各モーションの `Motion` を生成する。`Motion` は次の命名規約でBehaviorを動的インポートする。

```text
assets.characters.<character>.motions.<motion>.behavior
```

対応するモーションディレクトリ、`behavior.py`、`create_behavior()` のいずれかが欠けると、キャラクター定義のロードに失敗する。

### 5.2 実行時状態

`Entity` は、同じ `Character` 定義を参照しつつ、次の可変状態を個別に持つ。

- 位置と速度
- 現在モーションとそのフレーム番号
- 描画レイヤ番号
- 判定領域一覧
- HPとスーパーメーター
- 操作可否、プレイヤー番号、向き

モーションフレームは `0 .. frame_length - 1` で循環する。非ループモーションを終了させる責務は、現状ではBehaviorにある。例えば攻撃の最終フレームで `ChangeMotion("stand")` を返す。

## 6. MotionBehavior設計

### 6.1 責務

`behavior.py` は、モーション固有の時間変化と遷移規則を定義する。JSONの汎用トリガー表現は現行系では使用しない。

| メソッド | 呼び出し時機 | 主な用途 |
| --- | --- | --- |
| `on_enter` | モーション開始時に1回 | 初期速度、初期レイヤ、操作可否、判定領域の設定 |
| `on_loop` | 毎Logicフレーム、`on_update`より前 | 成立コマンドと現在モーションによる遷移判定 |
| `on_update` | 毎Logicフレーム | 特定フレームでの速度、レイヤ、判定、終了遷移の変更 |
| `on_exit` | 別モーションへ移る直前に1回 | 必要な後始末。現在のBehaviorは原則空 |

Behaviorは `Entity` を直接書き換えず、読み取り用の `BattleCollaborator` を参照し、`tuple[MotionCommand, ...]` を返す。これにより、「どう振る舞うか」と「実行時状態をどう変更するか」を分ける。

### 6.2 MotionCommand

| Command | 効果 | 現在の適用状況 |
| --- | --- | --- |
| `SetVelocity` | 速度を置換 | 実装済み |
| `SetControlable` | 操作可否を設定 | 実装済み。クラス名は現状の綴りを記載 |
| `ChangeMotion` | 別モーションへ遷移 | 実装済み |
| `ChangeLayerIdx` | 描画フレーム番号を変更 | 実装済み |
| `ChangeBoxList` | 判定領域一覧を置換 | 実装済み |
| `AddVelocity` | 速度を加算 | 型のみ定義、Logic未対応 |

`ChangeMotion` 適用時の順序は次の通り。

```text
旧Behavior.on_exit
  -> Entity.motion_kind変更
  -> Entity.state_frame_idx = 0
  -> 新Behavior.on_enter
```

同一モーションへの `ChangeMotion` は無視され、enter/exitは発生しない。

## 7. 入力とコマンド判定

`KeyInput` はボタンごとの真偽値を持つ。上下または左右が同時に押された場合は、対応する両方向を無効にする。

`BattleLogic` は入力状態が変化したときに `InputHistory` を追加し、同じ状態が続く間は `frameCount` を最大99まで増やす。履歴は最大20件を保持する。

コマンド成立規則は次の通り。

- 空コマンドは直接成立候補に入れない。他が成立しない場合は `stand` を返す。
- 単一入力のholdableモーションは、押下中は継続して成立する。
- 単一入力の非holdableモーションは、入力状態が変化した最初の1フレームだけ成立する。
- 複数入力は履歴内で定義順に現れ、最後の入力が新しい場合に成立する。
- 成立一覧の並びは `config.json` のモーション定義順である。Behaviorは必要な遷移先だけを受理する。

現在は2体のEntityに同じ `KeyInput` と入力履歴を使用する。2P用の独立入力系は未実装である。

## 8. 表示設計

`BattleView` は `BattleCollaborator` 内のEntityを読み取って描画する。

1. ステージサイズのワールドSurfaceを生成する。
2. `AnimationCache` からステージレイヤを取得して合成する。
3. `Entity.motion_kind` と `layer_idx` でキャラクター画像を選ぶ。
4. Entity座標を画像の底面中央として描画する。
5. 判定領域をデバッグ描画する。
6. カメラ範囲を640 x 400へ拡大し、UIと入力履歴を重ねる。

GIFの実体は `defs/` に保持せず、`AnimationCache` がキャラクター名とモーション名の組をキーにキャッシュする。

## 9. 主要な不変条件

- すべてのキャラクターは `stand` モーションを持つ。
- JSONに定義した全モーションに対応する `behavior.py` と `create_behavior()` が存在する。
- Behaviorは共有情報を書き換えず、状態変更を `MotionCommand` で要求する。
- `Entity` のモーション名は、所有する `Character` に定義済みである。
- 描画前のEntityは少なくとも1つの `CollisionBox` を持つ。
- `layer_idx` は対応するGIFのフレーム範囲内である。
- モーションのフレーム番号は常に `0 <= index < frame_length` を満たす。

## 10. 現状の制約と技術的負債

### 実行系に影響するもの

- `main.py` は1ループ内で `pygame.event.get()` を2回呼ぶ。最初の呼び出しでキューが消費されるため、`StateManager.handle_events()` には通常空の列が渡る。現在の `BattleState` は `pygame.key.get_pressed()` を別途読むためキー状態は取得できるが、イベント依存の画面で問題になる。
- 2Pも1Pと同じ入力を使う。また初期位置を明示設定するのは1Pだけである。
- `is_loop` はロードされるが、Logicのフレーム進行判定には使用されていない。
- `AddVelocity` を返すと `BattleLogic` は `TypeError` にする。
- `BattleCollaborator` 自体は `frozen=True` だが、内部の `Entity` は可変である。完全な読み取り専用スナップショットではない。
- カメラの追従対象は1Pのみで、ビューポート補正は特定サイズのステージを暗黙に想定している。

### 未接続または不整合の型

- `Frame` はスケルトンで、モーション実行に使用されない。
- `Condition` は実行系に接続されていない。さらに現在存在しない `data.types.motion_kind` をインポートするため、単独でもロードできない。
- `AttackDefinition` と `AttackBox` は定義済みだが、命中解決は未実装である。
- `Motion.get_now_layer_index()` は存在しない `__trigger_controller` を参照する残存メソッドである。現行Viewはこれを使わず `Entity.layer_idx` を読む。
- `Character.get_now_box_list()` / `get_now_oshiai_box()` は、現在の `Motion` に存在しないメソッドを呼ぶ残存APIである。

### 運用上の制約

- 自動テスト基盤はまだない。
- 動的インポートの失敗やJSONスキーマを起動前に検証する仕組みはない。
- 実行時ログに `icecream.ic` が多く、通常実行でも標準エラー出力が増える。
- キャラクターとステージは `constants/*_list.py` のインポート時に生成される。設定ファイルの読み込み位置は現在の作業ディレクトリ `src/` を暗黙に要求する。

## 11. 変更時の判断基準

### モーション追加

1. `config.json` に静的メタデータを追加する。
2. `motions/<motion>/animation.gif` を配置する。描画しないモーションでも、現行Viewで選択されるなら必要である。
3. `motions/<motion>/behavior.py` に `MotionBehavior` 実装と `create_behavior()` を用意する。
4. `on_enter` で、そのモーションが必要とする初期状態を明示する。前モーションから偶然継承してよい状態と、初期化必須の状態を意識的に分ける。
5. `on_loop` にキャンセル可能先、`on_update` にフレーム固有変化と自然終了を定義する。
6. レイヤ番号、フレーム範囲、遷移先名の整合性を手動確認する。

### 責務の境界

- キャラクター固有の「どの行動からどこへ移れるか」はBehaviorに置く。
- 全キャラクター共通のCommand適用順序とEntity更新はLogicに置く。
- 実行中に変わる値は `data/runtime/`、不変の仕様値は `defs/` に置く。
- Pygame SurfaceやGIFフレームは `assets/` / `view/` に留める。
- LogicはViewに依存させない。

## 12. 優先度の高い次の設計課題

1. `BattleCollaborator.entity_list` を読み取り専用のEntity View/Readerに置き換え、Behaviorからの直接変更を型レベルで防ぐ。
2. コマンド判定を `BattleLogic` から分離し、入力猶予、方向の保持/離し、同時押し、優先度を明示的な仕様にする。
3. モーション時間の「Logicフレーム」と「表示フレーム」を分けたまま、`is_loop` と終了規則の契約を確定する。
4. 攻撃/被攻撃判定、命中解決、ヒットストップを、Behaviorに直接対戦相手を書き換えさせないCommand/Eventとして設計する。
5. JSONスキーマとBehaviorの動的ロードを起動前に検証するテストを用意する。
6. 1P/2P別の入力、初期配置、向き、押し合いを対戦ルールとして明文化する。

これらは、「技を増やす」ためだけの拡張ではない。入力の決断、拘束時間、回復、相手との距離という、格闘ゲームの認識と責任の構造を壊さないための基盤である。

## 攻撃データの境界更新（2026-11-01）

Behaviorは不変の `AttackDefinition` に基本威力を保持し、矩形とともに
`AttackBoxRequest` として `ChangeBoxList` で要求する。
`BattleLogic` が攻撃側の性能を計算し、`CalculatedAttack` を保持する実行時の
`AttackBox` に変換してEntityへ設定する。基本型から定義層への依存は解消した。
現行の攻撃側補正は等倍。詳細は [COMBAT.md](COMBAT.md) と
[CLASS_DIAGRAM.md](CLASS_DIAGRAM.md) を参照。
