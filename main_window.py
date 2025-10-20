import os
import json
import tkinter as tk
from tkinter import ttk, messagebox

from utils import load_catalog, resource_path
from mixer_state import MixerState
from audio_engine import AudioEngine
from waveform_canvas import WaveformCanvas
from visualizer import Visualizer

APP_BG = "#0b1220"
LEFT_BG = "#0f1722"
CARD_BG = "#151b29"
ACCENT = "#fbbf24"
TEXT = "#e6eef8"
MUTED = "#9ca3af"
REMOVE_BG = "#ef4444"
HOVER_ACCENT = "#fcd34d"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CATALOG_PATH = os.path.join(BASE_DIR, "catalog.json")
ASSETS = os.path.join(BASE_DIR, "assets")
SOUNDS_DIR = os.path.join(ASSETS, "sounds")

def center_window(root, w=1200, h=800):
    # center the window on screen
    root.update_idletasks()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    x = int((sw / 2) - (w / 2))
    y = int((sh / 2) - (h / 2))
    root.geometry(f"{w}x{h}+{x}+{y}")

class NoiseApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Isaiah's Noise Machine")
        self.configure(bg=APP_BG)
        center_window(self, 1200, 800)
        self.minsize(980, 600)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TButton", font=("Segoe UI", 10), padding=6, borderwidth=0)
        style.map("TButton", background=[("active", HOVER_ACCENT)])
        style.configure("TScale", troughcolor="#111827", background=ACCENT)
        style.configure("TCombobox", fieldbackground=CARD_BG, background=CARD_BG, foreground=TEXT)

        if not os.path.exists(CATALOG_PATH):
            messagebox.showerror("Missing catalog", f"catalog.json not found at {CATALOG_PATH}")
            self.destroy()
            return
        self.catalog = load_catalog(CATALOG_PATH)
        self._prune_catalog()

        self.engine = AudioEngine(master_gain=0.8)
        self.mixer_state = MixerState(self.catalog)

        self._waveforms = {}

        self._build_ui()

    def _build_ui(self):
        # main layout split left and right
        main = tk.Frame(self, bg=APP_BG)
        main.pack(fill="both", expand=True)

        self.left = tk.Frame(main, bg=LEFT_BG, width=320)
        self.left.pack(side="left", fill="y")
        self.left.pack_propagate(False)

        tk.Label(self.left, text="🎵 Categories", bg=LEFT_BG, fg=TEXT, font=("Segoe UI Semibold", 15)).pack(pady=(18,8), anchor="w", padx=14)

        lib_cont = tk.Frame(self.left, bg=LEFT_BG)
        lib_cont.pack(fill="both", expand=True, padx=10, pady=(0,12))

        self.lib_canvas = tk.Canvas(lib_cont, bg=LEFT_BG, highlightthickness=0)
        self.lib_frame = tk.Frame(self.lib_canvas, bg=LEFT_BG)
        self.lib_window = self.lib_canvas.create_window((0,0), window=self.lib_frame, anchor="nw")
        self.lib_canvas.pack(side="left", fill="both", expand=True)
        lib_scroll = ttk.Scrollbar(lib_cont, orient="vertical", command=self.lib_canvas.yview)
        lib_scroll.pack(side="right", fill="y")
        self.lib_canvas.configure(yscrollcommand=lib_scroll.set)
        self.lib_frame.bind("<Configure>", lambda e: self._on_frame_configure(self.lib_canvas, self.lib_window, e))
        self.lib_canvas.bind("<Configure>", lambda e: self.lib_canvas.itemconfig(self.lib_window, width=e.width))

        for sid, meta in sorted(self.catalog.items(), key=lambda x: x[1].get("name", "")):
            self._make_category_row(self.lib_frame, sid, meta)

        self.lib_canvas.update_idletasks()
        self.lib_canvas.itemconfig(self.lib_window, width=self.lib_canvas.winfo_width())

        self.right = tk.Frame(main, bg=APP_BG)
        self.right.pack(side="right", fill="both", expand=True)

        toolbar = tk.Frame(self.right, bg="#0f1724", height=64)
        toolbar.pack(fill="x")
        toolbar.pack_propagate(False)
        tk.Label(toolbar, text="🌲 Isaiah's Noise Machine", bg="#0f1724", fg=ACCENT, font=("Segoe UI", 16, "bold")).pack(side="left", padx=16)

        self._hidden = False
        self.hide_btn = tk.Button(toolbar, text="Hide Sounds & Mixer", bg=CARD_BG, fg=TEXT, relief="flat", font=("Segoe UI", 10), width=18, command=self._toggle_hide)
        self.hide_btn.pack(side="right", padx=10, pady=10)

        self.play_btn = tk.Button(toolbar, text="▶ Play", bg=ACCENT, fg="black", relief="flat", font=("Segoe UI", 10, "bold"), width=10, command=self.toggle_play)
        self.play_btn.pack(side="right", padx=10, pady=10)

        tk.Button(toolbar, text="💾 Save Preset", bg=CARD_BG, fg=TEXT, relief="flat", font=("Segoe UI", 10), width=12, command=self.save_preset).pack(side="right", padx=10, pady=10)
        tk.Button(toolbar, text="⏹ Stop All", bg=CARD_BG, fg=TEXT, relief="flat", font=("Segoe UI", 10), width=10, command=self.stop_all).pack(side="right", padx=10, pady=10)

        self.mix_cont = tk.Frame(self.right, bg=APP_BG)
        self.mix_cont.pack(fill="both", expand=True, padx=16, pady=12)
        self.mix_canvas = tk.Canvas(self.mix_cont, bg=APP_BG, highlightthickness=0)
        self.cards = tk.Frame(self.mix_canvas, bg=APP_BG)
        self.mix_window = self.mix_canvas.create_window((0,0), window=self.cards, anchor="nw")
        self.mix_canvas.pack(side="left", fill="both", expand=True)
        self.mix_canvas.configure(yscrollcommand=lambda *args: None)
        self.cards.bind("<Configure>", lambda e: self._on_frame_configure(self.mix_canvas, self.mix_window, e))
        self.mix_canvas.bind("<Configure>", lambda e: self.mix_canvas.itemconfig(self.mix_window, width=e.width))
        self.mix_canvas.update_idletasks()
        self.mix_canvas.itemconfig(self.mix_window, width=self.mix_canvas.winfo_width())

        bottom = tk.Frame(self.right, bg="#0f1722", height=56)
        bottom.pack(fill="x", side="bottom")
        bottom.pack_propagate(False)
        tk.Label(bottom, text="Master Volume", bg="#0f1722", fg=MUTED).pack(side="left", padx=16)
        self.master_var = tk.DoubleVar(value=80)
        mv = ttk.Scale(bottom, from_=0, to=100, orient="horizontal", length=300, command=self._on_master_change, variable=self.master_var)
        mv.pack(side="left", padx=(6,8))
        self.master_label = tk.Label(bottom, text="80%", bg="#0f1722", fg=MUTED)
        self.master_label.pack(side="left")
        self.status_label = tk.Label(bottom, text="", bg="#0f1722", fg=MUTED)
        self.status_label.pack(side="right", padx=12)

        self._install_local_mousewheel(self.lib_canvas)
        self._install_local_mousewheel(self.mix_canvas)

    # helper methods
    def _on_frame_configure(self, canvas, window_id, event):
        canvas.configure(scrollregion=canvas.bbox("all"))
        w = canvas.winfo_width()
        if w > 10:
            canvas.itemconfig(window_id, width=w)

    def _install_local_mousewheel(self, canvas_widget):
        # bind mousewheel only while cursor inside canvas
        def _bind(ev):
            canvas_widget.bind_all("<MouseWheel>", on_mousewheel, add="+")
            canvas_widget.bind_all("<Button-4>", on_mousewheel, add="+")
            canvas_widget.bind_all("<Button-5>", on_mousewheel, add="+")
        def _unbind(ev):
            canvas_widget.unbind_all("<MouseWheel>")
            canvas_widget.unbind_all("<Button-4>")
            canvas_widget.unbind_all("<Button-5>")
        def on_mousewheel(event):
            if event.delta:
                canvas_widget.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                if event.num == 4:
                    canvas_widget.yview_scroll(-3, "units")
                elif event.num == 5:
                    canvas_widget.yview_scroll(3, "units")
        canvas_widget.bind("<Enter>", _bind)
        canvas_widget.bind("<Leave>", _unbind)

    def _make_category_row(self, parent, sid, meta):
        card = tk.Frame(parent, bg=CARD_BG)
        card.pack(fill="x", padx=8, pady=6, ipady=6)
        tk.Label(card, text=meta.get("name", sid), bg=CARD_BG, fg=TEXT, font=("Segoe UI", 11, "bold")).pack(side="left", padx=10)
        btn = tk.Button(card, text="Add", bg=ACCENT, fg="black", relief="flat", width=8, command=lambda s=sid: self.add_sound(s))
        btn.pack(side="right", padx=10)
        btn.bind("<Enter>", lambda e: btn.config(bg=HOVER_ACCENT))
        btn.bind("<Leave>", lambda e: btn.config(bg=ACCENT))

    # create card for mixer track
    def _create_card(self, track):
        meta = self.catalog[track.sound_id]
        card = tk.Frame(self.cards, bg=CARD_BG)
        card.pack(fill="x", padx=10, pady=10, ipady=6)

        header = tk.Frame(card, bg=CARD_BG)
        header.pack(fill="x", padx=12, pady=(6,6))
        tk.Label(header, text=meta.get("name", ""), bg=CARD_BG, fg=TEXT, font=("Segoe UI", 13, "bold")).pack(side="left")

        rm_btn = tk.Button(header, text="✖ Remove", bg=REMOVE_BG, fg="white", relief="flat", command=lambda s=track.sound_id, w=card: self._remove_card(s, w))
        rm_btn.pack(side="right", padx=6)
        rm_btn.bind("<Enter>", lambda e: rm_btn.config(bg="#dc2626"))
        rm_btn.bind("<Leave>", lambda e: rm_btn.config(bg=REMOVE_BG))

        var_frame = tk.Frame(card, bg=CARD_BG)
        var_frame.pack(fill="x", padx=12, pady=(6,8))
        tk.Label(var_frame, text="Variant:", bg=CARD_BG, fg=MUTED).pack(side="left", padx=(0,8))

        btn_container = tk.Frame(var_frame, bg=CARD_BG)
        btn_container.pack(side="left", fill="x", expand=True)

        var_buttons = {}
        var_ids = [v["id"] for v in meta.get("variations", [])]

        def select_variant(new_var_id, bwidget):
            old = track.current_variation_id
            if new_var_id == old:
                return
            for bid, b in var_buttons.items():
                b.config(relief="raised", bg=CARD_BG, fg=TEXT)
            bwidget.config(relief="sunken", bg=ACCENT, fg="black")
            if hasattr(self.engine, "crossfade"):
                try:
                    self.engine.crossfade(track.channel_index, old, new_var_id, ms=220)
                except Exception:
                    try:
                        self.engine.play(track.sound_id, new_var_id, channel=track.channel_index, fade_in_ms=120)
                    except Exception:
                        pass
            track.current_variation_id = new_var_id

        for vid in var_ids:
            b = tk.Button(btn_container, text=vid.split("_")[-1], width=6, height=1, bg=CARD_BG, fg=TEXT, relief="raised")
            b.configure(command=lambda v=vid, bw=b: select_variant(v, bw))
            b.pack(side="left", padx=4, pady=2)
            var_buttons[vid] = b

        cur = track.current_variation_id
        if cur in var_buttons:
            var_buttons[cur].config(relief="sunken", bg=ACCENT, fg="black")

        lvl = tk.Label(card, text=f"Level: {int(track.volume * 4) + 1}", bg=CARD_BG, fg=MUTED)
        lvl.pack(anchor="w", padx=16)
        vol_var = tk.DoubleVar(value=track.volume * 100)

        def on_vol(_=None):
            v = vol_var.get() / 100.0
            self.mixer_state.set_volume(track.sound_id, v)
            try:
                self.engine.set_channel_volume(track.channel_index, self.mixer_state.effective_volume(track) * self.engine.master_gain)
            except Exception:
                pass
            lvl.config(text=f"Level: {int(v * 4) + 1}")

        s = ttk.Scale(card, from_=0, to=100, orient="horizontal", length=520, variable=vol_var, command=on_vol)
        s.pack(padx=16, pady=(6,8))

        wf = WaveformCanvas(card, width=520, height=80, bg=CARD_BG)
        wf.pack(fill="x", padx=12, pady=(6,10))
        cur = track.current_variation_id
        wav_path = None
        if cur:
            parts = cur.rsplit("_", 1)
            if len(parts) == 2:
                idx = parts[-1]
                candidate = os.path.join(SOUNDS_DIR, track.sound_id, f"{track.sound_id}_{idx}.wav")
                if os.path.exists(candidate):
                    wav_path = candidate
        wf.load(wav_path)
        self._waveforms[track.sound_id] = wf

        try:
            if self.is_playing():
                wf.start(track, self)
        except Exception:
            pass

    # core methods
    def add_sound(self, sid):
        if self.mixer_state.has(sid):
            self._set_status(f"'{self.catalog[sid].get('name', sid)}' is already active")
            return
        track = self.mixer_state.add(sid)
        self._create_card(track)
        # do not start playback automatically to honor quiet start
        try:
            # preparing engine but not playing yet
            self.engine._load(track.current_variation_id)
            self.engine.set_channel_volume(track.channel_index, self.mixer_state.effective_volume(track) * self.engine.master_gain)
        except Exception:
            pass

        wf = self._waveforms.get(sid)
        if wf:
            wf.start(track, self)

    def _remove_card(self, sid, widget):
        t = self.mixer_state.tracks.get(sid)
        if t:
            try:
                self.engine.stop_channel(t.channel_index)
            except Exception:
                pass
        self.mixer_state.remove(sid)
        wf = self._waveforms.pop(sid, None)
        if wf:
            try:
                wf.stop()
            except Exception:
                pass
        widget.destroy()

    def _on_master_change(self, _=None):
        v = self.master_var.get() / 100.0
        self.master_label.config(text=f"{int(self.master_var.get())}%")
        try:
            self.engine.set_master(v)
            for sid, t in self.mixer_state.tracks.items():
                self.engine.set_channel_volume(t.channel_index, self.mixer_state.effective_volume(t) * self.engine.master_gain)
        except Exception:
            pass

    def is_playing(self):
        return self.play_btn.cget("text") == "⏸ Pause"

    def toggle_play(self):
        # toggle between playing and paused states
        if not hasattr(self.engine, "play"):
            messagebox.showinfo("Audio", "pygame not installed audio disabled")
            return

        if self.is_playing():
            # currently playing → pause
            self.play_btn.config(text="▶ Play", bg=ACCENT, fg="black")
            try:
                self.engine.pause_all()
            except Exception:
                pass
            for sid, wf in self._waveforms.items():
                try:
                    wf.stop()
                except Exception:
                    pass
        else:
            # currently paused → resume
            self.play_btn.config(text="⏸ Pause", bg="#f97316", fg="black")
            for sid, t in self.mixer_state.tracks.items():
                try:
                    # resume or restart playback
                    self.engine.play(
                        t.sound_id,
                        t.current_variation_id,
                        channel=t.channel_index,
                        fade_in_ms=120
                    )
                    self.engine.set_channel_volume(
                        t.channel_index,
                        self.mixer_state.effective_volume(t) * self.engine.master_gain
                    )
                except Exception:
                    pass

            # re-start waveform animation for all active tracks
            for sid, t in self.mixer_state.tracks.items():
                wf = self._waveforms.get(sid)
                if wf:
                    try:
                        wf.start(t, self)
                    except Exception:
                        pass

    def stop_all(self):
        try:
            self.engine.stop_all()
        except Exception:
            pass
        for wf in list(self._waveforms.values()):
            try:
                wf.stop()
            except Exception:
                pass

    def _prune_catalog(self):
        # filter catalog to only include variations that exist on disk
        removed = []
        for sid in list(self.catalog.keys()):
            meta = self.catalog[sid]
            good = []
            for v in meta.get("variations", []):
                parts = v.get("id", "").rsplit("_", 1)
                if len(parts) != 2:
                    continue
                idx = parts[-1]
                wav = os.path.join(SOUNDS_DIR, sid, f"{sid}_{idx}.wav")
                if os.path.exists(wav):
                    good.append(v)
                else:
                    print("[prune] missing", wav)
            if good:
                meta["variations"] = good
            else:
                del self.catalog[sid]
                removed.append(sid)
        if removed:
            print("Catalog pruned removed:", removed)

    def save_preset(self):
        preset = {sid: {"variation": t.current_variation_id, "volume": t.volume} for sid, t in self.mixer_state.tracks.items()}
        out = os.path.join(BASE_DIR, "last_preset.json")
        try:
            with open(out, "w", encoding="utf-8") as f:
                json.dump(preset, f, indent=2)
            self._set_status(f"Saved preset to {out}")
        except Exception as e:
            messagebox.showerror("Save error", f"Could not save preset {e}")

    def _set_status(self, text, timeout=3000):
        self.status_label.config(text=text)
        if timeout:
            try:
                self.after_cancel(getattr(self, "_status_after", ""))
            except Exception:
                pass
            self._status_after = self.after(timeout, lambda: self.status_label.config(text=""))

    def _toggle_hide(self):
        # hide or show the categories and mixer and optionally show visualizer
        if self._hidden:
            # Unhide — destroy visualizer and explanation
            if hasattr(self, "vis_frame") and self.vis_frame:
                try:
                    self.vis_frame.destroy()
                except Exception:
                    pass
                self.vis_frame = None

            if hasattr(self, "expl_frame") and self.expl_frame:
                try:
                    self.expl_frame.destroy()
                except Exception:
                    pass
                self.expl_frame = None

            # restore UI
            self.left.pack(side="left", fill="y")
            self.mix_cont.pack(fill="both", expand=True, padx=16, pady=12)
            self.hide_btn.config(text="Hide Sounds & Mixer")
            self._hidden = False

        else:
            # Hide UI and show visualizer
            self.left.pack_forget()
            self.mix_cont.pack_forget()
            self._build_visualizer()
            self.hide_btn.config(text="Unhide")
            self._hidden = True

    def _build_visualizer(self):
        # create matplotlib visualizer view
        if hasattr(self, "vis_frame") and self.vis_frame:
            try:
                self.vis_frame.destroy()
            except Exception:
                pass
        self.vis_frame = tk.Frame(self.right, bg=APP_BG)
        self.vis_frame.pack(fill="both", expand=True, padx=16, pady=12)

        tracks = list(self.mixer_state.tracks.values())
        if not tracks:
            tk.Label(self.vis_frame, text="No active sounds to plot", bg=APP_BG, fg=MUTED, font=("Segoe UI", 14)).pack(
                expand=True)
            return

        vis = Visualizer(self.vis_frame)
        vis.pack(fill="both", expand=True)

        def read_wav_for_track(track):
            vid = getattr(track, "current_variation_id", "")
            parts = vid.rsplit("_", 1)
            if len(parts) == 2:
                candidate = os.path.join(SOUNDS_DIR, track.sound_id, f"{track.sound_id}_{parts[-1]}.wav")
                if os.path.exists(candidate):
                    return candidate
            return None

        vis.plot_tracks(tracks, self.catalog, read_wav_for_track)

        explanation = (
            "Each graph shows the sound wave the X-axis is time, "
            "and the Y-axis is amplitude how strong the signal is at each moment. "
        )

        if hasattr(self, "expl_frame") and self.expl_frame:
            try:
                self.expl_frame.destroy()
            except Exception:
                pass

        self.expl_frame = tk.Frame(self.right, bg=APP_BG)
        self.expl_frame.pack(fill="x", side="bottom", pady=(4, 10))
        tk.Label(
            self.expl_frame,
            text=explanation,
            bg=APP_BG,
            fg=MUTED,
            wraplength=900,
            justify="left",
            font=("Segoe UI", 10)
        ).pack(fill="x", padx=16)
