#!/usr/bin/env python3
"""Original synthesized audio for "Ember Bell" (Defold).

All sounds are generated from scratch with numpy (sines, harmonics, filtered
noise) - no samples, no AI audio. Writes 16-bit mono WAV at 22050 Hz into
../sounds/wav/, a .sound file per sound in ../sounds/, and sounds/sounds.go
(audio_manager + one component per sound). Music loops are built with
wrap-around note placement so they loop seamlessly.
"""
import os
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUNDS = os.path.join(ROOT, "sounds")
WAVDIR = os.path.join(SOUNDS, "wav")
os.makedirs(WAVDIR, exist_ok=True)
SR = 22050
rng = np.random.default_rng(20261220)


def t_axis(dur):
    return np.arange(int(SR * dur)) / SR


def env_exp(n, attack=0.005, decay_tau=0.12):
    t = np.arange(n) / SR
    e = np.exp(-t / decay_tau)
    a = min(n, max(1, int(attack * SR)))
    e[:a] *= np.linspace(0, 1, a)
    return e


def tone(freq, dur, harmonics=((1, 1.0),), decay_tau=0.15, attack=0.005,
         glide_to=None, vibrato=0.0):
    t = t_axis(dur)
    if glide_to is not None:
        f = freq * (glide_to / freq) ** (t / dur)
        phase = 2 * np.pi * np.cumsum(f) / SR
    else:
        phase = 2 * np.pi * freq * t
    if vibrato:
        phase = phase + vibrato * np.sin(2 * np.pi * 6 * t)
    out = np.zeros_like(t)
    for mult, amp in harmonics:
        out += amp * np.sin(mult * phase)
    return out * env_exp(len(t), attack, decay_tau)


def filtered_noise(dur, smooth=24, decay_tau=0.15, attack=0.004):
    n = int(SR * dur)
    x = rng.standard_normal(n + smooth)
    kernel = np.ones(smooth) / smooth
    y = np.convolve(x, kernel, mode="valid")[:n]
    y /= (np.max(np.abs(y)) + 1e-9)
    return y * env_exp(n, attack, decay_tau)


def place(buf, sig, start_s, wrap=False):
    """Add sig into buf at start_s; wrap=True folds overflow to the start
    (used for seamless music loops)."""
    start = int(start_s * SR)
    if wrap:
        idx = (start + np.arange(len(sig))) % len(buf)
        np.add.at(buf, idx, sig)
    else:
        end = min(len(buf), start + len(sig))
        if end > start:
            buf[start:end] += sig[:end - start]
    return buf


