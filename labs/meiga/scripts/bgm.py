"""BGM と効果音を、無料・その場で合成する（試作用）。2026-11-30。
サスペンス調（事件ものの雰囲気）：低い持続音（ドローン）＋時計の音＋低い弦のはじき（ピチカート風）＋高い弦の和音。
120BPM（1拍＝0.5秒）、ニ短調。カットを拍に合わせられるよう、拍の長さを BEAT で公開する。
効果音：braam（低い金管風の打撃）、suckback（吸い込み・打撃の直前の盛り上がり）、hit（短い打撃）。
公開版では、YouTubeオーディオライブラリなど権利のはっきりした曲に差し替える前提。
"""
import numpy as np

SR = 48000
BEAT = 0.5

def _env(n, a=0.01, r=0.3):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / r)

def _saw(f, t, k=12):
    return sum(np.sin(2 * np.pi * f * i * t) / i * (0.8 ** i) for i in range(1, k))

def pluck(f, sec=0.6, seed=0):
    """カープラス・ストロング法の弦のはじき。"""
    n = int(sec * SR); p = int(SR / f)
    buf = np.random.default_rng(seed).uniform(-1, 1, p)
    out = np.zeros(n, np.float32)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = 0.5 * (buf[i % p] + buf[(i + 1) % p]) * 0.996
    return out * _env(n, 0.002, 0.35)

def tick(hi=True):
    n = int(0.05 * SR)
    x = np.random.default_rng(5).normal(size=n); x = np.diff(x, prepend=0)
    t = np.arange(n) / SR
    x = x * 0.3 + np.sin(2 * np.pi * (2600 if hi else 2100) * t)
    return (x * np.exp(-t / 0.008)).astype(np.float32) * 0.25

def braam(sec=2.2, g=0.7):
    n = int(sec * SR); t = np.arange(n) / SR
    x = sum(_saw(f * (1 + 0.003 * j), t, 16) for j, f in enumerate([36.7, 36.7 * 1.5, 73.4]))
    sub = np.sin(2 * np.pi * (45 + 30 * np.exp(-t * 15)) * t) * 1.5
    x = (x + sub) * _env(n, 0.015, 0.7)
    return (np.tanh(x * 0.9) * g).astype(np.float32)

def hit(sec=0.8, g=0.5):
    n = int(sec * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (50 + 60 * np.exp(-t * 25)) * t) * np.exp(-t * 5)
    x += np.random.default_rng(3).normal(size=n) * np.exp(-t * 35) * 0.35
    return (x * g).astype(np.float32)

def suckback(sec=0.5, g=0.35):
    """打撃の直前に吸い込まれていく音（逆再生のシンバル風）。"""
    n = int(sec * SR); x = np.random.default_rng(9).normal(size=n)
    y = np.zeros(n); v = 0.0; k = np.linspace(0.02, 0.6, n)
    for i in range(n): v += k[i] * (x[i] - v); y[i] = v
    return (y * np.linspace(0, 1, n) ** 3 * g).astype(np.float32)

def suspense(sec, intensity=1.0, start_beat=0):
    """サスペンス調のBGM（モノラル）。"""
    n = int(sec * SR); t = np.arange(n) / SR; out = np.zeros(n, np.float32)
    # 低い持続音：ゆっくり息をするように揺れる
    drone = _saw(36.71, t, 10) * 0.5 + _saw(55.0, t, 8) * 0.25
    drone *= 0.55 + 0.25 * np.sin(2 * np.pi * t / 8)
    out += (drone * 0.10).astype(np.float32)
    # 時計の音（1拍ごと）
    nb = int(sec / BEAT) + 1
    for b in range(nb):
        s = int(b * BEAT * SR); x = tick((b + start_beat) % 2 == 0)
        out[s:s + len(x)] += x[:max(0, n - s)] * 0.8
    # 低い弦のはじき（8分音符）
    pat = [73.42, 73.42, 146.8, 73.42, 87.31, 73.42, 82.41, 69.30]
    cache = {f: pluck(f, 0.6, int(f)) for f in set(pat)}
    for k in range(int(sec / (BEAT / 2)) + 1):
        s = int(k * BEAT / 2 * SR); x = cache[pat[(k + 2 * start_beat) % 8]] * (0.30 if k % 2 == 0 else 0.18)
        out[s:s + len(x)] += x[:max(0, n - s)] * intensity
    # 高い弦の和音（不協和を少し）：ゆっくり現れる
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t)
    pad = sum(np.sin(2 * np.pi * f * vib * t) for f in [587.3, 622.3, 880.0]) / 3
    out += (pad * 0.025 * np.minimum(1, t / 6) * intensity).astype(np.float32)
    return out

def duck(bgm, voice, depth=0.55):
    """声がある所でBGMを下げる。"""
    w = int(0.08 * SR)
    e = np.sqrt(np.convolve(voice[:len(bgm)] ** 2, np.ones(w) / w, "same"))
    e = np.pad(e, (0, max(0, len(bgm) - len(e))))
    g = 1 - depth * np.clip(e / (e.max() * 0.25 + 1e-9), 0, 1)
    g = np.convolve(g, np.ones(w) / w, "same")
    return bgm * g
