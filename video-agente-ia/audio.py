"""Gera a trilha (música + efeitos sonoros + voz) do vídeo de 15s.

Saídas: audio/mix.wav e voice_env.json (envelope da voz por frame, usado
para animar a forma de onda do balão de áudio).
"""
import json
import wave

import numpy as np

SR = 44100
DUR = 15.0
FPS = 30
VOICE_AT = 7.45
rng = np.random.default_rng(7)


def t_axis(d):
    return np.arange(int(d * SR)) / SR


def env_ad(d, a=0.005, r=None):
    n = int(d * SR)
    e = np.ones(n)
    na = max(1, int(a * SR))
    e[:na] = np.linspace(0, 1, na)
    if r is None:
        e *= np.exp(-np.linspace(0, 6, n))
    return e


def lowpass(x, cutoff):
    # filtro de um polo, suficiente para efeitos
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def noise(d):
    return rng.uniform(-1, 1, int(d * SR))


# ---------- efeitos ----------
def whoosh(d=0.55, up=True):
    n = noise(d)
    t = t_axis(d)
    # varredura de filtro: diferença de dois passa-baixa com corte variável
    seg = 32
    out = np.zeros_like(n)
    for k in range(seg):
        s, e = k * len(n) // seg, (k + 1) * len(n) // seg
        frac = k / seg if up else 1 - k / seg
        out[s:e] = lowpass(n[s:e], 300 + 5000 * frac)
    shape = np.sin(np.pi * t / d) ** 2
    return out * shape * 1.6


def impact(d=1.2):
    t = t_axis(d)
    f = 110 * np.exp(-t * 6) + 38
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.2)
    crack = lowpass(noise(d), 2500) * np.exp(-t * 18) * 0.8
    return (sub * 0.9 + crack) * 0.9


def pop(freq=880, d=0.12):
    t = t_axis(d)
    f = freq * (1 + 0.6 * np.exp(-t * 60))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 35) * 0.5


def ding(freq=1318.5, d=0.9):
    t = t_axis(d)
    s = (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 2.01 * t)
         + 0.25 * np.sin(2 * np.pi * freq * 3.02 * t))
    return s * np.exp(-t * 6) * env_ad(d, 0.002, r=False) * 0.28


def notif():
    a = ding(1046.5, 0.5)
    b = ding(1568.0, 0.9)
    out = np.zeros(int(1.1 * SR))
    out[: len(a)] += a
    o = int(0.11 * SR)
    out[o: o + len(b)] += b
    return out


def tick(d=0.03):
    t = t_axis(d)
    return lowpass(noise(d), 6000) * np.exp(-t * 200) * 0.5


def riser(d=1.0):
    t = t_axis(d)
    f = 200 + 1400 * (t / d) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.15
    n = lowpass(noise(d), 4000) * 0.35
    return (tone + n) * (t / d) ** 2


def chime():
    out = np.zeros(int(1.6 * SR))
    for i, fr in enumerate([1046.5, 1318.5, 1568.0, 2093.0]):
        s = ding(fr, 1.2) * 0.8
        o = int(i * 0.06 * SR)
        out[o: o + len(s)] += s
    return out


def glitch(d=0.25):
    t = t_axis(d)
    sq = np.sign(np.sin(2 * np.pi * 220 * t * (1 + 3 * (t / d)))) * 0.12
    gate = (np.floor(t * 40) % 2)
    return (sq * gate + lowpass(noise(d), 3000) * 0.25 * gate) * np.exp(-t * 6)


