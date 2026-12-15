"""Background music and sound-effect manager for ISOMETRIFY.

* Music: three seamless loops (title / gameplay / boss) synthesized by
  ``tools/generate_audio.py`` -> ``assets/audio/music_*.ogg``.
* SFX: Kenney CC0 foley (UI clicks, mining, footsteps, coins, glass, metal ...) plus
  original synthesized effects (explosion, frost pulse, slime squish, horns, jingles)
  in ``assets/audio/sfx/``.

If the mixer or the files are unavailable the game simply runs silently.
"""

from __future__ import annotations

import os
import random

import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(HERE, "assets", "audio")
SFX_DIR = os.path.join(AUDIO_DIR, "sfx")

MUSIC_TRACKS = {
    "title": "music_title.ogg",
    "gameplay": "music_gameplay.ogg",
    "boss": "music_boss.ogg",
}

# name -> (files, relative volume, cooldown ms)
SFX_DEFS = {
    "ui_click": (["ui_click.ogg"], 0.55, 30),
    "ui_switch": (["ui_switch.ogg"], 0.55, 40),
    "error": (["error.ogg"], 0.68, 140),
    "confirm": (["confirm.ogg"], 0.68, 120),
    "repair": (["repair.ogg"], 0.68, 120),
    "build": (["build.ogg"], 0.85, 70),
    "sell": (["sell.ogg"], 0.78, 90),
    "mine": (["mine_%d.ogg" % i for i in range(5)], 0.78, 0),
    "deplete": (["deplete.ogg"], 0.85, 120),
    "hit": (["hit.ogg"], 0.50, 55),
    "tower_hit": (["tower_hit.ogg"], 0.58, 110),
    "tower_down": (["tower_down.ogg"], 0.95, 160),
    "core_hit": (["core_hit.ogg"], 0.88, 150),
    "arrow": (["arrow_0.ogg", "arrow_1.ogg"], 0.38, 80),
    "step": (["step_%d.ogg" % i for i in range(5)], 0.34, 0),
    "squish": (["squish_0.ogg", "squish_1.ogg"], 0.70, 55),
    "spawn": (["spawn.ogg"], 0.48, 150),
    "explosion": (["explosion.ogg"], 0.95, 90),
    "frost": (["frost.ogg"], 0.78, 150),
    "mortar_fire": (["mortar_fire.ogg"], 0.78, 90),
    "wave_start": (["wave_start.ogg"], 0.78, 500),
    "wave_clear": (["wave_clear.ogg"], 0.82, 400),
    "victory": (["victory.ogg"], 0.85, 600),
    "gameover": (["gameover.ogg"], 0.85, 600),
    "boss_roar": (["boss_roar.ogg"], 0.82, 900),
    "boss_slain": (["boss_slain.ogg"], 0.88, 500),
}

MUSIC_GAIN = 0.52
SFX_GAIN = 0.74


class Audio:
    MUSIC_GAIN = MUSIC_GAIN

    def __init__(self):
        self.enabled = False
        self.muted = False
        self.current_track = None
        self.music_paths = {}
        self.sfx = {}
        self._cooldowns = {}
        self._last = {}
        self._rng = random.Random(11)
        try:
            if not pygame.get_init():
                return
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self.enabled = pygame.mixer.get_init() is not None
        except Exception:
            self.enabled = False
        if not self.enabled:
            return
        try:
            if pygame.mixer.get_num_channels() < 24:
                pygame.mixer.set_num_channels(24)
        except Exception:
            pass
        self._load()

    def _load(self):
        for track, fn in MUSIC_TRACKS.items():
            path = os.path.join(AUDIO_DIR, fn)
            if os.path.exists(path):
                self.music_paths[track] = path
        for name, (files, vol, cd) in SFX_DEFS.items():
            items = []
            for fn in files:
                path = os.path.join(SFX_DIR, fn)
                if not os.path.exists(path):
                    continue
                try:
                    items.append((pygame.mixer.Sound(path), vol))
                except Exception:
                    pass
            if items:
                self.sfx[name] = items
                self._cooldowns[name] = cd

    # ------------------------------------------------------------------ sfx
    def play(self, name, volume=1.0, cooldown=None):
        if not self.enabled or self.muted:
            return
        items = self.sfx.get(name)
        if not items:
            return
        now = pygame.time.get_ticks()
        cd = self._cooldowns.get(name, 0) if cooldown is None else cooldown
        if cd and now - self._last.get(name, -1000000) < cd:
            return
        snd, base = self._rng.choice(items)
        snd.set_volume(max(0.0, min(1.0, SFX_GAIN * base * volume)))
        snd.play()
        self._last[name] = now

    # ---------------------------------------------------------------- music
    def play_music(self, track, fade_ms=700):
        if not self.enabled or track == self.current_track:
            return
        path = self.music_paths.get(track)
        if path is None:
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(0.0 if self.muted else MUSIC_GAIN)
            pygame.mixer.music.play(-1, fade_ms=fade_ms)
            self.current_track = track
        except Exception:
            self.current_track = None

    def stop_music(self, fade_ms=400):
        if not self.enabled:
            return
        try:
            pygame.mixer.music.fadeout(fade_ms)
        except Exception:
            pass
        self.current_track = None

    # ---------------------------------------------------------------- misc
    def set_music_volume(self, vol):
        if self.enabled and not self.muted:
            try:
                pygame.mixer.music.set_volume(max(0.0, min(1.0, vol)))
            except Exception:
                pass

    def toggle_mute(self):
        self.muted = not self.muted
        if self.enabled:
            try:
                pygame.mixer.music.set_volume(0.0 if self.muted else MUSIC_GAIN)
                if self.muted:
                    pygame.mixer.stop()
            except Exception:
                pass
        return self.muted

    def status(self):
        return {
            "enabled": self.enabled,
            "muted": self.muted,
            "track": self.current_track,
            "tracks": sorted(self.music_paths),
            "sfx": len(self.sfx),
        }
