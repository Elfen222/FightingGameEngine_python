import tkinter as tk
from tkinter import ttk

from frame import AbstractFrame as fr

class ActionStateInfoFrame(fr.AbstractFrame):
    def __init__(self, parent_frame, motion_info):
        super().__init__(parent_frame)

        # ステート名 (Name)
        self.objects.append(fr.WidgetObject(parent_frame, "State Name", "Entry"))

        # フレーム長 (Frame Length)
        self.objects.append(fr.WidgetObject(parent_frame, "Frame Length", "Entry"))

        # コマンド (Command - List representation)
        self.objects.append(fr.WidgetObject(parent_frame, "Command (Comma separated)", "Entry"))

        # ホールド可能 (Holdable)
        self.objects.append(fr.WidgetObject(parent_frame, "Holdable", "Entry")) # Using Entry for bool for simplicity now

        # ループ (Loop)
        self.objects.append(fr.WidgetObject(parent_frame, "Is Loop", "Entry")) # Using Entry for bool

        # セーブボタン
        self.objects.append(fr.WidgetObject(parent_frame, "Save", "Button", {"command": lambda:self.update_to_motion_info(motion_info)}))

        super().pack()

    def set_action_state_info(self, motion_info):
        self.objects[0].obj.delete(0, tk.END)
        self.objects[0].obj.insert(0, motion_info.name)
        
        self.objects[1].obj.delete(0, tk.END)
        self.objects[1].obj.insert(0, motion_info.frame_length)
        
        self.objects[2].obj.delete(0, tk.END)
        self.objects[2].obj.insert(0, ",".join(map(str, motion_info.command)))
        
        self.objects[3].obj.delete(0, tk.END)
        self.objects[3].obj.insert(0, str(motion_info.holdable))
        
        self.objects[4].obj.delete(0, tk.END)
        self.objects[4].obj.insert(0, str(motion_info.is_loop))

    def update_to_motion_info(self, motion_info):
        motion_info.name = self.objects[0].obj.get()
        try:
            motion_info.frame_length = int(self.objects[1].obj.get())
        except ValueError:
            pass
            
        cmd_str = self.objects[2].obj.get()
        motion_info.command = [c.strip() for c in cmd_str.split(",") if c.strip()]
        
        motion_info.holdable = self.objects[3].obj.get().lower() == "true"
        motion_info.is_loop = self.objects[4].obj.get().lower() == "true"
        
        print(motion_info.to_json())
