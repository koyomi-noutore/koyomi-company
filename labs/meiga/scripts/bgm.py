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

# ---- ピアノ調のBGM（2026-11-30 Ichiro「ピアノ調の方がいい」）----
# 本物のピアノの音源（FluidR3_GM、フリーの音色集）で MIDI を鳴らす。fluidsynth と mido が必要。
SF2 = "/usr/share/sounds/sf2/FluidR3_GM.sf2"

def piano(sec, start=0.0, seed=0, style="P1"):
    """事件ものの静かなピアノ。ニ短調、1拍0.5秒。左手は低い刻み、右手はまばらな高い音。
    start：曲の途中（秒）から始める。"""
    import mido, subprocess, tempfile, os, wave as _w
    tpb = 480; mid = mido.MidiFile(ticks_per_beat=tpb); tr = mido.MidiTrack(); mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=500000))
    tr.append(mido.Message("program_change", program=0, channel=0))
    ev = []  # (拍, ノート, 強さ, 長さ拍)
    prog = [(38, 50, 53, 57), (34, 50, 53, 58), (31, 50, 55, 58), (33, 49, 52, 57)]  # Dm, B♭, Gm, A
    beats = int((sec + start) / BEAT) + 8
    sh = {"P1": 0, "P2": 12, "P3": 24, "P4": 12, "P5": 12}[style]  # 音の高さ（オクターブ）
    for b in range(0, beats):
        bar = b // 4; ch = [n + sh for n in prog[(bar // 2) % 4]]; root = prog[(bar // 2) % 4][0]
        if style == "P1":  # 現行：低いオクターブ＋4分の刻み＋まばらな旋律
            mel = [74, None, 77, 76, None, 74, 73, None]
            if b % 4 == 0: ev += [(b, root - 12, 62, 4), (b, root, 50, 4)]
            ev.append((b, ch[1] if b % 2 == 0 else ch[3], 34 + 6 * (b % 2 == 0), 0.9))
            if b % 8 == 2 and bar >= 2:
                n = mel[(b // 8) % len(mel)]
                if n: ev.append((b, n, 46, 3))
        elif style == "P2":  # 中音域：同じ形を1オクターブ上、低音は軽く
            if b % 4 == 0: ev.append((b, root, 48, 4))
            ev.append((b, ch[1] if b % 2 == 0 else ch[3], 40, 0.9))
            if b % 8 == 2: ev.append((b, [86, 89, 88, 85][(b // 8) % 4], 44, 3))
        elif style == "P3":  # 高音域：オルゴールのような分散和音、低音なし
            arp = [ch[1], ch[2], ch[3], ch[2]]
            ev.append((b, arp[b % 4], 42, 1.5)); ev.append((b + 0.5, arp[(b + 2) % 4] + 12, 30, 1.0))
        elif style == "P4":  # 速いリズム：16分の刻み（スリラー調）、低音のアクセント
            for k in range(4):
                ev.append((b + k / 4, ch[1] if k % 2 == 0 else ch[2], 46 if k == 0 else 30, 0.22))
            if b % 4 == 0: ev.append((b, root - 12, 60, 2))
            if b % 4 == 2: ev.append((b, root, 44, 1))
        elif style == "P5":  # トーン違い：ゆったりした3拍子風の旋律（サティ風）、物憂げ
            if b % 3 == 0: ev.append((b, root, 46, 3))
            if b % 3 != 0: ev.append((b, ch[1] if b % 3 == 1 else ch[3], 32, 0.9))
            mel = [81, None, 79, 77, None, None, 76, 77, 74, None, None, None]
            n = mel[b % 12]
            if n and bar >= 1: ev.append((b, n, 50, 1.8))
    msgs = []
    for b, n, v, l in ev:
        msgs.append((int(b * tpb), mido.Message("note_on", note=n, velocity=v)))
        msgs.append((int((b + l) * tpb), mido.Message("note_off", note=n, velocity=0)))
    msgs.sort(key=lambda x: (x[0], x[1].type == "note_on")); now = 0
    for t, m in msgs:
        m.time = t - now; now = t; tr.append(m)
    d = tempfile.mkdtemp(); mp = os.path.join(d, "p.mid"); wp = os.path.join(d, "p.wav")
    mid.save(mp)
    subprocess.run(["fluidsynth", "-ni", "-q", "-g", "0.8", "-r", str(SR), "-R", "1", "-o", "synth.reverb.room-size=0.7",
                    "-o", "synth.reverb.level=0.6", "-F", wp, SF2, mp], check=True, capture_output=True)
    with _w.open(wp) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).mean(axis=1) / 32768
    s = int(start * SR)
    return x[s:s + int(sec * SR)].astype(np.float32)
