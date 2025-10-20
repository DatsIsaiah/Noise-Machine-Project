import os, wave, struct, math, tkinter as tk
from tkinter import Canvas

try:
    import numpy as np
    HAVE_NUMPY = True
except Exception:
    HAVE_NUMPY = False

CARD_BG = "#151b29"
MUTED = "#9ca3af"

def _hsl_to_hex(h, s, l):
    import colorsys
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))

class WaveformCanvas(Canvas):
    def __init__(self, parent, width=300, height=64, bg=CARD_BG, **kwargs):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, **kwargs)
        self.width = width
        self.height = height
        self.samples = []
        self.offsets = []
        self.animating = False
        self._after_id = None
        self.phase = 0.0
        self.track = None
        self.app = None
        self.hue_speed = 0.0025
        self.wave_speed = 2.5

    def load(self, wav_path, points=400):
        # load and downsample waveform for display
        self.delete("all")
        self.samples.clear()
        if not wav_path or not os.path.exists(wav_path):
            self.create_line(4, self.height // 2, self.width - 4, self.height // 2, fill=MUTED, width=2)
            return
        try:
            with wave.open(wav_path, "rb") as wf:
                nframes = wf.getnframes()
                nch = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                frames = wf.readframes(nframes)

            if HAVE_NUMPY:
                dtype = {1: np.uint8, 2: np.int16, 4: np.int32}.get(sampwidth, np.int16)
                data = np.frombuffer(frames, dtype=dtype)

                # ✅ fix: trim to even number of samples for stereo/5.1 etc.
                if nch > 1:
                    data = data[: (len(data) // nch) * nch]
                    data = data.reshape(-1, nch).mean(axis=1)

                data = data.astype(np.float32)
                maxv = np.max(np.abs(data)) or 1.0
                data /= maxv

                # downsample evenly for waveform
                idx = np.linspace(0, len(data) - 1, points).astype(np.int32)
                self.samples = list(data[idx])
            else:
                fmt = "<" + ("h" if sampwidth == 2 else "B") * (nframes * nch)
                vals = struct.unpack(fmt, frames)
                if nch > 1:
                    vals = [sum(vals[i:i + nch]) / nch for i in range(0, len(vals), nch)]
                maxv = max(abs(v) for v in vals) or 1
                step = max(1, len(vals) // points)
                self.samples = [v / maxv for v in vals[::step][:points]]

            # draw waveform line
            self.offsets = [4 + int((i / (len(self.samples) - 1)) * (self.width - 8)) for i in range(len(self.samples))]
            mid = self.height // 2
            amp = (self.height // 2) - 6
            coords = []
            for x, s in zip(self.offsets, self.samples):
                y = mid - int(s * amp)
                coords += [x, y]
            self.create_line(*coords, fill="#2b3440", width=2)

        except Exception as e:
            print("[WaveformCanvas] load error:", e)
            self.create_line(4, self.height // 2, self.width - 4, self.height // 2, fill=MUTED, width=2)

    def start(self, track, app):
        # begin reactive rainbow animation
        self.track = track
        self.app = app
        if not self.animating:
            self.animating = True
            self._anim_loop()

    def stop(self):
        # stop animation and clear overlay
        self.animating = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        self.delete("overlay")

    def _anim_loop(self):
        if not self.animating or not self.samples:
            return
        self.delete("overlay")

        # update phase and color base
        self.phase += self.hue_speed * self.wave_speed
        hue_base = (self.phase * 0.8) % 1.0

        mid = self.height // 2
        amp = (self.height // 2) - 6

        # estimate active volume to scale brightness
        vol_scale = 0.6
        try:
            if self.app and hasattr(self.app, "mixer_state"):
                vol_scale = self.app.mixer_state.effective_volume(self.track)
        except Exception:
            vol_scale = getattr(self.track, "volume", 0.6)
        intensity = 0.3 + vol_scale * 0.7

        # draw animated rainbow bars
        step = max(2, len(self.samples)//60)
        for i in range(0, len(self.samples), step):
            s = self.samples[i]
            x = self.offsets[i]
            height = int(abs(s)*amp*intensity*(0.8+0.4*math.sin(self.phase*4+i*0.1)))
            y0, y1 = mid - height, mid + height
            hue = (hue_base + i/len(self.samples)) % 1.0
            col = _hsl_to_hex(hue, 1.0, 0.55 + 0.2*math.sin(self.phase+i*0.05))
            self.create_line(x, y0, x, y1, fill=col, width=2, tags="overlay")

        self._after_id = self.after(33, self._anim_loop)
