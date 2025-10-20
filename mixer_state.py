class TrackInstance:
    def __init__(self, sound_id: str, variation_id: str, channel_index: int):
        self.sound_id = sound_id
        self.current_variation_id = variation_id
        self.channel_index = channel_index
        self.volume = 0.75
        self.muted = False
        self.solo = False

class MixerState:
    def __init__(self, catalog: dict):
        # catalog passed in to validate variations
        self.catalog = catalog
        self.tracks = {}
        self._next_channel = 0

    def has(self, sound_id: str) -> bool:
        return sound_id in self.tracks

    def add(self, sound_id: str) -> TrackInstance:
        # add a track instance and allocate a channel
        if self.has(sound_id):
            return self.tracks[sound_id]
        variations = self.catalog.get(sound_id, {}).get("variations", [])
        if not variations:
            raise ValueError("No variations for " + sound_id)
        first = variations[0]["id"]
        ch = self._alloc_channel()
        t = TrackInstance(sound_id, first, ch)
        self.tracks[sound_id] = t
        return t

    def remove(self, sound_id: str):
        if sound_id in self.tracks:
            del self.tracks[sound_id]

    def set_volume(self, sound_id: str, vol: float):
        if sound_id in self.tracks:
            self.tracks[sound_id].volume = max(0.0, min(1.0, vol))

    def remove_all(self):
        self.tracks.clear()

    def resolve_effective_volumes(self, master: float):
        # compute final normalized volumes for all tracks taking mute and solo into account
        any_solo = any(t.solo and not t.muted for t in self.tracks.values())
        out = {}
        for sid, t in self.tracks.items():
            if t.muted:
                eff = 0.0
            elif any_solo:
                eff = master * t.volume if t.solo else 0.0
            else:
                eff = master * t.volume
            out[sid] = max(0.0, min(1.0, eff))
        return out

    def effective_volume(self, track: TrackInstance) -> float:
        vols = self.resolve_effective_volumes(1.0)
        return vols.get(track.sound_id, 0.0)

    def _alloc_channel(self) -> int:
        ch = self._next_channel
        self._next_channel = (self._next_channel + 1) % 64
        return ch
