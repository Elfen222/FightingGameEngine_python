"""Display-required interaction smoke test; edits only a temporary character copy.
Run: venv/bin/python tool/CharacterManagementTool/smoke_ui.py
"""
import os
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import wave
from pathlib import Path
import shutil
import tempfile
import tkinter as tk
from PIL import ImageGrab
from main import CharacterEditor, ROOT


def main():
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "testCharacter"
        shutil.copytree(ROOT / "src/assets/characters/testCharacter", target)
        sounds = target / "motions/stand/sounds"
        sounds.mkdir(exist_ok=True)
        with wave.open(str(sounds / "test.wav"), "wb") as audio_file:
            audio_file.setnchannels(1)
            audio_file.setsampwidth(2)
            audio_file.setframerate(22050)
            audio_file.writeframes(b"\0\0" * 2205)
        root = tk.Tk()
        errors = []
        root.report_callback_exception = lambda kind, error, traceback: errors.append(error)
        app = CharacterEditor(root, target / "config.json")
        app.error = lambda error: errors.append(error)
        root.update()

        def drag(start, end):
            x1, y1 = app.screen(*start)
            x2, y2 = app.screen(*end)
            for event, x, y in (("<ButtonPress-1>", x1, y1), ("<B1-Motion>", x2, y2), ("<ButtonRelease-1>", x2, y2)):
                app.canvas.event_generate(event, x=round(x), y=round(y))
                root.update()

        try:
            app.set_frame(3)
            app.tool.set("attack")
            drag((15, -60), (45, -30))
            boxes = app.document.visible("stand", 3)[0]
            assert len(boxes) == 3, boxes
            assert boxes[-1]["start"] == [15, -60], boxes[-1]
            assert boxes[-1]["end"] == [45, -30], boxes[-1]
            app.tool.set("select")
            drag((30, -45), (35, -40))
            boxes = app.document.visible("stand", 3)[0]
            assert boxes[-1]["start"] == [20, -55], boxes[-1]
            drag((50, -25), (60, -20))
            assert app.document.visible("stand", 3)[0][-1]["end"] == [60, -20]
            app.undo()
            assert app.document.visible("stand", 3)[0][-1]["end"] == [50, -25]
            app.undo(True)
            assert app.document.visible("stand", 3)[0][-1]["end"] == [60, -20]
            app.copy_boxes()
            app.set_frame(8)
            app.paste_boxes()
            assert len(app.document.visible("stand", 8)[0]) == 3
            app.selected = 2
            app.delete_box()
            assert len(app.document.visible("stand", 8)[0]) == 2
            assert len(app.document.visible("stand", 7)[0]) == 3
            app.zoom.set(2)
            app.draw()
            app.set_frame(3)
            app.selected = 2
            app.update_frame()
            root.update()
            app.refresh_sound_presets()
            app.sound_choice.set("モーション / test.wav")
            app.add_sound()
            app.audition_sound()
            assert app.document.frame_sounds("stand", 3) == ["motion:test.wav"]
            app.inspector.yview_moveto(1)
            root.update()
            # Capture only the editor window, for layout review.
            x, y = root.winfo_rootx(), root.winfo_rooty()
            # 画面取得を許可しない環境でも、実際の操作検証は最後まで実行する。
            try:
                ImageGrab.grab(bbox=(x, y, x+root.winfo_width(), y+root.winfo_height())).save('/tmp/character-editor-smoke.png')
            except OSError as error:
                print(f"画面キャプチャのみ省略: {error}")
            app.set_frame(4)
            assert app.document.frame_sounds("stand", 4) == []
            app.set_frame(3)
            assert app.save()
            app.open_path(target / "config.json")
            assert len(app.document.visible("stand", 3)[0]) == 3
            assert app.document.frame_sounds("stand", 3) == ["motion:test.wav"]
            assert len(app.document.visible("stand", 8)[0]) == 2
            app.toggle_play()
            root.after(120, root.quit)
            root.mainloop()
            assert app.frame > 0
            app.stop()
            assert app.play_job is None
            root.geometry("1080x720")
            root.update()
            assert app.canvas.winfo_width() > 250
            assert app.canvas.winfo_height() > 250
            # 移動設定の適用と、ループ時に初期位置へ戻ることを確認する。
            app.set_frame(0)
            app.movement_enabled["velocity"].set(True)
            app.movement_fields["velocity"][0].set("3")
            app.movement_fields["velocity"][1].set("0")
            app.apply_movement()
            app.set_frame(2)
            assert app.preview_position == (6, 0)
            # 描画座標からローカル座標へ戻しても、移動分が判定に混ざらない。
            assert app.world(*app.screen(12, -30)) == (12, -30)
            app.set_frame(app.document.config["motion"][app.motion]["frame_length"] - 1)
            app.tick()
            app.stop()
            assert app.frame == 0 and app.preview_position == (0, 0)
            app.undo()
            assert app.preview_position == (0, 0)
            assert not errors, errors
            print("PASS: box editing, undo/redo, sound preset selection/audition, save/reload")

        finally:
            app.stop()
            root.destroy()


if __name__ == '__main__':
    main()