# ---------- música ----------
def music():
    n = int(DUR * SR)
    out = np.zeros(n)
    bpm = 120
    beat = 60 / bpm
    t = t_axis(DUR)
    # pad: Am  F  C  G  (2 compassos cada acorde = 4s)
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63],
              [196.0, 261.63, 329.63], [196.0, 246.94, 293.66]]
    pad = np.zeros(n)
    for i in range(4):
        s, e = int(i * 4 * SR), min(n, int((i + 1) * 4 * SR))
        tt = t[s:e]
        for f in chords[i]:
            for det in (-0.6, 0.6):
                ph = 2 * np.pi * (f + det) * tt
                pad[s:e] += (np.sin(ph) + 0.3 * np.sin(2 * ph)) * 0.035
        fade = np.minimum(1, np.minimum((tt - tt[0]) / 0.3, (tt[-1] - tt + 1e-3) / 0.3))
        pad[s:e] *= fade
    out += lowpass(pad, 1800)
    # baixo pulsante em colcheias
    roots = [110.0, 87.31, 98.0, 98.0]
    for k in range(int(DUR / (beat / 2))):
        st = k * beat / 2
        f = roots[min(3, int(st // 4))]
        d = beat / 2 * 0.9
        tt = t_axis(d)
        s = (np.sin(2 * np.pi * f * tt) + 0.2 * np.sign(np.sin(2 * np.pi * f * tt))) * np.exp(-tt * 7) * 0.13
        i0 = int(st * SR)
        out[i0: i0 + len(s)] += s[: n - i0]
    # bateria: kick em todo tempo, hat no contratempo
    kick = impact(0.35) * 0.5
    hat = lowpass(noise(0.06), 9000)
    hat = (noise(0.06) - hat) * np.exp(-t_axis(0.06) * 70) * 0.12
    for k in range(int(DUR / beat)):
        st = k * beat
        i0 = int(st * SR)
        out[i0: i0 + len(kick)] += kick[: n - i0]
        i1 = int((st + beat / 2) * SR)
        if i1 < n:
            out[i1: i1 + len(hat)] += hat[: n - i1]
    return out


def place(buf, clip, at, gain=1.0):
    i0 = int(at * SR)
    if i0 >= len(buf):
        return
    m = min(len(clip), len(buf) - i0)
    buf[i0: i0 + m] += clip[:m] * gain


def read_wav(path):
    with wave.open(path) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
        if w.getnchannels() == 2:
            data = data.reshape(-1, 2).mean(axis=1)
    return data


def main():
    n = int(DUR * SR)
    voice = read_wav("audio/voz.wav")

    mus = music()
    # entrada suave, ducking durante a voz e saída
    g = np.ones(n) * 0.55
    tt = t_axis(DUR)
    g *= np.clip(tt / 0.4, 0, 1)
    v0, v1 = VOICE_AT, VOICE_AT + len(voice) / SR
    duck = np.clip(np.minimum((tt - (v0 - 0.3)) / 0.3, ((v1 + 0.3) - tt) / 0.3), 0, 1)
    g *= 1 - 0.75 * duck
    g *= np.clip((DUR - tt) / 0.6, 0, 1)
    mix = mus * g

    sfx = np.zeros(n)
    # cena 1 – gancho
    place(sfx, impact(), 0.0, 0.9)
    place(sfx, pop(660), 0.25, 0.7)
    for i in range(7):
        place(sfx, tick(), 0.45 + i * 0.09, 0.6)
    place(sfx, glitch(), 1.15, 0.9)
    place(sfx, pop(990), 1.5, 0.5)
    # transição 1→2
    place(sfx, whoosh(0.5), 2.15, 0.9)
    # cena 2 – o problema
    place(sfx, notif(), 3.05, 0.9)
    place(sfx, notif(), 3.45, 0.7)
    place(sfx, glitch(0.18), 3.85, 0.6)
    # transição 2→3
    place(sfx, whoosh(0.5, up=False), 4.15, 0.9)
    # cena 3 – a solução
    for i, f in enumerate([660, 784, 880, 1046]):
        place(sfx, pop(f), 5.15 + i * 0.28, 0.7)
    # transição 3→4
    place(sfx, whoosh(0.5), 6.55, 0.9)
    # cena 4 – mensagens
    place(sfx, pop(520, 0.15), 7.0, 0.6)       # mensagem recebida
    place(sfx, pop(1200, 0.1), 7.2, 0.5)       # resposta enviada
    place(sfx, pop(900, 0.1), 7.33, 0.5)       # áudio
    # transição 4→5
    place(sfx, riser(0.9), 12.15, 0.8)
    place(sfx, whoosh(0.5), 12.75, 0.9)
    place(sfx, impact(1.0), 13.05, 0.8)
    place(sfx, pop(1320), 14.0, 0.6)
    place(sfx, chime(), 14.05, 0.7)

    mix += sfx
    place(mix, voice, VOICE_AT, 1.0)

    # limitador simples
    peak = np.max(np.abs(mix))
    mix = np.tanh(mix / peak * 1.4) / np.tanh(1.4) * 0.9

    with wave.open("audio/mix.wav", "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    # envelope da voz por frame (0..1)
    hop = SR // FPS
    env = []
    for k in range(int(len(voice) / hop) + 1):
        seg = voice[k * hop:(k + 1) * hop]
        env.append(float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0)
    m = max(env) or 1
    json.dump({"start": VOICE_AT, "dur": len(voice) / SR,
               "env": [round(e / m, 3) for e in env]}, open("voice_env.json", "w"))
    print("ok", len(voice) / SR)


if __name__ == "__main__":
    main()
