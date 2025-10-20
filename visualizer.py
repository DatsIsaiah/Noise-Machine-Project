import tkinter as tk
from tkinter import ttk

try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAVE_MPL = True
except Exception:
    HAVE_MPL = False

# ui colors
APP_BG = "#0b1220"
ACCENT = "#fbbf24"
MUTED = "#9ca3af"
TEXT = "#e6eef8"

class Visualizer(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        # show message if matplotlib missing
        if not HAVE_MPL:
            lbl = tk.Label(self, text="matplotlib not installed install with pip install matplotlib", bg=APP_BG, fg=MUTED)
            lbl.pack(expand=True, fill="both")
            return
        # plot canvas
        self.fig = Figure(figsize=(8, 6), dpi=100, facecolor=APP_BG)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def plot_tracks(self, tracks, catalog, read_wav_func):
        # build one subplot per track + combined at bottom
        if not HAVE_MPL:
            return
        self.fig.clf()
        nplots = len(tracks) + 1 if tracks else 1
        ys_list = []
        t_lengths = []  # durations in seconds for each track (for possible scaling)
        for i, t in enumerate(tracks, start=1):
            ax = self.fig.add_subplot(nplots, 1, i)
            ax.set_facecolor(APP_BG)
            name = catalog[t.sound_id].get("name", t.sound_id)
            wav_path = read_wav_func(t)
            if wav_path:
                try:
                    # request a fixed number of display points (keeps memory & makes mixing easy)
                    x, y, duration = self._read_wav_data(wav_path, points=1600)
                    if x is None or y is None or len(y) == 0:
                        raise ValueError("no audio data")
                    ys_list.append(y)
                    t_lengths.append(duration)
                    # plot using real seconds on x-axis
                    ax.plot(x, y, color=ACCENT, linewidth=0.8)
                    ax.set_xlabel("Time (s)" , color=MUTED, fontsize=8)  # show seconds
                    ax.set_xlim(0, x[-1] if len(x)>0 else 1)
                except Exception as e:
                    print(f"[Visualizer] error reading wav '{wav_path}':", repr(e))
                    ax.text(0.5, 0.5, "error reading wav", color=MUTED, ha="center", va="center", transform=ax.transAxes)
            else:
                ax.text(0.5, 0.5, "missing audio", color=MUTED, ha="center", va="center", transform=ax.transAxes)
            ax.set_ylabel(name, color=TEXT, fontsize=9)
            ax.tick_params(axis='x', colors=MUTED)
            ax.tick_params(axis='y', colors=MUTED)

        # combined waveform plot
        axc = self.fig.add_subplot(nplots, 1, nplots)
        axc.set_facecolor(APP_BG)
        if ys_list:
            try:
                import numpy as np
                # ensure all arrays are same length (they should be points long)
                maxlen = max(len(y) for y in ys_list)
                padded = []
                for y in ys_list:
                    if len(y) < maxlen:
                        pad = np.zeros(maxlen - len(y), dtype=np.float32)
                        padded.append(np.concatenate([y, pad]))
                    else:
                        padded.append(y)
                stack = np.vstack(padded)
                # sum to emulate mix
                s = np.sum(stack, axis=0)
                maxabs = np.max(np.abs(s)) or 1.0
                s = s / maxabs
                # time axis: use the max duration (if we have t_lengths), map 0..duration -> len(s)
                total_seconds = max(t_lengths) if t_lengths else 1.0
                xc = np.linspace(0, total_seconds, len(s))
                axc.plot(xc, s, color="#f97316", linewidth=1.0)
                axc.set_xlabel("Time (s)", color=MUTED, fontsize=8)
                axc.set_xlim(0, total_seconds)
            except Exception as e:
                print("[Visualizer] combine error:", repr(e))
                axc.text(0.5, 0.5, "error combining", color=MUTED, ha="center", va="center", transform=axc.transAxes)
        axc.set_ylabel("Combined", color=TEXT, fontsize=9)
        axc.tick_params(axis='x', colors=MUTED)
        axc.tick_params(axis='y', colors=MUTED)

        self.fig.tight_layout(pad=1.0)
        self.canvas.draw()

    def _read_wav_data(self, path, points=1600):
        """
        Read WAV and return (x_seconds, y_float32, duration_seconds)
        - supports 8/16/24/32-bit PCM
        - downsample by block-averaging to `points` to preserve envelope
        - returns y in range [-1,1], and x in seconds (0..duration)
        """
        try:
            import wave
            import numpy as np
            with wave.open(path, "rb") as wf:
                nframes = wf.getnframes()
                nch = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                framerate = wf.getframerate()
                duration = nframes / float(framerate) if framerate > 0 else 0.0

                # read raw bytes (may be large but we're downsampling after)
                raw = wf.readframes(nframes)
                if nframes == 0 or len(raw) == 0:
                    return None, None, 0.0

                # handle 24-bit manually
                if sampwidth == 3:
                    a = np.frombuffer(raw, dtype=np.uint8)
                    if a.size % 3 != 0:
                        a = a[: (a.size // 3) * 3]
                    a = a.reshape(-1, 3)
                    # pack little-endian bytes into signed 32-bit
                    b = (a[:, 0].astype(np.int32)
                         | (a[:, 1].astype(np.int32) << 8)
                         | (a[:, 2].astype(np.int32) << 16))
                    # sign extend
                    neg_mask = b & 0x800000
                    b = b - (neg_mask << 1)
                    data = b.astype(np.float32)
                else:
                    dtype_map = {1: np.uint8, 2: np.int16, 4: np.int32}
                    dtype = dtype_map.get(sampwidth)
                    if not dtype:
                        raise ValueError(f"unsupported sampwidth: {sampwidth}")
                    data = np.frombuffer(raw, dtype=dtype).astype(np.float32)

                # convert unsigned 8-bit to signed centered values
                if sampwidth == 1:
                    data = data - 128.0

                # stereo -> mono average (safe reshape)
                if nch > 1:
                    try:
                        data = data[: (len(data)//nch)*nch].reshape(-1, nch).mean(axis=1)
                    except Exception:
                        data = data.reshape(-1, nch).mean(axis=1)

                if data.size == 0:
                    return None, None, 0.0

                # normalize amplitude
                maxabs = np.max(np.abs(data)) or 1.0
                data = data / maxabs

                # downsample by block averaging (keeps envelope)
                if len(data) > points and points > 0:
                    block = len(data) // points
                    if block > 1:
                        trim_len = block * points
                        data = data[:trim_len]
                        data = data.reshape(points, block).mean(axis=1)
                    else:
                        # fallback to selecting equi-spaced indices
                        idx = np.linspace(0, len(data) - 1, points).astype(int)
                        data = data[idx]
                else:
                    # if shorter than points, pad with zeros to make consistent length
                    if len(data) < points:
                        pad = np.zeros(points - len(data), dtype=np.float32)
                        data = np.concatenate([data, pad])
                # build time axis in seconds
                x = np.linspace(0, duration, len(data)) if duration > 0 else np.linspace(0, 1, len(data))
                return x.astype(np.float32), data.astype(np.float32), duration
        except Exception as e:
            print(f"[Visualizer] _read_wav_data failed for '{path}':", repr(e))
            return None, None, 0.0