def finish(name, buf, peak=0.85, fade_out=0.01):
    if fade_out:  # avoid end-clicks on one-shots; music passes 0 (seamless)
        n = min(len(buf), int(fade_out * SR))
        buf = buf.copy()
        buf[-n:] *= np.linspace(1, 0, n)
    m = np.max(np.abs(buf)) + 1e-9
    buf = buf * (peak / m)
    assert np.max(np.abs(buf)) <= 0.9
    pcm = (buf * 32767).astype(np.int16)
    path = os.path.join(WAVDIR, name + ".wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"{name}.wav: {len(buf) / SR:.2f}s peak={np.max(np.abs(buf)):.2f}")
    return buf


def note_freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def wood_knock(amp=1.0, freq=210):
    """Short hollow wood knock: pitched thump + woody noise burst."""
    buf = np.zeros(int(SR * 0.16))
    place(buf, tone(freq, 0.15, harmonics=((1, 1.0), (2.7, 0.35), (4.1, 0.12)),
                    decay_tau=0.035, glide_to=freq * 0.72, attack=0.002), 0)
    place(buf, filtered_noise(0.05, smooth=14, decay_tau=0.018) * 0.5, 0)
    return buf * amp


# ---------------------------------------------------------------------- sfx
def bell_tone(freq, dur, amp=1.0):
    """Struck bell: inharmonic partials, long decay."""
    parts = ((1, 1.0), (2.02, 0.55), (2.74, 0.38), (3.76, 0.22), (5.4, 0.1))
    return tone(freq, dur, harmonics=parts, decay_tau=dur * 0.32,
                attack=0.002) * amp


def water_splash(dur=0.32, amp=0.7):
    t = t_axis(dur)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return filtered_noise(dur, smooth=40, decay_tau=10.0, attack=0.01) * env * amp


def sfx_click():
    buf = np.zeros(int(SR * 0.09))
    place(buf, tone(880, 0.08, decay_tau=0.02, glide_to=620), 0)
    place(buf, filtered_noise(0.03, smooth=4, decay_tau=0.008) * 0.3, 0)
    finish("sfx_click", buf, 0.7)


def sfx_step():
    """Footstep on wet sand with a little splash."""
    buf = np.zeros(int(SR * 0.34))
    place(buf, water_splash(0.3, 0.85), 0)
    place(buf, tone(150, 0.14, harmonics=((1, 1.0), (2.4, 0.3)),
                    decay_tau=0.04, glide_to=105) * 0.7, 0)
    finish("sfx_step", buf, 0.85)


def sfx_build():
    """Bamboo planks knocked and lashed into a bridge."""
    buf = np.zeros(int(SR * 0.6))
    for i, f in enumerate((340, 290, 380)):
        place(buf, wood_knock(0.9, f), i * 0.11)
    place(buf, filtered_noise(0.2, smooth=60, decay_tau=0.09) * 0.4, 0.3)
    place(buf, wood_knock(0.7, 240), 0.42)
    finish("sfx_build", buf, 0.88)


def sfx_refuse():
    buf = np.zeros(int(SR * 0.36))
    harm = ((1, 1.0), (3, 0.4), (5, 0.18))
    place(buf, tone(138, 0.15, harmonics=harm, decay_tau=0.2, attack=0.004), 0)
    place(buf, tone(124, 0.18, harmonics=harm, decay_tau=0.2, attack=0.004), 0.17)
    finish("sfx_refuse", buf, 0.72)


def sfx_wait():
    """Soft distant tide bell while waiting."""
    buf = np.zeros(int(SR * 0.9))
    place(buf, bell_tone(523, 0.85, 0.55), 0)
    place(buf, water_splash(0.5, 0.3), 0.1)
    finish("sfx_wait", buf, 0.75)


def sfx_undo():
    dur = 0.45
    sig = tone(760, dur, harmonics=((1, 1.0), (2, 0.22)),
               decay_tau=0.16, glide_to=280, attack=0.004)
    whoosh = filtered_noise(dur, smooth=26, decay_tau=0.18, attack=0.01)
    buf = (sig * 0.85 + whoosh * 0.35)[::-1].copy()
    finish("sfx_undo", buf, 0.8)


def sfx_resin():
    """Amber resin chime."""
    buf = np.zeros(int(SR * 0.55))
    place(buf, tone(1318, 0.3, harmonics=((1, 1.0), (2, 0.3)),
                    decay_tau=0.09), 0)
    place(buf, tone(1760, 0.4, harmonics=((1, 1.0), (2, 0.25)),
                    decay_tau=0.12), 0.09)
    finish("sfx_resin", buf, 0.78)


def sfx_refuel():
    """Ember flares up at the brazier."""
    dur = 0.7
    t = t_axis(dur)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.2
    buf = filtered_noise(dur, smooth=90, decay_tau=10.0, attack=0.05) * env
    place(buf, tone(392, 0.5, harmonics=((1, 1.0), (2, 0.2)),
                    decay_tau=0.2, glide_to=587) * 0.35, 0.08)
    finish("sfx_refuel", buf, 0.82)


def sfx_tide():
    """The tide bell tolls: two low bell strokes over water."""
    buf = np.zeros(int(SR * 1.4))
    place(buf, bell_tone(262, 1.3, 0.9), 0)
    place(buf, bell_tone(262, 1.0, 0.6), 0.45)
    place(buf, water_splash(0.9, 0.35), 0.15)
    finish("sfx_tide", buf, 0.85)


def sfx_win():
    """Bell peal as the boats come home."""
    buf = np.zeros(int(SR * 1.8))
    for i, midi in enumerate([62, 66, 69, 74, 78]):
        place(buf, bell_tone(note_freq(midi), 1.2, 0.7), i * 0.16)
    place(buf, bell_tone(note_freq(62), 1.4, 0.8), 0.9)
    place(buf, water_splash(0.8, 0.3), 0.2)
    finish("sfx_win", buf, 0.88)


def sfx_lose():
    buf = np.zeros(int(SR * 1.3))
    place(buf, bell_tone(196, 1.2, 0.8), 0)
    place(buf, tone(147, 0.9, harmonics=((1, 1.0), (2, 0.2)),
                    decay_tau=0.35, glide_to=110) * 0.6, 0.25)
    finish("sfx_lose", buf, 0.82)


def sfx_star():
    buf = np.zeros(int(SR * 0.9))
    for i, midi in enumerate([74, 78, 81, 86, 90]):
        place(buf, bell_tone(note_freq(midi), 0.6, 0.5), i * 0.08)
    finish("sfx_star", buf, 0.8)


def sfx_pause():
    buf = np.zeros(int(SR * 0.3))
    harm = ((1, 1.0), (2, 0.18))
    place(buf, tone(415, 0.14, harmonics=harm, decay_tau=0.06), 0)
    place(buf, tone(311, 0.18, harmonics=harm, decay_tau=0.08), 0.12)
    finish("sfx_pause", buf, 0.68)


# -------------------------------------------------------------------- music
# Original lagoon-dusk progression: Dm9 - Bbmaj7 - Fmaj7 - A7sus,
# one chord per bar. Menu is slow (bell melody + pad + water wash);
# game adds a gentle plucked pattern and soft hand-drum ticks.
CHORDS = [
    (50, [62, 65, 69, 76]),   # Dm9
    (46, [58, 62, 65, 69]),   # Bbmaj7
    (41, [53, 57, 60, 64]),   # Fmaj7
    (45, [57, 62, 64, 67]),   # A7sus colour
]
MELODY_MENU = [74, None, 72, None, 69, None, None, None,
               70, None, 69, None, 65, None, None, None,
               69, None, 72, None, 74, None, None, None,
               76, None, 74, None, 72, None, 69, None,
               74, None, 72, None, 69, None, None, None,
               67, None, 69, None, 65, None, None, None,
               69, None, 72, None, 74, None, None, None,
               72, None, 69, None, 62, None, None, None]
ARP_GAME = [0, 2, 1, 3, 2, 3, 1, 2]


def pad_chord(midis, dur):
    t = t_axis(dur)
    out = np.zeros_like(t)
    for midi in midis:
        f = note_freq(midi)
        for detune in (-4, 0, 4):
            fd = f * 2 ** (detune / 1200)
            out += np.sin(2 * np.pi * fd * t) + 0.25 * np.sin(4 * np.pi * fd * t)
    swell = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.2
    return out / (len(midis) * 3) * swell


def pluck(midi, dur=0.9, amp=0.5, tau=0.28):
    return tone(note_freq(midi), dur,
                harmonics=((1, 1.0), (4, 0.28), (9.2, 0.08)),
                decay_tau=tau, attack=0.003) * amp


def water_wash(total):
    """Looped gentle water: smoothed noise, slow swell, wrap-safe."""
    n = int(SR * total)
    x = rng.standard_normal(n + 400)
    kernel = np.ones(400) / 400
    y = np.convolve(x, kernel, mode="valid")[:n]
    y /= (np.max(np.abs(y)) + 1e-9)
    t = np.arange(n) / SR
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * t / (total / 4) - np.pi / 2)
    return y * swell


