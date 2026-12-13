#!/usr/bin/env python3
"""Mouse-driven editor for the current character asset layout."""
import argparse
import copy
from pathlib import Path
import shutil
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

# The engine definitions are authoritative (the old tool/defs is not used).
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from PIL import Image, ImageTk
from editor_model import CharacterDocument
from defs.motion_timeline import box_from_data, MotionTimeline
from assets.sound_presets import list_sound_presets, resolve_sound
from defs.sound_event import SoundEvent
from constants.player import Player
from view.battle_audio import BattleAudio

ASSETS = ROOT / "src/assets/characters"
KINDS = {"collision": ("押し合い", "#d97706"), "hurt": ("やられ", "#0284c7"),
         "attack": ("攻撃", "#e11d48")}


class CharacterEditor:
    def __init__(self, master, config=None):
        self.master = master
        self.document = None
        self.motion = None
        self.frame = 0
        self.selected = None
        self.clipboard = None
        self.drag = None
        self.play_job = None
        self.photo = None
        self.audio = None
        self.sound_presets = {}
        self.sound_choice = tk.StringVar()
        self.sound_enabled = tk.BooleanVar(value=True)
        #: 描画とマウス座標の両方に使う、初期位置からの変位。
        self.preview_position = (0, 0)
        self.pan = [0, 0]
        self.zoom = tk.DoubleVar(value=3)
        self.snap = tk.IntVar(value=1)
        self.tool = tk.StringVar(value="select")
        self.light_background = tk.BooleanVar(value=True)
        self.frame_var = tk.IntVar(value=0)
        self.status = tk.StringVar(value="キャラクターのconfig.jsonを開いてください")
        self.master.title("キャラクター工房")
        self.master.geometry("1320x850")
        self.master.minsize(1080, 720)
        self.build_ui()
        self.master.protocol("WM_DELETE_WINDOW", self.close)
        self.master.bind("<Control-s>", lambda event: self.save())
        self.master.bind("<Control-z>", lambda event: self.undo())
        self.master.bind("<Control-y>", lambda event: self.undo(True))
        if config:
            self.open_path(config)

    def button(self, parent, text, command, **kwargs):
        widget = ttk.Button(parent, text=text, command=command)
        widget.pack(side="left", padx=3, **kwargs)
        return widget

    def build_ui(self):
        toolbar = ttk.Frame(self.master, padding=8)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="キャラクター工房", font=("sans-serif", 17, "bold")).pack(side="left", padx=(0, 20))
        self.button(toolbar, "開く", self.open_dialog)
        self.button(toolbar, "複製して新規作成", self.clone_character)
        self.button(toolbar, "保存  Ctrl+S", self.save)
        self.button(toolbar, "戻す", self.undo)
        self.button(toolbar, "やり直す", lambda: self.undo(True))
        self.title_label = ttk.Label(toolbar, text="")
        self.title_label.pack(side="right")
        ttk.Label(self.master, textvariable=self.status, padding=8, relief="sunken", anchor="w").pack(side="bottom", fill="x")
        split = ttk.Panedwindow(self.master, orient="horizontal")
        split.pack(fill="both", expand=True, padx=8)
        left = ttk.Frame(split, padding=6, width=230)
        middle = ttk.Frame(split, padding=6)
        right_outer = ttk.Frame(split, width=300)
        inspector = tk.Canvas(right_outer, width=290, highlightthickness=0)
        self.inspector = inspector
        scrollbar = ttk.Scrollbar(right_outer, orient="vertical", command=inspector.yview)
        scrollbar.pack(side="right", fill="y")
        inspector.pack(side="left", fill="both", expand=True)
        inspector.configure(yscrollcommand=scrollbar.set)
        right = ttk.Frame(inspector, padding=6)
        inspector_window = inspector.create_window((0, 0), window=right, anchor="nw")
        right.bind("<Configure>", lambda event: inspector.configure(scrollregion=inspector.bbox("all")))
        inspector.bind("<Configure>", lambda event: inspector.itemconfigure(inspector_window, width=event.width))
        split.add(left, weight=0)
        split.add(middle, weight=1)
        split.add(right_outer, weight=0)
        ttk.Label(left, text="モーション", font=("sans-serif", 12, "bold")).pack(anchor="w")
        self.motion_list = tk.Listbox(left, exportselection=False, width=25, height=13)
        self.motion_list.pack(fill="both", expand=True, pady=6)
        self.motion_list.bind("<<ListboxSelect>>", self.choose_motion)
        order = ttk.Frame(left)
        order.pack(fill="x")
        self.button(order, "↑ 優先", lambda: self.reorder(-1))
        self.button(order, "↓ 優先", lambda: self.reorder(1))
        ttk.Button(left, text="モーションを複製", command=self.clone_motion).pack(fill="x", pady=4)
        ttk.Label(left, text="上ほどコマンド判定を優先", foreground="#666666").pack(anchor="w", pady=4)
        self.fields = {}
        for key, label in (("hp", "最大HP"), ("length", "ゲームのフレーム数"), ("command", "コマンド（カンマ区切り）")):
            ttk.Label(left, text=label).pack(anchor="w", pady=(8, 0))
            self.fields[key] = tk.StringVar()
            ttk.Entry(left, textvariable=self.fields[key], width=24).pack(fill="x")
        ttk.Button(left, text="基本情報を適用", command=self.apply_metadata).pack(fill="x", pady=8)
        ttk.Button(left, text="GIFを差し替え", command=self.import_gif).pack(fill="x", pady=4)
        ttk.Label(left, text="入力例: crouch, right, low_punch\n新規作成は既存キャラを複製します。\n技の遷移・移動はbehavior.pyで設定。",
                  wraplength=225, foreground="#666666").pack(anchor="w", pady=8)
        modes = ttk.Frame(middle)
        modes.pack(fill="x")
        for value, label in (("select", "選択 / 移動"), ("collision", "＋押し合い"), ("hurt", "＋やられ"), ("attack", "＋攻撃")):
            ttk.Radiobutton(modes, text=label, value=value, variable=self.tool).pack(side="left", padx=3)
        options = ttk.Frame(middle)
        options.pack(fill="x", pady=6)
        ttk.Label(options, text="拡大").pack(side="left")
        ttk.Spinbox(options, from_=0.5, to=10, increment=0.5, width=5, textvariable=self.zoom,
                    command=self.draw).pack(side="left", padx=3)
        ttk.Label(options, text="吸着(px)").pack(side="left", padx=(10, 0))
        ttk.Spinbox(options, from_=1, to=32, width=4, textvariable=self.snap).pack(side="left", padx=3)
        self.button(options, "表示を中央へ", self.reset_view)
        ttk.Checkbutton(options, text="明るい背景", variable=self.light_background, command=self.draw).pack(side="left", padx=5)
        self.canvas = tk.Canvas(middle, background="#151d2b", highlightthickness=0, takefocus=True)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.draw())
        self.canvas.bind("<Button-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-2>", self.pan_start)
        self.canvas.bind("<B2-Motion>", self.pan_move)
        self.canvas.bind("<Button-3>", self.pan_start)
        self.canvas.bind("<B3-Motion>", self.pan_move)
        self.canvas.bind("<MouseWheel>", lambda e: self.wheel(1 if e.delta > 0 else -1))
        self.canvas.bind("<Button-4>", lambda e: self.wheel(1))
        self.canvas.bind("<Button-5>", lambda e: self.wheel(-1))
        self.canvas.bind("<Delete>", lambda e: self.delete_box())
        self.canvas.bind("<Control-d>", lambda e: self.duplicate_box())
        self.canvas.bind("<Left>", lambda e: self.step(-1))
        self.canvas.bind("<Right>", lambda e: self.step(1))
        self.canvas.bind("<space>", lambda e: self.toggle_play())
        self.canvas.bind("<Escape>", self.cancel_drag)
        ttk.Label(middle, text="枠内: 移動  /  四隅・辺: サイズ変更  /  ホイール: 拡大  /  右ドラッグ: 画面移動",
                  foreground="#666666").pack(anchor="w", pady=5)
        playback = ttk.Frame(middle)
        playback.pack(fill="x")
        self.button(playback, "◀", lambda: self.step(-1))
        self.play_button = self.button(playback, "▶ 再生", self.toggle_play)
        self.button(playback, "▶", lambda: self.step(1))
        self.frame_label = ttk.Label(playback, text="0 / 0")
        self.frame_label.pack(side="left", padx=8)
        self.scale = tk.Scale(middle, from_=0, to=0, orient="horizontal", showvalue=False,
                              variable=self.frame_var, command=self.scrub, highlightthickness=0)
        self.scale.pack(fill="x")
        self.markers = tk.Canvas(middle, height=20, highlightthickness=0, bg="#253247")
        self.markers.pack(fill="x")
        self.markers.bind("<Button-1>", self.jump_marker)
        self.markers.bind("<Configure>", lambda e: self.draw_markers())
        ttk.Label(middle, text="タイムライン: 青＝元の判定変更 / 黄＝編集済み / 白＝現在フレーム",
                  foreground="#666666").pack(anchor="w", pady=3)
        keys = ttk.Frame(middle)
        keys.pack(fill="x", pady=6)
        self.button(keys, "判定コピー", self.copy_boxes)
        self.button(keys, "ここに貼付", self.paste_boxes)
        self.button(keys, "この位置の編集を解除", self.remove_key)
        ttk.Label(right, text="このフレームの判定", font=("sans-serif", 12, "bold")).pack(anchor="w")
        self.box_list = tk.Listbox(right, height=7, width=30, exportselection=False)
        self.box_list.pack(fill="x", pady=6)
        self.box_list.bind("<<ListboxSelect>>", self.choose_box)
        row = ttk.Frame(right)
        row.pack(fill="x")
        self.button(row, "複製", self.duplicate_box)
        self.button(row, "削除", self.delete_box)
        self.box_fields = {}
        grid = ttk.Frame(right)
        grid.pack(fill="x", pady=8)
        labels = [("x1", "左 X"), ("y1", "上 Y"), ("x2", "右 X"), ("y2", "下 Y"),
                  ("attack_height", "攻撃属性"), ("power", "威力 power"),
                  ("engagement_super_meter", "ゲージ増加"), ("damage", "damage（未使用）"),
                  ("hit_stun", "ヒット硬直"), ("guard_stun", "ガード硬直"),
                  ("hit_stop", "ヒットストップ"), ("combo_scaling", "コンボ補正")]
        for index, (key, label) in enumerate(labels):
            ttk.Label(grid, text=label).grid(row=index, column=0, sticky="w", pady=2)
            variable = tk.StringVar()
            self.box_fields[key] = variable
            if key == "attack_height":
                entry = ttk.Combobox(grid, textvariable=variable, values=("HIGH", "MIDDLE", "LOW"), state="readonly", width=12)
            else:
                entry = ttk.Entry(grid, textvariable=variable, width=14)
            entry.grid(row=index, column=1, sticky="ew", padx=(8, 0))
        ttk.Button(right, text="数値を判定に適用", command=self.apply_box).pack(fill="x")
        ttk.Label(right, text="HIGH: 上段 / MIDDLE: 中段 / LOW: 下段\n黄色の押し合い判定は最低1つ必要です。",
                  foreground="#666666", wraplength=280).pack(anchor="w", pady=8)
        layer = ttk.Frame(right)
        layer.pack(fill="x", pady=5)
        ttk.Label(layer, text="表示画像番号").pack(side="left")
        self.layer_var = tk.StringVar(value="0")
        ttk.Entry(layer, textvariable=self.layer_var, width=5).pack(side="left", padx=8)
        self.button(layer, "適用", self.apply_layer)
        #: 現在フレームの移動要求を編集する領域。
        movement_panel = ttk.LabelFrame(right, text="このフレームの移動", padding=5)
        movement_panel.pack(fill="x", pady=6)
        #: 軸ごとの入力値と、そのフレームで値を設定するかどうか。
        self.movement_fields = {}
        #: 明示的な速度・加速度変更の有効状態。
        self.movement_enabled = {}
        #: 速度と加速度の入力行を順番に作成する識別子・表示名。
        for movement_key, movement_label in (("velocity", "速度 px/F"), ("acceleration", "加速度 px/F²")):
            self.movement_enabled[movement_key] = tk.BooleanVar(value=False)
            ttk.Checkbutton(movement_panel, text=movement_label, variable=self.movement_enabled[movement_key]).pack(anchor="w")
            #: X・Yの数値入力を横に並べる行。
            movement_row = ttk.Frame(movement_panel)
            movement_row.pack(fill="x")
            self.movement_fields[movement_key] = [tk.StringVar(value="0"), tk.StringVar(value="0")]
            #: 軸名と対応する入力変数。
            for axis_name, axis_value in zip(("X", "Y"), self.movement_fields[movement_key]):
                ttk.Label(movement_row, text=axis_name).pack(side="left", padx=3)
                ttk.Entry(movement_row, textvariable=axis_value, width=9).pack(side="left")
        #: 空中状態は既存要求の継承・明示的な有効・無効から選ぶ。
        self.falling_choice = tk.StringVar(value="既存の空中状態を使う")
        ttk.Combobox(movement_panel, textvariable=self.falling_choice, state="readonly",
                     values=("既存の空中状態を使う", "空中（加速度を適用）", "地上（加速度なし）")).pack(fill="x", pady=4)
        #: 移動設定専用の確定・解除ボタン行。
        movement_buttons = ttk.Frame(movement_panel)
        movement_buttons.pack(fill="x")
        self.button(movement_buttons, "移動設定を適用", self.apply_movement)
        self.button(movement_buttons, "移動設定を解除", self.clear_movement)
        #: プレビュー開始位置からの変位と空中状態の表示。
        self.movement_label = ttk.Label(movement_panel, text="", wraplength=260)
        self.movement_label.pack(anchor="w", pady=4)
        sound_panel = ttk.LabelFrame(right, text="このフレームの効果音", padding=5)
        sound_panel.pack(fill="x", pady=8)
        self.sound_combo = ttk.Combobox(sound_panel, textvariable=self.sound_choice, state="readonly", width=27)
        self.sound_combo.pack(fill="x")
        buttons = ttk.Frame(sound_panel)
        buttons.pack(fill="x", pady=3)
        self.button(buttons, "追加", self.add_sound)
        self.button(buttons, "試聴", self.audition_sound)
        self.button(buttons, "一覧更新", self.refresh_sound_presets)
        self.sound_list = tk.Listbox(sound_panel, height=3, exportselection=False)
        self.sound_list.pack(fill="x")
        buttons = ttk.Frame(sound_panel)
        buttons.pack(fill="x", pady=3)
        self.button(buttons, "削除", self.delete_sound)
        self.button(buttons, "無音", lambda: self.set_sounds([]))
        self.button(buttons, "元に戻す", self.restore_sounds)
        ttk.Checkbutton(sound_panel, text="アニメ再生時に音を鳴らす", variable=self.sound_enabled).pack(anchor="w")
        ttk.Label(sound_panel, text="共通 / モーション内のWAV・OGGを選択。\n音声を置いたら「一覧更新」を押してください。", wraplength=260).pack(anchor="w")
        self.warning = ttk.Label(right, text="", wraplength=280, foreground="#9b3b21")
        self.warning.pack(fill="x", pady=8)
        ttk.Label(right, text="足元中央が (0, 0)。右が +X、下が +Y。\n編集した判定は次の判定変更まで継続します。\nプレビューは入力なし・単体の移動です。\n着地・命中・キャンセルは実戦で確認してください。",
                  foreground="#666666", wraplength=280).pack(fill="x", pady=6)

    def ask_discard(self):
        self.stop()
        if self.document and self.document.dirty:
            answer = messagebox.askyesnocancel("未保存の編集", "変更を保存してから続けますか？", parent=self.master)
            if answer is None:
                return False
            if answer and not self.save():
                return False
        return True

    def open_dialog(self):
        if not self.ask_discard():
            return
        path = filedialog.askopenfilename(initialdir=ASSETS, filetypes=[("キャラクター設定", "config.json")])
        if path:
            self.open_path(path)

    def open_path(self, path):
        try:
            document = CharacterDocument(path)
        except Exception as error:
            self.error(error)
            return
        self.stop()
        self.audio = None
        self.document = document
        self.motion = next(iter(document.config["motion"]))
        self.frame, self.selected = 0, None
        self.refresh_motions()
        self.refresh()
        self.status.set(f"読み込み: {document.path}")

    def clone_character(self):
        if not self.document:
            self.status.set("複製元のキャラクターを先に開いてください")
            return
        if not self.ask_discard():
            return
        name = simpledialog.askstring("新しいキャラクター", "新しいフォルダ名（英数字・アンダースコア）", parent=self.master)
        if not name:
            return
        if not name.isascii() or not name.isidentifier():
            self.error("英字またはアンダースコアで始まる名前にしてください")
            return
        target = self.document.path.parent.parent / name
        if target.exists():
            self.error("同名のフォルダが既にあります")
            return
        try:
            shutil.copytree(self.document.path.parent, target,
                            ignore=shutil.ignore_patterns("__pycache__", "*.bak"))
            self.open_path(target / "config.json")
            self.status.set(f"{name}を作成しました。ゲームでの選択にはconstants/character_list.pyへの登録が必要です。")
        except Exception as error:
            self.error(error)

    def clone_motion(self):
        if not self.document:
            return
        name = simpledialog.askstring("モーションを複製", "新しいモーション名", parent=self.master)
        if name:
            try:
                self.document.clone_motion(self.motion, name)
                self.motion = name
                self.frame, self.selected = 0, None
                self.refresh_motions()
                self.refresh()
                self.status.set("モーションを複製しました。コマンドとbehavior.pyの遷移先を調整してください。保存でファイルを作成します。")
            except Exception as error:
                self.error(error)

    def refresh_motions(self):
        self.motion_list.delete(0, "end")
        for name in self.document.config["motion"]:
            self.motion_list.insert("end", name)
        index = list(self.document.config["motion"]).index(self.motion)
        self.motion_list.selection_set(index)
        self.motion_list.see(index)

    def choose_motion(self, event=None):
        selection = self.motion_list.curselection()
        if not self.document or not selection:
            return
        self.stop()
        self.motion = list(self.document.config["motion"])[selection[0]]
        self.frame, self.selected = 0, None
        self.refresh()

    def refresh(self):
        if not self.document:
            return
        motion = self.document.config["motion"][self.motion]
        self.frame = min(self.frame, motion["frame_length"] - 1)
        self.scale.configure(to=motion["frame_length"] - 1)
        self.frame_var.set(self.frame)
        self.fields["hp"].set(self.document.config["max_hp"])
        self.fields["length"].set(motion["frame_length"])
        self.fields["command"].set(", ".join(motion.get("command", [])))
        self.refresh_sound_presets()
        self.update_frame()

    def update_frame(self):
        if not self.document:
            return
        #: フレーム送りでも再生でも原点から再計算し、ループ時に変位を残さない。
        position, velocity, acceleration, falling = self.document.movement_at(self.motion, self.frame)
        self.preview_position = (position.x, position.y)
        #: このフレームで明示的に編集した移動設定。
        movement_event = next((event for event in self.document.timelines[self.motion]["keyframes"]
                               if event["frame"] == self.frame), {})
        #: 継続中の速度と加速度を入力欄の初期値として表示する。
        for movement_key, vector in (("velocity", velocity), ("acceleration", acceleration)):
            self.movement_enabled[movement_key].set(movement_key in movement_event)
            self.movement_fields[movement_key][0].set(vector.x)
            self.movement_fields[movement_key][1].set(vector.y)
        self.falling_choice.set("既存の空中状態を使う" if "falling" not in movement_event else
                                "空中（加速度を適用）" if movement_event["falling"] else "地上（加速度なし）")
        self.movement_label.configure(text=f"位置: ({position.x}, {position.y}) / {'空中' if falling else '地上'}\n0Fは初期位置。壁・床との衝突は省略。")
        boxes, layer = self.document.visible(self.motion, self.frame)
        self.box_list.delete(0, "end")
        for index, box in enumerate(boxes):
            self.box_list.insert("end", f"{index + 1}. {KINDS[box['kind']][0]}  {box['start']} → {box['end']}")
        if self.selected is not None and self.selected < len(boxes):
            self.box_list.selection_set(self.selected)
        else:
            self.selected = None
        self.populate_box()
        self.layer_var.set(layer)
        self.sound_list.delete(0, "end")
        labels = {value: label for label, value in self.sound_presets.items()}
        for sound in self.document.frame_sounds(self.motion, self.frame):
            self.sound_list.insert("end", labels.get(sound, sound + "（一覧にありません）"))
        count = len(self.document.images[self.motion])
        length = self.document.config["motion"][self.motion]["frame_length"]
        self.frame_label.configure(text=f"ゲーム {self.frame} / {length - 1} F  ·  画像 {layer} / {max(0, count - 1)}")
        warning = self.document.warnings.get(self.motion, "")
        if not count:
            warning += "\nanimation.gifがありません。GIFを差し替えてください。"
        elif not 0 <= layer < count:
            warning += "\n画像番号が範囲外です。ゲームと同じく画像0を表示しています。"
        self.warning.configure(text=warning.strip())
        self.title_label.configure(text=self.document.path.parent.name + ("  ● 未保存" if self.document.dirty else ""))
        self.draw()
        self.draw_markers()

    def apply_metadata(self):
        if not self.document:
            return
        old = copy.deepcopy(self.document.config)
        try:
            self.document.config["max_hp"] = int(self.fields["hp"].get())
            motion = self.document.config["motion"][self.motion]
            motion["frame_length"] = int(self.fields["length"].get())
            motion["command"] = [part.strip() for part in self.fields["command"].get().split(",") if part.strip()]
            self.document.validate()
            new = self.document.config
            self.document.config = old
            self.document.checkpoint()
            self.document.config = new
            self.document.sample(self.motion)
            self.refresh()
        except Exception as error:
            self.document.config = old
            self.error(error)

    def reorder(self, delta):
        if not self.document:
            return
        names = list(self.document.config["motion"])
        index = names.index(self.motion)
        if not 0 <= index + delta < len(names):
            return
        self.document.checkpoint()
        names[index], names[index + delta] = names[index + delta], names[index]
        self.document.config["motion"] = {name: self.document.config["motion"][name] for name in names}
        self.refresh_motions()
        self.update_frame()

    def import_gif(self):
        if not self.document:
            return
        path = filedialog.askopenfilename(filetypes=[("GIFアニメーション", "*.gif")])
        if path:
            try:
                with Image.open(path) as source:
                    if source.format != "GIF":
                        raise ValueError("GIF形式を選んでください")
                previous = self.document.images[self.motion]
                self.document.load_images(self.motion, path)
                self.document.checkpoint()
                self.document.imported_images[self.motion] = path
                self.update_frame()
            except Exception as error:
                if 'previous' in locals():
                    self.document.images[self.motion] = previous
                self.error(error)

    def view(self):
        try:
            zoom = max(0.5, min(10, self.zoom.get()))
        except tk.TclError:
            zoom = 3
        return self.canvas.winfo_width() / 2 + self.pan[0], self.canvas.winfo_height() * 0.78 + self.pan[1], zoom

    def screen(self, x, y):
        ox, oy, zoom = self.view()
        return ox + (x + self.preview_position[0]) * zoom, oy + (y + self.preview_position[1]) * zoom

    def world(self, x, y):
        ox, oy, zoom = self.view()
        try:
            snap = max(1, self.snap.get())
        except tk.TclError:
            snap = 1
        return round(((x - ox) / zoom - self.preview_position[0]) / snap) * snap, round(((y - oy) / zoom - self.preview_position[1]) / snap) * snap

    def reset_view(self):
        self.pan = [0, 0]
        self.draw()

    def wheel(self, delta):
        self.zoom.set(max(0.5, min(10, self.view()[2] + delta * 0.5)))
        self.draw()

    def pan_start(self, event):
        self.pan_anchor = (event.x - self.pan[0], event.y - self.pan[1])

    def pan_move(self, event):
        self.pan = [event.x - self.pan_anchor[0], event.y - self.pan_anchor[1]]
        self.draw()

    def handles(self, box):
        x1, y1 = self.screen(*box["start"])
        x2, y2 = self.screen(*box["end"])
        return {"nw": (x1, y1), "n": ((x1+x2)/2, y1), "ne": (x2, y1),
                "e": (x2, (y1+y2)/2), "se": (x2, y2), "s": ((x1+x2)/2, y2),
                "sw": (x1, y2), "w": (x1, (y1+y2)/2)}

    def draw(self):
        canvas = self.canvas
        canvas.delete("all")
        light = self.light_background.get()
        canvas.configure(background="#dce2e8" if light else "#151d2b")
        foreground = "#334155" if light else "#b1c5dd"
        ox, oy, zoom = self.view()
        width, height = canvas.winfo_width(), canvas.winfo_height()
        step = 16 * zoom
        for axis, limit, offset in (("x", width, ox), ("y", height, oy)):
            position = offset % step
            while position < limit:
                coords = (position, 0, position, height) if axis == "x" else (0, position, width, position)
                canvas.create_line(*coords, fill="#c4cdd6" if light else "#202e41")
                position += step
        canvas.create_line(0, oy, width, oy, fill="#76889f")
        canvas.create_line(ox, 0, ox, height, fill="#3d526a", dash=(4, 4))
        canvas.create_text(ox + 8, oy + 13, text="0, 0", fill=foreground, anchor="w")
        if not self.document:
            canvas.create_text(width/2, height/2, text="キャラクターを開くと、ここで判定を編集できます", fill=foreground)
            return
        boxes, layer = self.document.visible(self.motion, self.frame)
        images = self.document.images[self.motion]
        if images:
            image = images[layer if 0 <= layer < len(images) else 0]
            scaled = image.resize((max(1, round(image.width * zoom)), max(1, round(image.height * zoom))), Image.Resampling.NEAREST)
            self.photo = ImageTk.PhotoImage(scaled)
            canvas.create_image(*self.screen(0, 0), image=self.photo, anchor="s")
        for index, box in enumerate(boxes):
            x1, y1 = self.screen(*box["start"])
            x2, y2 = self.screen(*box["end"])
            label, color = KINDS[box["kind"]]
            canvas.create_rectangle(x1, y1, x2, y2, outline=color, width=3 if index == self.selected else 2,
                                    fill="")
            canvas.create_text(x1+4, y1+4, text=f"{index+1} {label}", fill=color, anchor="nw")
        if self.selected is not None and self.selected < len(boxes):
            for x, y in self.handles(boxes[self.selected]).values():
                canvas.create_rectangle(x-4, y-4, x+4, y+4, fill="white", outline="#151d2b")
        canvas.create_text(12, 12, text=f"{self.motion}  /  {self.frame} F", anchor="nw", fill=foreground)

    def draw_markers(self):
        self.markers.delete("all")
        if not self.document:
            return
        width = self.markers.winfo_width() - 12
        maximum = max(1, self.document.config["motion"][self.motion]["frame_length"] - 1)
        for frame, event in enumerate(self.document.base[self.motion]):
            if "boxes" in event:
                x = 6 + frame / maximum * width
                self.markers.create_line(x, 9, x, 19, fill="#38bdf8", width=3)
        for event in self.document.timelines[self.motion]["keyframes"]:
            x = 6 + event["frame"] / maximum * width
            self.markers.create_polygon(x, 1, x+4, 6, x, 11, x-4, 6, fill="#fbbf24")
        x = 6 + self.frame / maximum * width
        self.markers.create_line(x, 0, x, 20, fill="white")

    def jump_marker(self, event):
        if self.document:
            maximum = self.document.config["motion"][self.motion]["frame_length"] - 1
            self.set_frame(round((event.x - 6) / max(1, self.markers.winfo_width() - 12) * maximum))

    def press(self, event):
        if not self.document:
            return
        self.stop()
        self.canvas.focus_set()
        boxes, _ = self.document.visible(self.motion, self.frame)
        point = self.world(event.x, event.y)
        mode = self.tool.get()
        handle = None
        if mode == "select":
            if self.selected is not None and self.selected < len(boxes):
                handle = next((name for name, (x, y) in self.handles(boxes[self.selected]).items()
                               if abs(event.x-x) <= 7 and abs(event.y-y) <= 7), None)
            if not handle:
                self.selected = next((i for i in reversed(range(len(boxes))) if
                                      boxes[i]["start"][0] <= point[0] <= boxes[i]["end"][0] and
                                      boxes[i]["start"][1] <= point[1] <= boxes[i]["end"][1]), None)
            if self.selected is None:
                self.update_frame()
                return
        before = self.document.state()
        if mode != "select":
            box = {"kind": mode, "start": list(point), "end": [point[0]+1, point[1]+1]}
            if mode == "attack":
                box.update(attack={"attack_height": "HIGH", "damage": 0, "hit_stun": 0,
                                   "guard_stun": 0, "hit_stop": 0, "combo_scaling": 1.0},
                           power=100, engagement_super_meter=0)
            boxes.append(box)
            self.selected = len(boxes)-1
        self.drag = {"before": before, "point": point, "boxes": copy.deepcopy(boxes),
                     "handle": handle, "new": mode != "select", "moved": False}
        if mode == "select":
            self.update_frame()

    def move(self, event):
        if not self.drag:
            return
        point = self.world(event.x, event.y)
        dx, dy = point[0]-self.drag["point"][0], point[1]-self.drag["point"][1]
        if not dx and not dy and not self.drag["moved"]:
            return
        self.drag["moved"] = True
        boxes = copy.deepcopy(self.drag["boxes"])
        box = boxes[self.selected if self.selected is not None else len(boxes)-1]
        if self.drag["new"]:
            start = self.drag["point"]
            box["start"] = [min(point[0], start[0]), min(point[1], start[1])]
            box["end"] = [max(point[0], start[0]), max(point[1], start[1])]
        elif self.drag["handle"]:
            handle = self.drag["handle"]
            if "w" in handle: box["start"][0] += dx
            if "e" in handle: box["end"][0] += dx
            if "n" in handle: box["start"][1] += dy
            if "s" in handle: box["end"][1] += dy
            for axis in (0, 1):
                box["start"][axis], box["end"][axis] = sorted((box["start"][axis], box["end"][axis]))
        else:
            box["start"] = [box["start"][0]+dx, box["start"][1]+dy]
            box["end"] = [box["end"][0]+dx, box["end"][1]+dy]
        self.document.event(self.motion, self.frame)["boxes"] = boxes
        if self.drag["new"]:
            self.selected = len(boxes)-1
        self.draw()

    def release(self, event):
        if not self.drag:
            return
        drag, self.drag = self.drag, None
        if drag["moved"]:
            try:
                boxes, _ = self.document.visible(self.motion, self.frame)
                for box in boxes:
                    box_from_data(box)
                self.document.undo_stack.append(drag["before"])
                self.document.undo_stack = self.document.undo_stack[-100:]
                self.document.redo_stack.clear()
                self.status.set(f"{self.frame}Fの判定を編集しました。次の判定変更まで継続します。")
            except ValueError:
                self.document.config, self.document.timelines, self.document.imported_images, self.document.new_motions = drag["before"]
                self.status.set("幅または高さが0のため、ドラッグを取り消しました")
        self.update_frame()

    def cancel_drag(self, event=None):
        if self.drag:
            self.document.config, self.document.timelines, self.document.imported_images, self.document.new_motions = self.drag["before"]
            self.drag = None
            self.update_frame()

    def choose_box(self, event=None):
        selection = self.box_list.curselection()
        self.selected = selection[0] if selection else None
        self.populate_box()
        self.draw()

    def populate_box(self):
        for variable in self.box_fields.values():
            variable.set("")
        if not self.document or self.selected is None:
            return
        boxes, _ = self.document.visible(self.motion, self.frame)
        if self.selected >= len(boxes):
            return
        box = boxes[self.selected]
        for key, value in zip(("x1", "y1", "x2", "y2"), box["start"]+box["end"]):
            self.box_fields[key].set(value)
        if box["kind"] == "attack":
            for key in ("power", "engagement_super_meter"):
                self.box_fields[key].set(box[key])
            for key, value in box["attack"].items():
                self.box_fields[key].set(value)

    def set_boxes(self, boxes):
        self.stop()
        self.document.checkpoint()
        self.document.event(self.motion, self.frame)["boxes"] = copy.deepcopy(boxes)
        self.update_frame()

    def apply_box(self):
        if not self.document or self.selected is None:
            return
        try:
            boxes, _ = self.document.visible(self.motion, self.frame)
            box = boxes[self.selected]
            values = [float(self.box_fields[key].get()) for key in ("x1", "y1", "x2", "y2")]
            box["start"], box["end"] = values[:2], values[2:]
            if box["kind"] == "attack":
                for key in ("power", "engagement_super_meter"):
                    box[key] = int(self.box_fields[key].get())
                for key in ("damage", "hit_stun", "guard_stun", "hit_stop"):
                    box["attack"][key] = int(self.box_fields[key].get())
                box["attack"]["attack_height"] = self.box_fields["attack_height"].get()
                box["attack"]["combo_scaling"] = float(self.box_fields["combo_scaling"].get())
            box_from_data(box)
            self.set_boxes(boxes)
        except Exception as error:
            self.error(error)

    def duplicate_box(self):
        if self.document and self.selected is not None:
            boxes, _ = self.document.visible(self.motion, self.frame)
            box = copy.deepcopy(boxes[self.selected])
            box["start"] = [v+4 for v in box["start"]]
            box["end"] = [v+4 for v in box["end"]]
            boxes.append(box)
            self.selected = len(boxes)-1
            self.set_boxes(boxes)

    def delete_box(self):
        if self.document and self.selected is not None:
            boxes, _ = self.document.visible(self.motion, self.frame)
            if boxes[self.selected]["kind"] == "collision" and sum(b["kind"] == "collision" for b in boxes) == 1:
                self.status.set("最後の押し合い判定は削除できません。ゲーム側で必須になっています。")
                return
            del boxes[self.selected]
            self.selected = None
            self.set_boxes(boxes)

    def copy_boxes(self):
        if self.document:
            self.clipboard = self.document.visible(self.motion, self.frame)[0]
            self.status.set(f"{self.frame}Fの判定をコピーしました")

    def paste_boxes(self):
        if self.document and self.clipboard is not None:
            self.set_boxes(self.clipboard)

    def remove_key(self):
        if self.document:
            self.stop()
            self.document.checkpoint()
            data = self.document.timelines[self.motion]
            data["keyframes"] = [e for e in data["keyframes"] if e["frame"] != self.frame]
            self.update_frame()

    def apply_movement(self):
        """選択フレームの速度・加速度・空中状態を検証して保存対象へ加える。"""
        if not self.document:
            return
        self.stop()
        #: 検証失敗時に既存の編集を維持するための独立した候補データ。
        candidate = copy.deepcopy(self.document.timelines[self.motion])
        #: 現在フレームの編集イベント。なければ作成する。
        event = next((item for item in candidate["keyframes"] if item["frame"] == self.frame), None)
        if event is None:
            event = {"frame": self.frame}
            candidate["keyframes"].append(event)
        try:
            #: 有効な行だけを保存し、無効な行は元のBehaviorへ戻す。
            for key in ("velocity", "acceleration"):
                if self.movement_enabled[key].get():
                    event[key] = [float(value.get()) for value in self.movement_fields[key]]
                else:
                    event.pop(key, None)
            if self.falling_choice.get() == "既存の空中状態を使う":
                event.pop("falling", None)
            else:
                event["falling"] = self.falling_choice.get() == "空中（加速度を適用）"
            MotionTimeline(candidate, self.document.config["motion"][self.motion]["frame_length"])
            self.document.checkpoint()
            self.document.timelines[self.motion] = candidate
            self.update_frame()
        except (ValueError, TypeError) as error:
            self.error(error)

    def clear_movement(self):
        """現在フレームの移動要求だけを解除し、判定・画像・音は保持する。"""
        if not self.document:
            return
        self.stop()
        self.document.checkpoint()
        #: 現在フレームのイベントから移動用の3項目だけを除く。
        for event in self.document.timelines[self.motion]["keyframes"]:
            if event["frame"] == self.frame:
                for key in ("velocity", "acceleration", "falling"):
                    event.pop(key, None)
        self.update_frame()

    def refresh_sound_presets(self):
        if not self.document:
            return
        self.sound_presets = list_sound_presets(
            self.document.path.parent, self.document.motion_directory(self.motion), ASSETS.parent / "common/sounds")
        self.sound_combo.configure(values=list(self.sound_presets))
        if self.sound_choice.get() not in self.sound_presets:
            self.sound_choice.set(next(iter(self.sound_presets), ""))
        self.update_frame()

    def set_sounds(self, sounds):
        if self.document:
            self.stop()
            self.document.checkpoint()
            self.document.event(self.motion, self.frame)["sounds"] = list(dict.fromkeys(sounds))
            self.update_frame()

    def add_sound(self):
        selected = self.sound_presets.get(self.sound_choice.get())
        if self.document and selected:
            self.set_sounds(self.document.frame_sounds(self.motion, self.frame) + [selected])

    def delete_sound(self):
        selection = self.sound_list.curselection()
        if self.document and selection:
            sounds = self.document.frame_sounds(self.motion, self.frame)
            del sounds[selection[0]]
            self.set_sounds(sounds)

    def restore_sounds(self):
        if self.document:
            self.stop()
            self.document.checkpoint()
            for event in self.document.timelines[self.motion]["keyframes"]:
                if event["frame"] == self.frame:
                    event.pop("sounds", None)
            self.update_frame()

    def play_sounds(self, sounds):
        if not self.document or not sounds:
            return
        character = self.document.path.parent.name
        motion = self.document.motion_directory(self.motion).name
        characters_dir = self.document.path.parent.parent
        common_dir = ASSETS.parent / "common/sounds"
        try:
            for sound in sounds:
                path = resolve_sound(sound, characters_dir, common_dir, character, motion)
                if not path.is_file():
                    raise ValueError(f"音声ファイルがありません: {path}")
            if self.audio is None:
                self.audio = BattleAudio(characters_dir, common_dir)
            self.audio.play(tuple(SoundEvent(Player.PLAYER_1, character, sound, motion) for sound in sounds))
        except (OSError, ValueError) as error:
            self.status.set(str(error))

    def audition_sound(self):
        selected = self.sound_presets.get(self.sound_choice.get())
        if selected:
            self.stop()
            self.play_sounds([selected])

    def apply_layer(self):
        if not self.document:
            return
        try:
            layer = int(self.layer_var.get())
            if not 0 <= layer < len(self.document.images[self.motion]):
                raise ValueError("表示画像番号がGIFの範囲外です")
            self.stop()
            self.document.checkpoint()
            self.document.event(self.motion, self.frame)["layer"] = layer
            self.update_frame()
        except Exception as error:
            self.error(error)

    def set_frame(self, frame, stop=True):
        if not self.document:
            return
        if stop:
            self.stop()
        self.cancel_drag()
        self.frame = max(0, min(frame, self.document.config["motion"][self.motion]["frame_length"] - 1))
        self.frame_var.set(self.frame)
        self.selected = None
        self.update_frame()

    def scrub(self, value):
        if int(float(value)) != self.frame:
            self.set_frame(int(float(value)))

    def step(self, delta):
        if self.document:
            self.set_frame((self.frame + delta) % self.document.config["motion"][self.motion]["frame_length"])

    def stop(self):
        if self.audio is not None:
            self.audio.stop()
        if self.play_job is not None:
            self.master.after_cancel(self.play_job)
            self.play_job = None
        if hasattr(self, "play_button"):
            self.play_button.configure(text="▶ 再生")

    def toggle_play(self):
        if not self.document:
            return
        if self.play_job is not None:
            self.stop()
        else:
            self.play_button.configure(text="■ 停止")
            if self.sound_enabled.get():
                self.play_sounds(self.document.frame_sounds(self.motion, self.frame))
            self.play_job = self.master.after(17, self.tick)

    def tick(self):
        self.play_job = None
        self.set_frame((self.frame + 1) % self.document.config["motion"][self.motion]["frame_length"], stop=False)
        if self.sound_enabled.get():
            self.play_sounds(self.document.frame_sounds(self.motion, self.frame))
        self.play_job = self.master.after(17, self.tick)

    def undo(self, redo=False):
        if self.document:
            self.stop()
            self.cancel_drag()
            self.document.undo(redo)
            if self.motion not in self.document.config["motion"]:
                self.motion = next(iter(self.document.config["motion"]))
            self.refresh_motions()
            self.refresh()

    def save(self):
        if not self.document:
            return False
        self.stop()
        if self.drag:
            self.release(None)
        try:
            count = self.document.save()
            self.update_frame()
            self.status.set(f"{count}ファイルを保存しました。ゲームを再起動すると反映されます。既存ファイルは.bakに退避しています。")
            return True
        except Exception as error:
            self.error(error)
            return False

    def error(self, error):
        messagebox.showerror("編集内容を確認してください", str(error), parent=self.master)

    def close(self):
        if self.ask_discard():
            self.master.destroy()


def main():
    parser = argparse.ArgumentParser(description="現行キャラクター・当たり判定エディター")
    parser.add_argument("config", nargs="?", help="キャラクターのconfig.json")
    args = parser.parse_args()
    root = tk.Tk()
    CharacterEditor(root, args.config)
    root.mainloop()


if __name__ == "__main__":
    main()
