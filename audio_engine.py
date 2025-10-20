import os
import wave
import traceback

try:
    import pygame
    HAVE_PYGAME = True
except Exception:
    HAVE_PYGAME = False

try:
    import numpy as np
    HAVE_NUMPY = True
except Exception:
    HAVE_NUMPY = False

from utils import resource_path

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")
SOUNDS_DIR = os.path.join(ASSETS, "sounds")

class AudioEngine:
    def __init__(self, channels=64, master_gain=0.8):
        # init pygame mixer when available
        self.master_gain = max(0.0, min(1.0, master_gain))
        self.cache = {}
        if HAVE_PYGAME:
            # keep settings similar to original implementation for compatibility
            pygame.mixer.pre_init(44100, -16, 2, 512)
            pygame.mixer.init()
            pygame.mixer.set_num_channels(channels)

    def set_master(self, v):
        # set master gain value
        self.master_gain = max(0.0, min(1.0, v))

    def _load(self, variation_id):
        # load sound into cache given a variation id like rain_1
        if variation_id in self.cache:
            return self.cache[variation_id]
        if not HAVE_PYGAME:
            self.cache[variation_id] = None
            return None
        parts = variation_id.rsplit("_", 1)
        if len(parts) != 2:
            self.cache[variation_id] = None
            return None
        sid, idx = parts
        wav = os.path.join(SOUNDS_DIR, sid, f"{sid}_{idx}.wav")
        if not os.path.exists(wav):
            print("[AudioEngine] missing file:", wav)
            self.cache[variation_id] = None
            return None
        try:
            if HAVE_NUMPY:
                # gentle normalization and smoothing as before
                with wave.open(str(wav), 'rb') as wf:
                    frames = wf.readframes(wf.getnframes())
                    nch = wf.getnchannels()
                    sampw = wf.getsampwidth()
                    dtype = np.int16 if sampw == 2 else np.int8
                    data = np.frombuffer(frames, dtype=dtype)
                    if nch > 1:
                        data = data.reshape(-1, nch)
                    maxv = np.abs(data).max() or 1
                    data = data.astype(np.float32) * (0.9 * np.iinfo(dtype).max / maxv)
                    if data.ndim == 1:
                        kernel = np.ones(7) / 7.0
                        data = np.convolve(data, kernel, mode='same')
                    else:
                        data = np.vstack([np.convolve(data[:,c], np.ones(7)/7.0, mode='same') for c in range(data.shape[1])]).T
                    data = data.astype(dtype)
                    snd = pygame.sndarray.make_sound(data.copy())
                    self.cache[variation_id] = snd
                    return snd
            else:
                snd = pygame.mixer.Sound(str(wav))
                self.cache[variation_id] = snd
                return snd
        except Exception as e:
            print("[AudioEngine] load error:", e)
            traceback.print_exc()
            self.cache[variation_id] = None
            return None

    def play(self, sound_id, variation_id, channel=None, fade_in_ms=150):
        # start playing a variation on the given channel
        if not HAVE_PYGAME:
            return
        snd = self._load(variation_id)
        if snd is None:
            return
        try:
            ch = pygame.mixer.Channel(channel) if channel is not None else pygame.mixer.find_channel(True)
            ch.play(snd, loops=-1, fade_ms=fade_in_ms)
        except Exception as e:
            print("[AudioEngine] play exception:", e)

    def crossfade(self, channel_index, from_var, to_var, ms=200):
        # crossfade by fading out then playing the new variation
        if not HAVE_PYGAME:
            return
        try:
            ch = pygame.mixer.Channel(channel_index)
            if ch.get_busy():
                ch.fadeout(ms)
        except Exception:
            pass
        self.play("", to_var, channel=channel_index, fade_in_ms=ms)

    def set_channel_volume(self, channel_index, vol):
        # set volume on a channel
        if not HAVE_PYGAME:
            return
        try:
            vol = max(0.0, min(1.0, vol))
            pygame.mixer.Channel(channel_index).set_volume(vol)
        except Exception as e:
            print("[AudioEngine] set_channel_volume error:", e)

    def pause_all(self):
        if HAVE_PYGAME:
            pygame.mixer.pause()

    def stop_all(self):
        if HAVE_PYGAME:
            pygame.mixer.stop()

    def stop_channel(self, channel_index):
        if HAVE_PYGAME:
            try:
                pygame.mixer.Channel(channel_index).stop()
            except Exception:
                pass