def bgm_menu():
    bar = 3.0
    bars = 8
    total = bar * bars
    buf = np.zeros(int(SR * total))
    place(buf, water_wash(total) * 0.16, 0, wrap=True)
    for i in range(bars):
        bass, chord = CHORDS[i % 4]
        start = i * bar
        place(buf, pad_chord(chord, bar * 2) * 0.4, start - bar / 2, wrap=True)
        place(buf, tone(note_freq(bass), bar, harmonics=((1, 1.0), (2, 0.2)),
                        decay_tau=1.6, attack=0.02) * 0.5, start, wrap=True)
        if i % 2 == 0:
            place(buf, bell_tone(note_freq(chord[0] + 12), 2.0, 0.18),
                  start + bar * 0.5, wrap=True)
    step = total / len(MELODY_MENU)
    for i, midi in enumerate(MELODY_MENU):
        if midi is not None:
            place(buf, bell_tone(note_freq(midi), 1.6, 0.34), i * step,
                  wrap=True)
    finish("bgm_menu", buf, 0.78, fade_out=0)


def bgm_game():
    bar = 2.4
    bars = 10
    total = bar * bars
    buf = np.zeros(int(SR * total))
    place(buf, water_wash(total) * 0.12, 0, wrap=True)
    for i in range(bars):
        bass, chord = CHORDS[i % 4]
        start = i * bar
        place(buf, pad_chord(chord, bar * 2) * 0.3, start - bar / 2, wrap=True)
        for e in range(8):
            midi = bass + (7 if e in (3, 6) else 12 if e == 7 else 0)
            place(buf, tone(note_freq(midi), 0.26,
                            harmonics=((1, 1.0), (2, 0.28)),
                            decay_tau=0.1, attack=0.003) * 0.5,
                  start + e * bar / 8, wrap=True)
        for e, idx in enumerate(ARP_GAME):
            place(buf, pluck(chord[idx] + 12, 0.55, 0.28, 0.18),
                  start + e * bar / 8, wrap=True)
        for e in (2, 6):
            place(buf, wood_knock(0.12, 520), start + e * bar / 8, wrap=True)
        if i % 2 == 1:
            place(buf, bell_tone(note_freq(chord[2] + 12), 1.4, 0.14),
                  start, wrap=True)
    finish("bgm_game", buf, 0.82, fade_out=0)


