#!/usr/bin/env python3
"""Generate ISOMETRIFY's original soundtrack + synthesized sound effects.

Everything here is synthesized from scratch with numpy (no samples): three
seamless music loops and a set of SFX.  Kenney's CC0 foley lives next to these
files in assets/audio/sfx/ (see assets/audio/LICENSES.md for the source list).

Usage:
    python3 tools/generate_audio.py            # writes assets/audio/*.ogg
    python3 tools/generate_audio.py --wav      # keep WAV instead of OGG

Requires numpy; uses ffmpeg for OGG encoding if available, otherwise writes WAV.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
import wave

import numpy as np

SR = 44100
RNG = np.random.default_rng(2024)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT_DIR = os.path.join(ROOT, "assets", "audio")

_PC = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def n(name: str) -> int:
    """Note name -> MIDI number (e.g. 'C4' -> 60, 'F#3' -> 54)."""
    pc = _PC[name[0]]
    i = 1
    if i < len(name) and name[i] in "#b":
        pc += 1 if name[i] == "#" else -1
        i += 1
    return 12 * (int(name[i:]) + 1) + pc


def mfreq(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def _t(dur):
    return np.arange(int(round(dur * SR)), dtype=np.float64) / SR


def env_ar(nsamp, attack, release, sustain=1.0):
    e = np.full(nsamp, sustain, dtype=np.float64)
    a = min(nsamp, int(attack * SR))
    r = min(nsamp, int(release * SR), nsamp - a)
    if a > 0:
        e[:a] *= np.linspace(0.0, 1.0, a) ** 0.75
    if r > 0:
        e[-r:] *= np.linspace(1.0, 0.0, r) ** 1.4
    return e


# ----------------------------------------------------------------------------
# Instruments
# ----------------------------------------------------------------------------
def pluck(freq, dur, amp=1.0, bright=1.0):
    """Mellow marimba / pluck used for arpeggios."""
    t = _t(dur)
    d = max(dur, 0.05)
    env = np.exp(-t * (5.4 / d))
    a = min(len(t), int(0.004 * SR))
    env[:a] *= np.linspace(0.0, 1.0, a)
    sig = (0.62 * np.sin(2 * np.pi * freq * t)
           + 0.24 * np.sin(2 * np.pi * 2 * freq * t + 0.2) * np.exp(-t * 9.0 / d)
           + 0.11 * np.sin(2 * np.pi * 3.01 * freq * t) * np.exp(-t * 14.0 / d)
           + 0.05 * np.sin(2 * np.pi * 4.2 * freq * t) * np.exp(-t * 20.0 / d))
    click = RNG.standard_normal(len(t)) * np.exp(-t * 900.0) * 0.045 * bright
    return amp * (sig + click) * env


def musicbox(freq, dur, amp=1.0):
    t = _t(dur)
    d = max(dur, 0.05)
    env = np.exp(-t * (4.6 / d))
    a = min(len(t), int(0.003 * SR))
    env[:a] *= np.linspace(0.0, 1.0, a)
    sig = (0.75 * np.sin(2 * np.pi * freq * t)
           + 0.18 * np.sin(2 * np.pi * 2.76 * freq * t) * np.exp(-t * 6.0 / d)
           + 0.09 * np.sin(2 * np.pi * 5.4 * freq * t) * np.exp(-t * 11.0 / d))
    return amp * sig * env


def bass(freq, dur, amp=1.0, bite=0.30):
    t = _t(dur)
    env = env_ar(len(t), 0.012, min(0.18, dur * 0.5), 0.86)
    env *= 0.42 + 0.58 * np.exp(-t * 1.8 / max(dur, 0.1))
    sig = (0.72 * np.sin(2 * np.pi * freq * t)
           + bite * np.sin(2 * np.pi * 2 * freq * t)
           + 0.10 * np.sin(2 * np.pi * 3 * freq * t))
    sig = np.tanh(sig * 1.2) * 0.82
    return amp * sig * env


def pad(freq, dur, amp=1.0, detune=0.003, bright=0.45, attack=0.55, release=0.85):
    t = _t(dur)
    env = env_ar(len(t), min(attack, dur * 0.4), min(release, dur * 0.5), 1.0)

    def wav(f):
        s = np.zeros(len(t))
        for k in range(1, 7):
            s += (bright ** (k - 1)) / k * np.sin(2 * np.pi * f * k * t + 0.13 * k * k)
        return s

    sig = 0.5 * (wav(freq * (1 - detune)) + wav(freq * (1 + detune)))
    lfo = 1.0 + 0.05 * np.sin(2 * np.pi * 0.32 * t + freq * 0.01)
    return amp * sig * env * lfo


def lead(freq, dur, amp=1.0, vib=0.006):
    t = _t(dur)
    env = env_ar(len(t), 0.035, min(0.26, dur * 0.45), 0.84)
    vib_env = np.minimum(1.0, t / 0.22)
    fmod = freq * (1.0 + vib * np.sin(2 * np.pi * 5.3 * t) * vib_env)
    phase = 2 * np.pi * np.cumsum(fmod) / SR
    sig = (0.64 * np.sin(phase) + 0.22 * np.sin(2 * phase) * np.exp(-t * 2.2)
           + 0.09 * np.sin(3 * phase))
    return amp * sig * env


def saw(freq, dur, amp=1.0, cutoff=0.7, attack=0.012):
    t = _t(dur)
    env = env_ar(len(t), attack, min(0.12, dur * 0.4), 0.9)
    sig = np.zeros(len(t))
    for k in range(1, 11):
        if k * freq > 9000:
            break
        g = (1.0 / k) * np.exp(-(k - 1) * (1.0 - cutoff))
        sig += g * np.sin(2 * np.pi * freq * k * t)
    return amp * sig * env


def kick(amp=1.0, dur=0.26, f0=118.0, f1=46.0, decay=13.0):
    t = _t(dur)
    f = f1 + (f0 - f1) * np.exp(-t * 28.0)
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * decay)
    a = min(len(t), int(0.002 * SR))
    env[:a] *= np.linspace(0.0, 1.0, a)
    click = RNG.standard_normal(len(t)) * np.exp(-t * 500.0) * 0.10
    return amp * (np.sin(phase) * env * 0.95 + click)


def shaker(amp=1.0, dur=0.075, decay=62.0):
    t = _t(dur)
    nz = RNG.standard_normal(len(t))
    nz = np.diff(nz, prepend=0.0)
    env = np.exp(-t * decay)
    return amp * nz * env * 0.45


def snare(amp=1.0, dur=0.20):
    t = _t(dur)
    nz = RNG.standard_normal(len(t))
    nz = np.diff(nz, prepend=0.0) * 0.35 + nz * 0.22
    env = np.exp(-t * 23.0)
    body = np.sin(2 * np.pi * 185.0 * t) * np.exp(-t * 30.0) * 0.45
    return amp * (nz * env + body)


def rim(amp=1.0, freq=1150.0, dur=0.05):
    t = _t(dur)
    return amp * np.sin(2 * np.pi * freq * t) * np.exp(-t * 95.0)


# ----------------------------------------------------------------------------
# Loop mixer (circular buffers so tails wrap seamlessly)
# ----------------------------------------------------------------------------
class Bus:
    def __init__(self, length, bpm):
        self.length = length
        self.spb = 60.0 / bpm
        self.buf = np.zeros((length, 2), dtype=np.float64)

    def add(self, start_beat, sig, gain=1.0, pan=0.0):
        if len(sig) > self.length:
            sig = sig[:self.length]
        start = int(round(start_beat * self.spb * SR)) % self.length
        idx = (start + np.arange(len(sig))) % self.length
        gl = gain * np.cos((pan + 1.0) * np.pi / 4.0)
        gr = gain * np.sin((pan + 1.0) * np.pi / 4.0)
        # unique indices per signal (len <= length) -> direct += is safe
        np.add.at(self.buf[:, 0], idx, sig * gl)
        np.add.at(self.buf[:, 1], idx, sig * gr)

    def echo(self, delay_beats, feedback=0.30, repeats=3, mix=1.0, pingpong=True):
        d = int(round(delay_beats * self.spb * SR))
        out = self.buf.copy()
        for r in range(1, repeats + 1):
            shift = (d * r) % self.length
            if pingpong and r % 2 == 1:
                shifted = np.stack([np.roll(self.buf[:, 1], shift), np.roll(self.buf[:, 0], shift)], axis=1)
            else:
                shifted = np.roll(self.buf, shift, axis=0)
            out += shifted * (feedback ** r) * mix
        return out


def finish_track(buf, target_rms=0.105, peak_cap=0.92):
    buf = np.asarray(buf, dtype=np.float64)
    rms = np.sqrt(np.mean(buf ** 2)) + 1e-12
    buf = buf * (target_rms / rms)
    peak = np.max(np.abs(buf)) + 1e-12
    if peak > peak_cap:
        buf = buf * (peak_cap / peak)
    return buf


# ----------------------------------------------------------------------------
# Music: gameplay loop (24 bars @ 102 BPM, C major, cozy & upbeat)
# ----------------------------------------------------------------------------
A_CHORDS = [
    ("C2", ["C3", "G3", "B3", "E4"]),   # Cmaj7
    ("A1", ["A2", "E3", "G3", "C4"]),   # Am7
    ("F2", ["F3", "A3", "C4", "E4"]),   # Fmaj7
    ("G2", ["G3", "B3", "D4", "E4"]),   # G6
    ("C2", ["C3", "G3", "B3", "E4"]),   # Cmaj7
    ("A1", ["A2", "E3", "G3", "C4"]),   # Am7
    ("F2", ["F3", "A3", "C4", "E4"]),   # Fmaj7
    ("G2", ["G3", "B3", "D4", "F4"]),   # G7
]
B_CHORDS = [
    ("F2", ["F3", "A3", "C4", "E4"]),   # Fmaj7
    ("G2", ["G3", "B3", "D4", "G4"]),   # G
    ("E2", ["E3", "G3", "B3", "D4"]),   # Em7
    ("A1", ["A2", "E3", "G3", "C4"]),   # Am7
    ("F2", ["F3", "A3", "C4", "E4"]),   # Fmaj7
    ("G2", ["G3", "B3", "D4", "G4"]),   # G
    ("A1", ["A2", "E3", "G3", "C4"]),   # Am7
    ("G2", ["G3", "B3", "D4", "F4"]),   # G7
]
A_MELODY = [
    ("E5", 0, 1.25), ("G5", 1.25, 0.75), ("A5", 2, 0.9), ("G5", 3, 0.9),
    ("E5", 4, 1.75), ("C5", 6, 0.9), ("D5", 7, 0.9),
    ("A4", 8, 0.9), ("C5", 9, 0.9), ("F5", 10, 1.4), ("E5", 11.5, 0.5),
    ("D5", 12, 1.75), ("B4", 14, 0.9), ("D5", 15, 0.9),
    ("E5", 16, 1.25), ("G5", 17.25, 0.75), ("C6", 18, 0.9), ("B5", 19, 0.9),
    ("A5", 20, 1.75), ("G5", 22, 0.9), ("E5", 23, 0.9),
    ("F5", 24, 0.9), ("E5", 25, 0.9), ("D5", 26, 0.9), ("C5", 27, 0.9),
    ("D5", 28, 1.4), ("B4", 29.5, 0.5), ("G4", 30, 1.75),
]
B_MELODY = [
    ("A5", 0, 0.9), ("C6", 1, 0.9), ("A5", 2, 1.4), ("G5", 3.5, 0.5),
    ("G5", 4, 0.9), ("B5", 5, 0.9), ("D6", 6, 0.9), ("B5", 7, 0.9),
    ("E5", 8, 1.4), ("G5", 9.5, 0.5), ("B5", 10, 1.75),
    ("A5", 12, 0.9), ("G5", 13, 0.9), ("E5", 14, 0.9), ("C5", 15, 0.9),
    ("F5", 16, 0.9), ("A5", 17, 0.9), ("C6", 18, 0.9), ("A5", 19, 0.9),
    ("B5", 20, 1.75), ("D6", 22, 0.9), ("B5", 23, 0.9),
    ("C6", 24, 0.9), ("A5", 25, 0.9), ("G5", 26, 0.9), ("E5", 27, 0.9),
    ("D5", 28, 1.4), ("E5", 29.5, 0.5), ("G5", 30, 1.75),
]


def make_gameplay():
    bpm = 102.0
    bars = 24
    spb = 60.0 / bpm
    length = int(round(bars * 4 * spb * SR))
    pad_b = Bus(length, bpm)
    bass_b = Bus(length, bpm)
    arp_b = Bus(length, bpm)
    lead_b = Bus(length, bpm)
    drum_b = Bus(length, bpm)
    sections = [("A", A_CHORDS, A_MELODY, 0.0), ("B", B_CHORDS, B_MELODY, 0.0),
                ("C", A_CHORDS, A_MELODY, 0.0)]

    for si, (name, chords, melody, _) in enumerate(sections):
        bar0 = si * 8
        for bi, (bass_note, chord) in enumerate(chords):
            beat = (bar0 + bi) * 4
            root = n(bass_note)
            chord_m = [n(c) for c in chord]
            # ---- pad: whole-bar chord, spread across stereo
            pans = (-0.36, -0.12, 0.12, 0.36)
            for ci, m in enumerate(chord_m):
                sig = pad(mfreq(m), 4 * spb * 1.03, amp=1.0, bright=0.42, attack=0.5, release=0.85)
                pad_b.add(beat, sig, gain=0.078, pan=pans[ci])
            # ---- bass pattern
            for b_off, dur_b, off in ((0.0, 1.55, 0), (2.0, 0.62, 0), (2.75, 0.36, 12), (3.5, 0.46, 7)):
                sig = bass(mfreq(root + off), max(0.12, dur_b * spb * 0.96), amp=1.0)
                bass_b.add(beat + b_off, sig, gain=0.34, pan=0.0)
            # ---- arpeggio (8th notes)
            pool = [m + 12 for m in chord_m]
            if name == "A":
                pat = [0, 1, 2, 3, 2, 3, 1, 2]
            elif name == "B":
                pat = [0, 2, 1, 3, 2, 0, 3, 2]
            else:
                pat = [0, 1, 2, 3, 2, 3, 1, 3]
            for k, idx in enumerate(pat):
                m = pool[idx]
                if name == "C" and k == 7 and bi % 2 == 1:
                    m += 12
                sig = pluck(mfreq(m), 0.9 * spb, amp=1.0)
                arp_b.add(beat + k * 0.5, sig, gain=0.20, pan=(-0.28 if k % 2 == 0 else 0.28))
            # ---- percussion
            drum_b.add(beat + 0.0, kick(amp=1.0, dur=0.24, f0=108.0, f1=46.0, decay=15.0), gain=0.30)
            drum_b.add(beat + 2.5, kick(amp=0.8, dur=0.20, f0=100.0, f1=46.0, decay=17.0), gain=0.25)
            for off in (0.5, 1.5, 2.5, 3.5):
                drum_b.add(beat + off, shaker(amp=1.0), gain=0.080, pan=0.22)
            if name == "B":
                for off in (0.75, 1.25, 1.75, 2.25, 2.75, 3.25, 3.75):
                    drum_b.add(beat + off, shaker(amp=0.8, dur=0.05, decay=90.0), gain=0.045, pan=-0.2)
            drum_b.add(beat + 1.0, rim(amp=0.8), gain=0.055, pan=-0.15)
            drum_b.add(beat + 3.0, rim(amp=0.8), gain=0.055, pan=-0.15)
        # ---- lead melody
        lead_gain = {"A": 0.15, "B": 0.20, "C": 0.19}[name]
        for note_name, b_off, dur_b in melody:
            m = n(note_name)
            sig = lead(mfreq(m), dur_b * spb * 0.96, amp=1.0)
            lead_b.add((bar0 * 4) + b_off, sig, gain=lead_gain, pan=0.06)
        # little upper-octave sparkle in the final section
        if name == "C":
            for note_name, b_off, dur_b in melody[::4]:
                sig = musicbox(mfreq(n(note_name) + 12), 0.7, amp=1.0)
                lead_b.add((bar0 * 4) + b_off, sig, gain=0.05, pan=-0.25)

    mix = (pad_b.echo(1.5, 0.22, 2) * 0.9
           + bass_b.buf
           + arp_b.echo(0.75, 0.33, 3)
           + lead_b.echo(0.75, 0.24, 2)
           + drum_b.buf)
    return finish_track(mix)


# ----------------------------------------------------------------------------
# Music: title loop (12 bars @ 88 BPM, calm music-box + pad)
# ----------------------------------------------------------------------------
TITLE_CHORDS = [
    ("A2", ["A3", "E4", "G4", "C5"]),   # Am7
    ("F2", ["F3", "C4", "E4", "A4"]),   # Fmaj7
    ("C3", ["G3", "C4", "E4", "B4"]),   # Cmaj7
    ("G2", ["G3", "B3", "D4", "E4"]),   # G6
    ("A2", ["A3", "E4", "G4", "C5"]),   # Am7
    ("F2", ["F3", "C4", "E4", "A4"]),   # Fmaj7
    ("D3", ["A3", "C4", "F4", "A4"]),   # Dm7
    ("G2", ["G3", "B3", "D4", "F4"]),   # G7
    ("C3", ["G3", "C4", "E4", "B4"]),   # Cmaj7
    ("E2", ["E3", "B3", "D4", "G4"]),   # Em7
    ("F2", ["F3", "C4", "E4", "A4"]),   # Fmaj7
    ("G2", ["G3", "C4", "D4", "F4"]),   # G7sus4
]


def make_title():
    bpm = 88.0
    bars = len(TITLE_CHORDS)
    spb = 60.0 / bpm
    length = int(round(bars * 4 * spb * SR))
    pad_b = Bus(length, bpm)
    bass_b = Bus(length, bpm)
    box_b = Bus(length, bpm)
    spark_b = Bus(length, bpm)
    for bi, (bass_note, chord) in enumerate(TITLE_CHORDS):
        beat = bi * 4
        chord_m = [n(c) for c in chord]
        pans = (-0.4, -0.13, 0.13, 0.4)
        for ci, m in enumerate(chord_m):
            sig = pad(mfreq(m), 4 * spb * 1.06, amp=1.0, bright=0.32, attack=0.95, release=1.2)
            pad_b.add(beat, sig, gain=0.082, pan=pans[ci])
        root = n(bass_note)
        sig = bass(mfreq(root), 4 * spb * 0.92, amp=1.0, bite=0.12)
        bass_b.add(beat, sig, gain=0.20)
        sig = bass(mfreq(root), 2 * spb * 0.9, amp=1.0, bite=0.10)
        bass_b.add(beat + 2.0, sig, gain=0.11)
        # sparse music-box broken chords (one octave up)
        pool = [m + 12 for m in chord_m]
        pattern = [(0.0, 0), (1.0, 2), (1.75, 1), (2.5, 3), (3.25, 2)]
        for k, (off, idx) in enumerate(pattern):
            if bi % 4 == 3 and k >= 4:
                continue
            sig = musicbox(mfreq(pool[idx]), 1.5 * spb, amp=1.0)
            box_b.add(beat + off, sig, gain=0.105, pan=(-0.3 if k % 2 == 0 else 0.3))
        # tiny high sparkle
        if bi % 2 == 1:
            sig = musicbox(mfreq(pool[3] + 12), 0.9, amp=1.0)
            spark_b.add(beat + 3.5, sig, gain=0.036, pan=0.35)
    mix = pad_b.echo(2.0, 0.20, 2) * 0.9 + bass_b.buf + box_b.echo(0.75, 0.36, 4) + spark_b.echo(0.75, 0.3, 3)
    return finish_track(mix, target_rms=0.095)


# ----------------------------------------------------------------------------
# Music: boss loop (16 bars @ 124 BPM, A minor, tense)
# ----------------------------------------------------------------------------
BOSS_CHORDS = [
    ("A2", ["A3", "E4", "A4", "C5"]),
    ("A2", ["A3", "E4", "A4", "C5"]),
    ("F2", ["F3", "C4", "F4", "A4"]),
    ("G2", ["G3", "B3", "D4", "G4"]),
    ("A2", ["A3", "E4", "A4", "C5"]),
    ("F2", ["F3", "C4", "F4", "A4"]),
    ("D2", ["D3", "A3", "D4", "F4"]),
    ("E2", ["E3", "G#3", "B3", "E4"]),
]
BOSS_MELODY = [
    ("A4", 0, 0.9), ("C5", 1, 0.9), ("E5", 2, 1.4), ("D5", 3.5, 0.5),
    ("E5", 4, 1.4), ("C5", 5.5, 0.5), ("A4", 6, 1.75),
    ("A4", 8, 0.9), ("C5", 9, 0.9), ("F5", 10, 1.4), ("E5", 11.5, 0.5),
    ("D5", 12, 1.75), ("B4", 14, 0.9), ("G4", 15, 0.9),
    ("A4", 16, 0.9), ("C5", 17, 0.9), ("E5", 18, 1.4), ("A5", 19.5, 0.5),
    ("G5", 20, 1.4), ("E5", 21.5, 0.5), ("C5", 22, 1.75),
    ("D5", 24, 0.9), ("F5", 25, 0.9), ("A5", 26, 1.4), ("G5", 27.5, 0.5),
    ("E5", 28, 1.4), ("D5", 29.5, 0.5), ("B4", 30, 1.75),
]


def make_boss():
    bpm = 124.0
    loops = 2
    bars = 16
    spb = 60.0 / bpm
    length = int(round(bars * 4 * spb * SR))
    pad_b = Bus(length, bpm)
    bass_b = Bus(length, bpm)
    stab_b = Bus(length, bpm)
    lead_b = Bus(length, bpm)
    drum_b = Bus(length, bpm)
    for lp in range(loops):
        base_bar = lp * 8
        for bi, (bass_note, chord) in enumerate(BOSS_CHORDS):
            beat = (base_bar + bi) * 4
            root = n(bass_note)
            chord_m = [n(c) for c in chord]
            # tense low pad
            for ci, m in enumerate(chord_m):
                sig = pad(mfreq(m), 4 * spb * 1.02, amp=1.0, bright=0.55, attack=0.25, release=0.4)
                pad_b.add(beat, sig, gain=0.040, pan=(-0.3 + ci * 0.2))
            # driving 8th-note bass ostinato
            ost = [0, 0, 12, 0, 0, 7, 0, 12]
            for k, off in enumerate(ost):
                sig = bass(mfreq(root + off), 0.44 * spb, amp=1.0, bite=0.42)
                bass_b.add(beat + k * 0.5, sig, gain=0.30, pan=0.0)
            # off-beat chord stabs
            for off in (0.5, 1.5, 2.5, 3.5):
                for ci, m in enumerate(chord_m):
                    sig = saw(mfreq(m), 0.24 * spb, amp=1.0, cutoff=0.62)
                    stab_b.add(beat + off, sig, gain=0.052, pan=(-0.25 + ci * 0.17))
            # drums
            for off in (0.0, 1.0, 2.0, 3.0):
                drum_b.add(beat + off, kick(amp=1.0, dur=0.21, f0=126.0, f1=48.0, decay=17.0), gain=0.30)
            drum_b.add(beat + 1.0, snare(amp=1.0), gain=0.13)
            drum_b.add(beat + 3.0, snare(amp=1.0), gain=0.13)
            for k in range(8):
                g = 0.075 if k % 2 == 1 else 0.045
                drum_b.add(beat + k * 0.5, shaker(amp=1.0, dur=0.06, decay=78.0), gain=g, pan=0.22)
            if bi in (7, 15):
                for j, off in enumerate((3.0, 3.5, 3.75)):
                    drum_b.add(beat + off, kick(amp=0.85, dur=0.16, f0=150.0 - j * 16, f1=62.0, decay=19.0),
                               gain=0.22, pan=-0.15 + j * 0.15)
        for note_name, b_off, dur_b in BOSS_MELODY:
            m = n(note_name)
            sig = saw(mfreq(m), dur_b * spb * 0.92, amp=1.0, cutoff=0.70, attack=0.02)
            sig = 0.75 * sig + 0.28 * lead(mfreq(m), dur_b * spb * 0.92, amp=1.0)
            lead_b.add(base_bar * 4 + b_off, sig, gain=0.140, pan=0.05)
    mix = (pad_b.buf + bass_b.buf + stab_b.echo(0.5, 0.22, 2) + lead_b.echo(0.75, 0.22, 2)
           + drum_b.buf)
    return finish_track(mix, target_rms=0.115)


# ----------------------------------------------------------------------------
# Synthesized SFX
# ----------------------------------------------------------------------------
def _softclip(x, drive=1.0):
    return np.tanh(x * drive) / np.tanh(drive)


def norm_rms(buf, rms=0.14, peak_cap=0.92):
    buf = np.asarray(buf, dtype=np.float64)
    cur = np.sqrt(np.mean(buf ** 2)) + 1e-12
    buf = buf * (rms / cur)
    pk = np.max(np.abs(buf)) + 1e-12
    if pk > peak_cap:
        buf = buf * (peak_cap / pk)
    return buf


def _stereo(sig):
    return np.stack([sig, sig], axis=1)


def sfx_explosion():
    dur = 0.72
    t = _t(dur)
    nz = RNG.standard_normal(len(t))
    body = np.convolve(nz, np.ones(26) / 26.0, mode="same") * 1.6
    high = np.convolve(nz, np.array([1.0, -1.0]), mode="same") * 0.25
    rumble_f = 46.0 + 90.0 * np.exp(-t * 17.0)
    rumble = np.sin(2 * np.pi * np.cumsum(rumble_f) / SR) * np.exp(-t * 7.5)
    sig = body * np.exp(-t * 9.5) * 2.4 + 0.95 * rumble + high * np.exp(-t * 26.0)
    sig *= np.minimum(1.0, (dur - t) / 0.16)
    return _softclip(sig, 1.4) * 0.85


def sfx_frost():
    dur = 0.66
    t = _t(dur)
    nz = np.diff(RNG.standard_normal(len(t)), prepend=0.0) * np.exp(-t * 10.0) * 0.22
    chimes = np.zeros(len(t))
    for i, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0, 2637.0)):
        st = 0.015 + i * 0.032
        tt = np.clip(t - st, 0.0, None)
        env = np.where(t >= st, np.exp(-tt * 9.0) * (1.0 - np.exp(-tt * 220.0)), 0.0)
        chimes += np.sin(2 * np.pi * f * tt) * env * (0.55 ** i)
    body = 0.10 * np.sin(2 * np.pi * 220.0 * t) * np.exp(-t * 12.0)
    sig = (nz + chimes * 0.55 + body) * np.minimum(1.0, (dur - t) / 0.12)
    return _softclip(sig, 1.1) * 0.8


def sfx_squish(seed, pitch=1.0):
    rng = np.random.default_rng(seed)
    dur = 0.16
    t = _t(dur)
    f = (560.0 * pitch) * np.exp(-t * 12.0) + 120.0 * pitch
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * 21.0) * (1.0 - np.exp(-t * 420.0))
    nz = np.convolve(rng.standard_normal(len(t)), np.ones(5) / 5.0, mode="same") * 0.14
    sig = np.sin(phase) * env + nz * np.exp(-t * 30.0)
    return sig * 0.72


def sfx_spawn():
    dur = 0.20
    t = _t(dur)
    f = 250.0 + 300.0 * (t / dur)
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    sig = np.sin(phase) * env * 0.55 + 0.05 * np.sin(2 * phase) * env
    return sig * 0.6


def sfx_mortar_fire():
    dur = 0.30
    t = _t(dur)
    f = 58.0 + 95.0 * np.exp(-t * 26.0)
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * 17.0)
    nz = np.convolve(RNG.standard_normal(len(t)), np.ones(16) / 16.0, mode="same") * 0.5
    sig = np.sin(phase) * env * 0.95 + nz * np.exp(-t * 22.0)
    return _softclip(sig, 1.2) * 0.75


def sfx_wave_start():
    dur = 1.05
    out = np.zeros(int(dur * SR))
    for nm, st, dd in (("G4", 0.0, 0.17), ("C5", 0.17, 0.17), ("E5", 0.34, 0.55)):
        tt = _t(dd)
        f = mfreq(n(nm))
        env = env_ar(len(tt), 0.015, min(0.16, dd * 0.5), 0.95)
        sig = np.zeros(len(tt))
        for k in range(1, 8):
            sig += (0.72 ** (k - 1) / k) * np.sin(2 * np.pi * f * k * tt * (1.0 + 0.004 * np.sin(2 * np.pi * 5.6 * tt)))
        sig *= env * 0.32
        i = int(st * SR)
        seg = min(len(sig), len(out) - i)
        out[i:i + seg] += sig[:seg]
    tt = _t(0.5)
    thump = np.sin(2 * np.pi * np.cumsum(55.0 + 60.0 * np.exp(-tt * 20.0)) / SR) * np.exp(-tt * 9.0) * 0.35
    out[:len(thump)] += thump
    out *= np.minimum(1.0, (dur - np.arange(len(out)) / SR) / 0.2)
    return _softclip(out, 1.1) * 0.85


def _arp_sfx(notes, spacing=0.08, ring=0.55, amp=0.55, echo=True):
    total = spacing * len(notes) + ring + 0.35
    out = np.zeros((int(total * SR), 2))
    for i, nm in enumerate(notes):
        f = mfreq(n(nm))
        sig = 0.7 * pluck(f, ring, amp=1.0) + 0.35 * musicbox(f, ring, amp=1.0)
        st = int(i * spacing * SR)
        pan = -0.3 + 0.6 * (i / max(1, len(notes) - 1))
        gl = amp * np.cos((pan + 1) * np.pi / 4)
        gr = amp * np.sin((pan + 1) * np.pi / 4)
        out[st:st + len(sig), 0] += sig * gl
        out[st:st + len(sig), 1] += sig * gr
    if echo:
        d = int(0.11 * SR)
        for rep in (1, 2):
            shifted = np.roll(out, d * rep, axis=0)
            out += shifted * (0.3 ** rep) * 0.7
    return np.tanh(out * 1.1) * 0.8


def sfx_wave_clear():
    return _arp_sfx(["C5", "E5", "G5", "C6", "E6"], spacing=0.075, ring=0.5, amp=0.42)


def sfx_victory():
    dur = 2.9
    total = int(dur * SR)
    out = np.zeros((total, 2))
    beat = 0.30
    # chord pad bed: C -> F -> G -> C
    prog = [("C3", ["C4", "E4", "G4"]), ("F2", ["F3", "A3", "C4"]),
            ("G2", ["G3", "B3", "D4"]), ("C3", ["C4", "E4", "G4", "C5"])]
    for i, (bass_nm, chord) in enumerate(prog):
        st = i * beat * 2
        dd = beat * 2.15 if i < 3 else 1.15
        for ci, nm in enumerate(chord):
            sig = pad(mfreq(n(nm)), dd, amp=1.0, bright=0.5, attack=0.05, release=0.3)
            seg = int(st * SR)
            L = min(len(sig), total - seg)
            pan = -0.3 + 0.2 * ci
            out[seg:seg + L, 0] += sig[:L] * 0.16 * np.cos((pan + 1) * np.pi / 4)
            out[seg:seg + L, 1] += sig[:L] * 0.16 * np.sin((pan + 1) * np.pi / 4)
        b_sig = bass(mfreq(n(bass_nm)), dd, amp=1.0, bite=0.2)
        seg = int(st * SR)
        L = min(len(b_sig), total - seg)
        out[seg:seg + L, 0] += b_sig[:L] * 0.3
        out[seg:seg + L, 1] += b_sig[:L] * 0.3
    melody = [("C5", 0.00, 0.16), ("E5", 0.15, 0.16), ("G5", 0.30, 0.16), ("C6", 0.45, 0.40),
              ("A5", 0.90, 0.16), ("C6", 1.05, 0.16), ("F6", 1.20, 0.40),
              ("B5", 1.65, 0.16), ("D6", 1.80, 0.16), ("G6", 1.95, 0.35),
              ("C6", 2.30, 1.10)]
    for nm, st, dd in melody:
        sig = 0.65 * pluck(mfreq(n(nm)), dd + 0.5, amp=1.0) + 0.4 * musicbox(mfreq(n(nm)), dd + 0.5, amp=1.0)
        i = int(st * SR)
        L = min(len(sig), total - i)
        out[i:i + L, 0] += sig[:L] * 0.34
        out[i:i + L, 1] += sig[:L] * 0.34
    # sparkle + soft cymbal-ish noise swell at the end
    for j, nm in enumerate(("G6", "C7", "E7")):
        sig = musicbox(mfreq(n(nm)), 1.0, amp=1.0)
        i = int((2.35 + j * 0.08) * SR)
        L = min(len(sig), total - i)
        out[i:i + L, 0] += sig[:L] * 0.10
        out[i:i + L, 1] += sig[:L] * 0.08
    return finish_track(out, target_rms=0.14, peak_cap=0.9)


def sfx_gameover():
    dur = 2.8
    total = int(dur * SR)
    out = np.zeros((total, 2))
    # descending A minor motif over Am -> F -> Am
    prog = [("A2", ["A3", "C4", "E4"], 0.0, 1.25), ("F2", ["F3", "A3", "C4"], 1.25, 0.85),
            ("A2", ["A3", "C4", "E4", "A4"], 2.05, 0.85)]
    for bass_nm, chord, st, dd in prog:
        for ci, nm in enumerate(chord):
            sig = pad(mfreq(n(nm)), dd * 1.25, amp=1.0, bright=0.38, attack=0.08, release=0.5)
            i = int(st * SR)
            L = min(len(sig), total - i)
            pan = -0.3 + 0.2 * ci
            out[i:i + L, 0] += sig[:L] * 0.18 * np.cos((pan + 1) * np.pi / 4)
            out[i:i + L, 1] += sig[:L] * 0.18 * np.sin((pan + 1) * np.pi / 4)
        bs = bass(mfreq(n(bass_nm)), dd * 1.1, amp=1.0, bite=0.12)
        i = int(st * SR)
        L = min(len(bs), total - i)
        out[i:i + L, 0] += bs[:L] * 0.30
        out[i:i + L, 1] += bs[:L] * 0.30
    melody = [("E5", 0.00, 0.30), ("D5", 0.30, 0.30), ("C5", 0.60, 0.32), ("B4", 0.94, 0.32),
              ("A4", 1.28, 0.55), ("G4", 1.88, 0.30), ("E4", 2.20, 1.05)]
    for nm, st, dd in melody:
        sig = 0.75 * pluck(mfreq(n(nm)), dd + 0.6, amp=1.0, bright=0.6) + 0.25 * lead(mfreq(n(nm)), dd + 0.6, amp=1.0)
        i = int(st * SR)
        L = min(len(sig), total - i)
        out[i:i + L, 0] += sig[:L] * 0.36
        out[i:i + L, 1] += sig[:L] * 0.34
    return finish_track(out, target_rms=0.125, peak_cap=0.88)


def sfx_boss_roar():
    dur = 1.15
    t = _t(dur)
    bend = 1.0 - 0.28 * (t / dur)
    f1 = 62.0 * bend * (1.0 + 0.04 * np.sin(2 * np.pi * 23.0 * t))
    ph1 = 2 * np.pi * np.cumsum(f1) / SR
    ph2 = 2 * np.pi * np.cumsum(f1 * 1.5) / SR
    growl = np.sin(ph1) + 0.6 * np.sin(ph2 + 0.4 * np.sin(2 * np.pi * 31.0 * t)) + 0.35 * np.sin(2 * ph1)
    nz = np.convolve(RNG.standard_normal(len(t)), np.ones(14) / 14.0, mode="same") * 0.7
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur - t) / 0.4) * (0.4 + 0.6 * np.exp(-t * 1.2))
    sig = _softclip((growl * 0.55 + nz * np.exp(-t * 4.5) * 0.6) * env, 1.6)
    return sig * 0.8


def sfx_boss_slain():
    dur = 1.1
    t = _t(dur)
    f = 420.0 * np.exp(-t * 2.2) + 70.0
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 2.4)
    whoop = 0.5 * np.sin(ph) + 0.2 * np.sin(2 * ph)
    sweep = np.concatenate([_arp_sfx(["A5", "E6", "C7"], spacing=0.06, ring=0.5, amp=0.35, echo=True),
                            np.zeros((max(0, int(dur * SR) - int((0.06 * 3 + 0.5 + 0.35) * SR)), 2))])
    sweep = sweep[:int(dur * SR)]
    out = np.stack([whoop * env * 0.8, whoop * env * 0.8], axis=1)
    out[:len(sweep)] += sweep * 0.9
    return np.tanh(out * 1.1) * 0.8


# ----------------------------------------------------------------------------
# Encoding helpers
# ----------------------------------------------------------------------------
def write_audio(path_noext, buf, use_wav=False):
    buf = np.asarray(buf, dtype=np.float64)
    if buf.ndim == 1:
        buf = np.stack([buf, buf], axis=1)
    peak = np.max(np.abs(buf)) + 1e-12
    if peak > 1.0:
        buf = buf / peak
    pcm = np.int16(np.clip(buf, -1.0, 1.0) * 32767.0)
    os.makedirs(os.path.dirname(path_noext), exist_ok=True)
    wav_path = path_noext + ".wav"
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    if use_wav or shutil.which("ffmpeg") is None:
        return wav_path
    ogg_path = path_noext + ".ogg"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-c:a", "libvorbis", "-q:a", "4", ogg_path],
        check=True,
    )
    os.remove(wav_path)
    return ogg_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", action="store_true", help="write WAV instead of OGG")
    ap.add_argument("--only", default=None, help="comma separated subset (music_gameplay,music_title,music_boss,sfx)")
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None
    sfx_dir = os.path.join(OUT_DIR, "sfx")

    def want(key):
        if only is None:
            return True
        if key in only:
            return True
        if "sfx" in only and not key.startswith("music_"):
            return True
        return False

    if want("music_gameplay"):
        print("rendering music_gameplay ...")
        write_audio(os.path.join(OUT_DIR, "music_gameplay"), make_gameplay(), args.wav)
    if want("music_title"):
        print("rendering music_title ...")
        write_audio(os.path.join(OUT_DIR, "music_title"), make_title(), args.wav)
    if want("music_boss"):
        print("rendering music_boss ...")
        write_audio(os.path.join(OUT_DIR, "music_boss"), make_boss(), args.wav)

    if only is None or "sfx" in only:
        print("rendering synthesized sfx ...")
        sfx = {
            "explosion": (sfx_explosion(), 0.240),
            "frost": (sfx_frost(), 0.150),
            "squish_0": (sfx_squish(11, 1.0), 0.120),
            "squish_1": (sfx_squish(29, 0.86), 0.120),
            "spawn": (sfx_spawn(), 0.110),
            "mortar_fire": (sfx_mortar_fire(), 0.165),
            "wave_start": (sfx_wave_start(), 0.160),
            "wave_clear": (sfx_wave_clear(), 0.150),
            "victory": (sfx_victory(), 0.160),
            "gameover": (sfx_gameover(), 0.150),
            "boss_roar": (sfx_boss_roar(), 0.230),
            "boss_slain": (sfx_boss_slain(), 0.160),
        }
        for name, (buf, rms) in sfx.items():
            write_audio(os.path.join(sfx_dir, name), norm_rms(buf, rms), args.wav)
    print("audio generated in", OUT_DIR)


if __name__ == "__main__":
    main()
