import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json
import copy

class TriggerEditor:
    def __init__(self, parent, app_instance):
        self.parent = parent
        self.app = app_instance
        self.trigger_frame = tk.Frame(self.parent)
        self.trigger_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.setup_ui()

    def setup_ui(self):
        tk.Label(self.trigger_frame, text="Triggers").pack()

        # Trigger Selector
        self.trigger_type_var = tk.StringVar(value="Hitbox")
        self.trigger_selector_frame = tk.Frame(self.trigger_frame)
        self.trigger_selector_frame.pack(fill="x")

        tk.Label(self.trigger_selector_frame, text="Type:").pack(side="left")
        self.trigger_type_combo = ttk.Combobox(
            self.trigger_selector_frame,
            textvariable=self.trigger_type_var,
            state="readonly"
        )
        self.trigger_type_combo['values'] = (
            "Hitbox", "Velocity", "Layer", "Controllable", "Cancel"
        )
        self.trigger_type_combo.pack(side="left", padx=5)
        self.trigger_type_combo.bind(
            "<<ComboboxSelected>>", self.on_trigger_type_changed
        )

        # Trigger Table
        self.trigger_table = ttk.Treeview(
            self.trigger_frame, columns=("Frame", "Data"), show="headings"
        )
        self.trigger_table.heading("Frame", text="Frame")
        self.trigger_table.heading("Data", text="Data")

        self.trigger_table.column("Frame", width=50)
        self.trigger_table.column("Data", width=400)

        self.trigger_table.pack(fill="both", expand=True)
        self.trigger_table.bind("<Double-1>", self.on_trigger_double_click)
        self.trigger_table.bind(
            "<Return>", self.on_trigger_double_click
        )  # Allow Enter key too
        self.trigger_table.bind(
            "<Button-3>", self.show_context_menu
        )  # Right click

        # Context Menu
        self.context_menu = tk.Menu(self.parent.winfo_toplevel(), tearoff=0)
        self.context_menu.add_command(
            label="Edit", command=lambda: self.on_trigger_double_click(None)
        )
        self.context_menu.add_command(
            label="Clone to New Frame", command=self.clone_trigger
        )
        self.context_menu.add_separator()
        self.context_menu.add_command(
            label="Shift Frames (+/-)", command=self.shift_frames
        )
        self.context_menu.add_command(
            label="Delete", command=self.delete_trigger
        )

        # Buttons
        self.trigger_btn_frame = tk.Frame(self.trigger_frame)
        self.trigger_btn_frame.pack(fill="x", pady=5)

        tk.Button(
            self.trigger_btn_frame, text="Add", command=self.add_trigger
        ).pack(side="left", padx=2)
        tk.Button(
            self.trigger_btn_frame, text="Clone", command=self.clone_trigger
        ).pack(side="left", padx=2)
        tk.Button(
            self.trigger_btn_frame, text="Shift", command=self.shift_frames
        ).pack(side="left", padx=2)
        tk.Button(
            self.trigger_btn_frame, text="Delete", command=self.delete_trigger
        ).pack(side="left", padx=2)

    def on_trigger_type_changed(self, event):
        self.update_trigger_table()

    def update_trigger_table(self):
        # Clear table
        for item in self.trigger_table.get_children():
            self.trigger_table.delete(item)

        if not hasattr(self.app, 'current_motion') or not self.app.current_motion:
            return

        triggers = self.get_target_list()
        if triggers is None:
            triggers = []

        # Sort triggers by frame just in case
        # Note: We sort triggers in place usually when saving,
        # but good to sort here for display without modifying potentially
        # But wait, modifying order in list might affect execution order
        # if engine cares? usually frame order matters.
        triggers = sorted(triggers, key=lambda x: x.get("frame", 0))

        for i, trigger in enumerate(triggers):
            frame = trigger.get("frame", 0)
            # Format data string for display
            data_str = json.dumps(trigger)
            self.trigger_table.insert(
                "", "end", iid=str(i), values=(frame, data_str)
            )

    def get_target_list(self):
        """Helper to get the current list based on combo box"""
        if not hasattr(self.app, 'current_motion') or not self.app.current_motion:
            return None

        trigger_type = self.trigger_type_var.get()
        if trigger_type == "Hitbox":
            return self.app.current_motion.hitbox_change_trigger
        elif trigger_type == "Velocity":
            return self.app.current_motion.velocity_change_trigger
        elif trigger_type == "Layer":
            return self.app.current_motion.layer_frame_step_trigger
        elif trigger_type == "Controllable":
            return self.app.current_motion.controllable_change_trigger
        elif trigger_type == "Cancel":
            return self.app.current_motion.cancelerable_change_motion_trigger
        return None

    def add_trigger(self):
        if not hasattr(self.app, 'current_motion') or not self.app.current_motion:
            return
        self.open_trigger_dialog()

    def delete_trigger(self):
        if not hasattr(self.app, 'current_motion') or not self.app.current_motion:
            return

        selection = self.trigger_table.selection()
        if not selection:
            return

        index = int(selection[0])
        target_list = self.get_target_list()

        if target_list and 0 <= index < len(target_list):
            target_list.pop(index)

        self.update_trigger_table()

        # Redraw canvas if hitbox changed
        if self.trigger_type_var.get() == "Hitbox":
            self.app.show_frame(self.app.current_frame_index)

    def on_trigger_double_click(self, event):
        if event:
            item = self.trigger_table.identify('item', event.x, event.y)
            if not item:
                return
        else:
            selection = self.trigger_table.selection()
            if not selection:
                return
            item = selection[0]

        index = int(item)
        # Edit dialog
        self.open_trigger_dialog(index)

    def show_context_menu(self, event):
        item = self.trigger_table.identify_row(event.y)
        if item:
            # Select the item if not already selected
            if item not in self.trigger_table.selection():
                self.trigger_table.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)

    def clone_trigger(self):
        if not hasattr(self.app, 'current_motion') or not self.app.current_motion:
            return
        selection = self.trigger_table.selection()
        if not selection:
            return

        target_list = self.get_target_list()
        index = int(selection[0])
        if not target_list:
            return

        original_data = target_list[index]

        # Deep copy to ensure we don't modify the original
        new_data = copy.deepcopy(original_data)

        # Ask for new frame
        current_frame = new_data.get("frame", 0)
        new_frame = simpledialog.askinteger(
            "Clone Trigger",
            "Enter target frame number:",
            initialvalue=current_frame + 1,
            minvalue=0
        )

        if new_frame is not None:
            new_data["frame"] = new_frame
            target_list.append(new_data)
            target_list.sort(key=lambda x: x.get("frame", 0))
            self.update_trigger_table()
            if self.trigger_type_var.get() == "Hitbox":
                self.app.show_frame(self.app.current_frame_index)

    def shift_frames(self):
        if not hasattr(self.app, 'current_motion') or not self.app.current_motion:
            return
        selection = self.trigger_table.selection()
        if not selection:
            return

        target_list = self.get_target_list()
        if not target_list:
            return

        offset = simpledialog.askinteger(
            "Shift Frames",
            "Enter frame offset (can be negative):",
            initialvalue=0
        )
        if offset is None or offset == 0:
            return

        indices = [int(x) for x in selection]

        # Process changes
        changed = False
        for i in indices:
            if 0 <= i < len(target_list):
                current = target_list[i].get("frame", 0)
                new_frame = current + offset
                if new_frame < 0:
                    new_frame = 0  # Prevent negative frames
                target_list[i]["frame"] = new_frame
                changed = True

        if changed:
            target_list.sort(key=lambda x: x.get("frame", 0))
            self.update_trigger_table()
            if self.trigger_type_var.get() == "Hitbox":
                self.app.show_frame(self.app.current_frame_index)

    def open_trigger_dialog(self, edit_index=None):
        dialog = tk.Toplevel(self.parent.winfo_toplevel())
        dialog.title("Edit Trigger")
        dialog.geometry("500x450")

        trigger_type = self.trigger_type_var.get()
        target_list = self.get_target_list()

        # Populate if editing
        current_data = {}
        if edit_index is not None and target_list:
            current_data = target_list[edit_index]
        else:
            # Default templates
            current_data = {"frame": 0}
            if trigger_type == "Hitbox":
                current_data["hitbox_list"] = [
                    {"kind": 0, "box_map": {"start": [-10, -10], "end": [10, 10]}}
                ]
            elif trigger_type == "Velocity":
                current_data["velocity"] = [0, 0]
            elif trigger_type == "Layer":
                current_data["layer_index"] = 0
                current_data["conditions"] = []
            elif trigger_type == "Controllable":
                current_data["controllable"] = True
                current_data["conditions"] = []
            elif trigger_type == "Cancel":
                current_data["motion_list"] = ["STAND"]
                current_data["conditions"] = []

        # Frame Input
        frame_frame = tk.Frame(dialog)
        frame_frame.pack(fill="x", padx=10, pady=5)
        tk.Label(frame_frame, text="Frame:", width=10, anchor="w").pack(side="left")
        frame_var = tk.IntVar(value=current_data.get("frame", 0))
        tk.Entry(frame_frame, textvariable=frame_var).pack(
            side="left", fill="x", expand=True
        )

        # Dynamic Editor Container
        editor_container = tk.Frame(dialog)
        editor_container.pack(fill="both", expand=True, padx=10, pady=5)

        # Helper to get data from custom widgets
        data_getter = None

        if trigger_type == "Velocity":
            # Velocity Editor: X and Y inputs
            tk.Label(editor_container, text="Velocity X:").grid(row=0, column=0, sticky="e")
            vel_x = tk.DoubleVar(value=current_data.get("velocity", [0, 0])[0])
            tk.Entry(editor_container, textvariable=vel_x).grid(row=0, column=1, sticky="ew", padx=5)

            tk.Label(editor_container, text="Velocity Y:").grid(row=1, column=0, sticky="e")
            vel_y = tk.DoubleVar(value=current_data.get("velocity", [0, 0])[1])
            tk.Entry(editor_container, textvariable=vel_y).grid(row=1, column=1, sticky="ew", padx=5)
            
            editor_container.columnconfigure(1, weight=1)

            def get_velocity_data():
                return {"velocity": [vel_x.get(), vel_y.get()]}
            data_getter = get_velocity_data

        elif trigger_type == "Controllable":
            # Boolean Checkbox
            is_controllable = tk.BooleanVar(value=current_data.get("controllable", True))
            tk.Checkbutton(editor_container, text="Is Controllable", variable=is_controllable).pack(anchor="w")
            
            # Conditions (Basic Text Support for now)
            tk.Label(editor_container, text="Conditions (JSON):").pack(anchor="w", pady=(10, 0))
            cond_text = tk.Text(editor_container, height=4)
            cond_text.pack(fill="x")
            cond_text.insert("1.0", json.dumps(current_data.get("conditions", []), indent=2))

            def get_controllable_data():
                try:
                    conds = json.loads(cond_text.get("1.0", "end-1c"))
                except:
                    conds = []
                return {
                    "controllable": is_controllable.get(),
                    "conditions": conds
                }
            data_getter = get_controllable_data

        elif trigger_type == "Layer":
            # Layer Index
            tk.Label(editor_container, text="Layer Index:").pack(anchor="w")
            layer_idx = tk.IntVar(value=current_data.get("layer_index", 0))
            tk.Entry(editor_container, textvariable=layer_idx).pack(fill="x")

            def get_layer_data():
                return {"layer_index": layer_idx.get()}
            data_getter = get_layer_data
        
        else:
            # Fallback to JSON Text Area for Hitbox / Cancel / Others
            tk.Label(editor_container, text="JSON Data:", anchor="w").pack(fill="x")
            text_area = tk.Text(editor_container, height=15)
            text_area.pack(fill="both", expand=True)

            display_data = current_data.copy()
            if "frame" in display_data:
                del display_data["frame"]
            text_area.insert("1.0", json.dumps(display_data, indent=4))

            def get_json_data():
                txt = text_area.get("1.0", "end-1c")
                return json.loads(txt)
            data_getter = get_json_data

        def on_save():
            try:
                # 1. Get Data from specific editor
                data_content = data_getter()

                # 2. Get Frame
                try:
                    frame_val = frame_var.get()
                except tk.TclError:
                    messagebox.showerror("Error", "Frame must be an integer.")
                    return

                # 3. Validation
                error_msg = self.validate_trigger_data(trigger_type, data_content)
                if error_msg:
                    messagebox.showerror("Validation Error", error_msg)
                    return

                # 4. Construct full object
                new_data = data_content
                new_data["frame"] = frame_val

                # 5. Update List
                if target_list is not None:
                    if edit_index is not None:
                        target_list[edit_index] = new_data
                    else:
                        target_list.append(new_data)

                    # Sort by frame
                    target_list.sort(key=lambda x: x.get("frame", 0))

                self.update_trigger_table()
                if trigger_type == "Hitbox":
                    self.app.show_frame(self.app.current_frame_index)

                dialog.destroy()
            except json.JSONDecodeError as e:
                messagebox.showerror("Error", f"Invalid JSON: {e}")
            except Exception as e:
                messagebox.showerror("Error", f"Error: {e}")
                import traceback
                traceback.print_exc()

        tk.Button(dialog, text="Save", command=on_save).pack(pady=10)

    def validate_trigger_data(self, trigger_type, data):
        """Returns error message string if invalid, else None."""
        if trigger_type == "Hitbox":
            if "hitbox_list" not in data:
                return "Missing 'hitbox_list' array."
            if not isinstance(data["hitbox_list"], list):
                return "'hitbox_list' must be a list."
            for item in data["hitbox_list"]:
                if "kind" not in item:
                    return "Hitbox item missing 'kind'."
                if "box_map" not in item:
                    return "Hitbox item missing 'box_map'."
        elif trigger_type == "Velocity":
            if "velocity" not in data:
                return "Missing 'velocity' field."
            if not isinstance(data["velocity"], list) or len(data["velocity"]) != 2:
                return "'velocity' must be a list of 2 numbers [x, y]."
        elif trigger_type == "Layer":
            if "layer_index" not in data:
                return "Missing 'layer_index'."
            if not isinstance(data["layer_index"], int):
                return "'layer_index' must be an integer."
            if "conditions" in data and not isinstance(
                data["conditions"], (list, dict)
            ):
                return "'conditions' must be a list or object."
        elif trigger_type == "Controllable":
            if "controllable" not in data:
                return "Missing 'controllable'."
            if not isinstance(data["controllable"], bool):
                return "'controllable' must be a boolean."
            if "conditions" in data and not isinstance(
                data["conditions"], (list, dict)
            ):
                return "'conditions' must be a list or object."
        elif trigger_type == "Cancel":
            if "motion_list" not in data:
                return "Missing 'motion_list'."
            if not isinstance(data["motion_list"], list):
                return "'motion_list' must be a list."
            for m in data["motion_list"]:
                if not isinstance(m, (str, dict)):
                    return "Items in 'motion_list' must be strings or objects."
            if "conditions" in data and not isinstance(
                data["conditions"], (list, dict)
            ):
                return "'conditions' must be a list or object."

        return None