SOUND_DEFS = [
    ("sfx_click", 0, "sfx", 0.55), ("sfx_step", 0, "sfx", 0.65),
    ("sfx_build", 0, "sfx", 0.70), ("sfx_refuse", 0, "sfx", 0.60),
    ("sfx_wait", 0, "sfx", 0.50), ("sfx_undo", 0, "sfx", 0.60),
    ("sfx_resin", 0, "sfx", 0.60), ("sfx_refuel", 0, "sfx", 0.60),
    ("sfx_tide", 0, "sfx", 0.60), ("sfx_win", 0, "sfx", 0.70),
    ("sfx_lose", 0, "sfx", 0.65), ("sfx_star", 0, "sfx", 0.60),
    ("sfx_pause", 0, "sfx", 0.50),
    ("bgm_menu", 1, "music", 0.50), ("bgm_game", 1, "music", 0.50),
]


def main():
    sfx_click(); sfx_step(); sfx_build(); sfx_refuse(); sfx_wait()
    sfx_undo(); sfx_resin(); sfx_refuel(); sfx_tide(); sfx_win()
    sfx_lose(); sfx_star(); sfx_pause()
    bgm_menu(); bgm_game()
    for name, looping, group, gain in SOUND_DEFS:
        with open(os.path.join(SOUNDS, name + ".sound"), "w") as f:
            f.write('sound: "/sounds/wav/%s.wav"\n' % name)
            f.write("looping: %d\n" % looping)
            f.write('group: "%s"\n' % group)
            f.write("gain: %.2f\n" % gain)
            f.write("pan: 0.0\nspeed: 1.0\n")
    with open(os.path.join(SOUNDS, "sounds.go"), "w") as f:
        f.write('components {\n  id: "audio_manager"\n'
                '  component: "/audio/audio.script"\n}\n')
        for name, _, _, _ in SOUND_DEFS:
            f.write('components {\n  id: "%s"\n'
                    '  component: "/sounds/%s.sound"\n}\n' % (name, name))
    print("sound files: %d (+ sounds.go)" % len(SOUND_DEFS))


if __name__ == "__main__":
    main()
