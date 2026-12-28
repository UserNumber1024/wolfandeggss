"""Acoustic-style score rendered offline for the web pilot."""
from functools import lru_cache

import numpy as np

from wolfeggs.audio import music
from wolfeggs.audio.synth import SAMPLE_RATE as SR


@lru_cache(maxsize=256)
def voice(kind, hz):
    # Slightly stretched partials decay independently as a string rings out.
    length, attack, decay, ratios, levels = {
        "string": (1.45, .004, 3.3, (1, 2.001, 3.005, 4.012, 5.024), (1, .52, .23, .12, .09)),
        "bass": (1.1, .009, 3.5, (1, 2.002, 3.006, 4.014), (1, .63, .22, .09)),
        "wood": (.85, .003, 5, (1, 3.96, 9.18), (1, .35, .1)),
        "bell": (1.9, .009, 2.2, (1, 2.01, 3.98, 5.42), (1, .22, .15, .12)),
        "keys": (1.65, .015, 2.5, (1, 1.998, 3.004, 4.03), (1, .24, .12, .09)),
    }[kind]
    t = np.arange(int(length * SR)) / SR
    phase = 2*np.pi*hz*(t + .00023*(1-np.exp(-42*t)))
    signal = sum(a*np.sin(phase*r)*np.exp(-decay*(1+i*.92)*t)
                 for i, (a, r) in enumerate(zip(levels, ratios)))
    if kind in ("string", "bass"):
        signal += .035*np.random.default_rng(int(hz)).normal(size=len(t))*np.exp(-150*t)
    return (signal * (1-np.exp(-t/attack)) * np.minimum(1, (length-t)*18)).astype("f")


@lru_cache(maxsize=1)
def brushes():
    t = np.arange(int(.32*SR))/SR
    noise = np.random.default_rng(42).normal(size=len(t))
    drum = np.sin(2*np.pi*(73*t - 1.1*np.exp(-66*t)))*np.exp(-16*t)
    brush = np.convolve(noise, np.ones(8)/4, "same")*np.exp(-22*t)
    shake = np.diff(noise, prepend=0)*np.exp(-45*t)
    return tuple((v*(1-np.exp(-500*t))).astype("f") for v in (drum, brush, shake))


def compose(stage, wave, seed, boss):
    plan = music._plan(stage, wave, seed)
    root = music._ROOTS[music.STAGE_THEMES[stage][0]]
    mode = plan["mode"]
    rng = np.random.default_rng(seed + wave)
    step = music.samples_per_step(stage)
    n = step * music.STEPS
    tracks = {k: np.zeros(n, "f") for k in ("bass", "drums", "lead", "harmony", "sparkle")}

    def play(track, at, sound, level):
        # Swing the offbeats and wrap note tails through the loop point.
        swing = .23 if at % 4 == 2 else 0
        start = int((at+swing)*step + rng.uniform(-.006, .006)*SR) % n
        count = min(n-start, len(sound))
        volume = level*rng.uniform(.91, 1.07)
        tracks[track][start:start+count] += volume*sound[:count]
        if count < len(sound):
            tracks[track][:len(sound)-count] += volume*sound[count:]

    def note(track, at, instrument, degree, level):
        hz = music._freq(root, music._semi(mode, degree))
        play(track, at, voice(instrument, hz), level)

    # Call and response. Leave space between phrases for the game's cues.
    phrases = (
        ((0, 0), (3, 2), (6, 4), (10, 5), (12, 4)),
        ((2, 2), (4, 4), (8, 2), (10, 1), (12, 0)),
        ((0, 4), (6, 2), (8, 0), (14, 1)),
        ((0, 2), (4, 1), (6, 0), (10, -1), (12, 0)),
        ((0, 0), (2, 1), (4, 2), (8, 4), (11, 2)),
        ((0, 4), (3, 5), (6, 4), (8, 2)),
    )
    lead = ("keys", "wood", "string", "keys", "bell")[stage]
    kick, brush, shaker = brushes()
    for bar, chord in enumerate(plan["chords"]):
        start = bar*16
        section = plan["sections"][bar]
        base = chord if chord < 4 else chord-7
        idx = (wave + (2 if boss else 0) + (section == "B")) % len(phrases)
        motif = phrases[idx if bar%2 == 0 else (idx+1)%len(phrases)]
        if bar%4 == 3:
            motif = ((0, 4), (4, 2), (8, 0))
        for beat, offset in motif:
            note("lead", start+beat, lead, base+offset+7, .255 if beat%4 == 0 else .19)
        bass = chord-14
        note("bass", start, "bass", bass, .27)
        note("bass", start+8, "bass", bass+4, .21)
        if boss or bar%4 == 2:
            note("bass", start+14, "bass", bass+2, .14)
        for beat in (0, 6, 10):
            for i, delta in enumerate((0, 2, 4)):
                note("harmony", start+beat+i*.105, "string", base+delta, .16 if beat == 0 else .095)
        for beat in (2, 10, 14):
            note("sparkle", start+beat, "bell", base+int(rng.choice([7, 9, 11])), .13)
        for beat in ((0, 4, 8, 12) if boss else (0, 8)):
            play("drums", start+beat, kick, .24)
        for beat in (4, 12):
            play("drums", start+beat, brush, .15)
        for beat in range(2, 16, 4):
            play("drums", start+beat, shaker, .04)
    for name in ("lead", "harmony", "sparkle"):
        dry = tracks[name].copy()
        for delay, gain in ((.043, .095), (.081, .07), (.137, .055), (.206, .04), (.311, .028)):
            tracks[name] += np.roll(dry, int(delay*SR))*gain
    full = tracks["bass"]*.75 + tracks["lead"]*.68 + tracks["harmony"]*.55 + tracks["drums"]*.5
    tracks["slow"] = np.repeat(full[:n//2], 2)
    return tracks


def ending(result):
    out = np.zeros(2*SR, "f")
    for i, degree in enumerate((0, 4, 7, 12, 16) if result == "victory" else (7, 3, 2, -5)):
        for kind, shift, level in (("string", 0, .24), ("keys", -12, .18)):
            music._place(out, voice(kind, music._freq(261.63, degree+shift))*level, int(i*.16*SR))
    return out
