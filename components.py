import tkinter as tk
from tkinter import ttk

class CategoryRow(ttk.Frame):
    def __init__(self, parent, name, on_add, sid):
        super().__init__(parent)
        self.config(padding=(6,6))
        lbl = ttk.Label(self, text=name)
        lbl.pack(side="left", padx=(6,12))
        btn = ttk.Button(self, text="Add", command=lambda: on_add(sid))
        btn.pack(side="right")

class TrackControl(ttk.Frame):
    def __init__(self, parent, track, on_volume, on_remove):
        super().__init__(parent)
        self.track = track
        lbl = ttk.Label(self, text=track.sound_id)
        lbl.pack(side="left", padx=(6,12))
        self.vol_var = tk.DoubleVar(value=track.volume * 100)
        s = ttk.Scale(self, from_=0, to=100, orient="horizontal", variable=self.vol_var)
        s.pack(side="left", fill="x", expand=True, padx=(6,12))
        s.bind("<ButtonRelease-1>", lambda e: on_volume(track.sound_id, self.vol_var.get()/100.0))
        rm = ttk.Button(self, text="Remove", command=lambda: on_remove(track.sound_id))
        rm.pack(side="right", padx=(6,6))
