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

def piano(sec, start=0.0, seed=0, style="P1", bpm=120, grid=None):
    """事件ものの静かなピアノ。ニ短調、1拍0.5秒。左手は低い刻み、右手はまばらな高い音。
    start：曲の途中（秒）から始める。
    grid：拍の時刻（秒）の並び。渡すと、その時刻に拍を置く（文の始まりに拍を合わせるため。2026-12-03）。"""
    import mido, subprocess, tempfile, os, wave as _w
    tpb = 480; mid = mido.MidiFile(ticks_per_beat=tpb); tr = mido.MidiTrack(); mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=int(60e6 / (60 if grid is not None else bpm))))
    tr.append(mido.Message("program_change", program=0, channel=0))
    ev = []  # (拍, ノート, 強さ, 長さ拍)
    prog = [(38, 50, 53, 57), (34, 50, 53, 58), (31, 50, 55, 58), (33, 49, 52, 57)]  # Dm, B♭, Gm, A
    beats = int((sec + start) / (60 / bpm)) + 8 if grid is None else len(grid) - 1
    sh = {"P1": 0, "P2": 12, "P4": 12, "P5": 12}.get(style, 24)  # 音の高さ（オクターブ）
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
        elif style == "R1":  # 8分の分散和音が途切れず続く（オルゴールのぜんまい）
            arp = [ch[1], ch[2], ch[3], ch[2] + 12]
            for k in range(2): ev.append((b + k / 2, arp[(2 * b + k) % 4], 40 if k == 0 else 30, 0.8))
        elif style == "R1E1":  # R1＋不気味さ：低いレの持続音、上の音が半音ずれる（レ→ミ♭）
            arp = [ch[1], ch[2], ch[3], ch[2] + 12]
            if (bar // 2) % 2 == 1: arp[3] = ch[2] + 13
            for k in range(2): ev.append((b + k / 2, arp[(2 * b + k) % 4], 38 if k == 0 else 27, 0.8))
            if b % 8 == 0: ev.append((b, 38, 40, 8))
        elif style == "R1E2":  # R1＋不気味さ：4つに1つ休む（間）、内声が半音ずつ下がる、時々高い一音
            arp = [ch[1], ch[2], ch[3], ch[2] + 12]
            for k in range(2):
                if (2 * b + k) % 4 == 3: continue
                ev.append((b + k / 2, arp[(2 * b + k) % 4], 36 if k == 0 else 26, 0.8))
            if b % 4 == 0: ev.append((b, [62, 61, 60, 59][(b // 4) % 4] + 12, 30, 4))
            if b % 16 == 6: ev.append((b, 98, 26, 4))
        elif style == "R2":  # 3拍子のオルゴール（ワルツ）：1拍目に低め、2・3拍目に和音
            if b % 3 == 0: ev.append((b, ch[0] + 12, 44, 2.5))
            else: ev += [(b, ch[2], 30, 0.8), (b, ch[3], 30, 0.8)]
            if b % 6 == 0: ev.append((b + 0.5, ch[3] + 12, 34, 2))
        elif style == "R3":  # 付点のリズム（タッ・タ）：落ち着かない感じ
            arp = [ch[1], ch[2], ch[3], ch[2]]
            ev += [(b, arp[b % 4], 42, 0.7), (b + 0.75, arp[(b + 1) % 4] + 12, 32, 0.25)]
        elif style == "R4":  # ゆっくり：2拍に1音、間を大きく
            if b % 2 == 0: ev.append((b, [ch[1], ch[3], ch[2], ch[3] + 12][(b // 2) % 4], 44, 2))
        elif style == "R5":  # だんだん速く：4分→8分→16分（速くなるカットと一緒に緊張を上げる）
            k = 1 if b < 2 else (2 if b < 4 else 4)
            arp = [ch[1], ch[2], ch[3], ch[2] + 12]
            for j in range(k): ev.append((b + j / k, arp[(b * k + j) % 4], 36 + 4 * (j == 0), 0.9 / k))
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
    if grid is not None:   # 拍の位置 → 秒（拍と拍のあいだは直線で）
        gi = np.arange(len(grid)); tsec = lambda x: float(np.interp(x, gi, grid, right=grid[-1] + (x - gi[-1]) * (grid[-1] - grid[-2])))
        ev = [(tsec(b), n, v, max(0.05, tsec(b + l) - tsec(b))) for b, n, v, l in ev]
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


def _render(ev, program=0, gain="0.8", room="0.8", level="0.7", stretch=1.0):
    """(拍, ノート, 強さ, 長さ拍) の並びを、GMの音色で鳴らす。stretch：テンポだけを遅くする倍率（音の高さは変えない。12-11）"""
    import mido, subprocess, tempfile, os, wave as _w
    tpb = 480; mid = mido.MidiFile(ticks_per_beat=tpb); tr = mido.MidiTrack(); mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=int(500000 * stretch)))
    progs = sorted({e[4] if len(e) > 4 else program for e in ev})
    for c, pg in enumerate(progs): tr.append(mido.Message("program_change", program=pg, channel=c))
    msgs = []
    for e in ev:
        b, n, v, l = e[:4]; c = progs.index(e[4] if len(e) > 4 else program)
        msgs.append((int(b * tpb), mido.Message("note_on", note=n, velocity=v, channel=c)))
        msgs.append((int((b + l) * tpb), mido.Message("note_off", note=n, velocity=0, channel=c)))
    msgs.sort(key=lambda x: (x[0], x[1].type == "note_on")); now = 0
    for t, m in msgs: m.time = t - now; now = t; tr.append(m)
    d = tempfile.mkdtemp(); mp = os.path.join(d, "s.mid"); wp = os.path.join(d, "s.wav"); mid.save(mp)
    subprocess.run(["fluidsynth", "-ni", "-q", "-g", gain, "-r", str(SR), "-R", "1", "-o", f"synth.reverb.room-size={room}",
                    "-o", f"synth.reverb.level={level}", "-F", wp, SF2, mp], check=True, capture_output=True)
    with _w.open(wp) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).mean(axis=1) / 32768
    return x.astype(np.float32)

def stinger(kind, g=0.8):
    """最後の締めの一撃（高いピアノの曲に合うもの）。旧braamの代わり。"""
    if kind == "E1":  # ピアノの強打：高い短調の和音を両手で
        ev = [(0, n, 120, 4) for n in (62, 65, 69, 74, 77, 81, 86)]
    elif kind == "E2":  # ピアノの不協和な一撃（半音でぶつかる和音）
        ev = [(0, n, 120, 4) for n in (61, 62, 68, 74, 75, 80, 86)]
    elif kind == "E3":  # 鐘（チューブラーベル）＋ピアノの和音
        ev = [(0, n, 120, 5, 14) for n in (74, 81)] + [(0, n, 100, 4, 0) for n in (62, 69, 74, 77)]
    elif kind == "E4":  # 弦の一撃（オーケストラ・ヒット）＋ピアノ
        ev = [(0, n, 120, 1, 55) for n in (62, 74)] + [(0, n, 105, 4, 0) for n in (74, 77, 81)]
    x = _render(ev)
    # 中低音の短い打撃を少しだけ重ねて芯を出す（以前の重低音より高く短い）
    n = int(0.25 * SR); t = np.arange(n) / SR
    thud = np.sin(2 * np.pi * (110 + 80 * np.exp(-t * 30)) * t) * np.exp(-t * 18) * 0.25
    x = x / (np.abs(x).max() + 1e-9); x[:n] += thud
    return (x / np.abs(x).max() * g).astype(np.float32)


LOW = (50, 57, 62, 65, 69, 74)  # E1より少し低い和音（D3〜D5）

def stinger2(kind, g=0.7):
    """締めの「ジャン」：E1を少し低くし、出し方・伸ばし方・余韻を変える。"""
    rv = ("0.6", "0.5")
    if kind == "F1":    # 短く切る：叩いてすぐ止める→静けさ
        ev = [(0, n, 120, 0.35) for n in LOW]; rv = ("0.3", "0.3")
    elif kind == "F2":  # 長く伸ばす：ペダルを踏んだまま、自然に消えるまで
        ev = [(0, n, 118, 8) for n in LOW]
    elif kind == "F3":  # 分散して叩く：下から上へ素早く転がす
        ev = [(i * 0.04, n, 112, 6) for i, n in enumerate(LOW)]
    elif kind == "F4":  # 大きな残響：大聖堂のような長い余韻
        ev = [(0, n, 120, 3) for n in LOW]; rv = ("1.0", "1.0")
    elif kind == "F5":  # 2回叩く：ジャン、……ジャン（2回目は弱く）
        ev = [(0, n, 120, 0.9) for n in LOW] + [(1.2, n, 80, 5) for n in LOW]
    x = _render(ev, room=rv[0], level=rv[1])
    n = int(0.2 * SR); t = np.arange(n) / SR
    x = x / (np.abs(x).max() + 1e-9)
    x[:n] += np.sin(2 * np.pi * (90 + 60 * np.exp(-t * 30)) * t) * np.exp(-t * 20) * 0.2
    if kind == "F1":
        cut = int(0.6 * SR); x = x[:cut + int(0.3 * SR)]; x[cut:] *= np.linspace(1, 0, len(x) - cut)
    return (x / np.abs(x).max() * g).astype(np.float32)

def hook_piano(cut_beats, hit_beat, sec):
    """フック用のピアノ（2026-12-03）。R2と同じ高い音域・オルゴールの響きのまま、
    音の頭をカットの切り替わり（cut_beats、1拍=0.5秒）にぴったり置く。
    カットごとに和音を1つ（だんだん強く）、そのあいだに8分の音を1つ。締めの直前は駆け上がり。"""
    prog = [(74, 81), (70, 77), (67, 74), (73, 76), (74, 81)]  # Dm, B♭, Gm, A, Dm（高い音域）
    ev = [(0, 81, 40, 2), (0, 86, 34, 2), (1, 77, 34, 1)]       # 絵だけの間：静かに2音
    for i, b in enumerate(cut_beats):
        lo, hi = prog[i % len(prog)]
        v = 52 + 9 * i
        ev += [(b, lo, v, 0.9), (b, hi, v, 0.9), (b, lo - 12, v - 10, 0.9)]
        nxt = cut_beats[i + 1] if i + 1 < len(cut_beats) else hit_beat
        if nxt - b >= 1: ev.append((b + 0.5, hi + 5 if i % 2 else hi - 2, 34, 0.45))
    last = cut_beats[-1]
    run = [74, 77, 81, 86]
    for j, n in enumerate(run):   # 最後のカットから締めまで駆け上がる
        ev.append((last + (hit_beat - last) * j / len(run), n, 50 + 8 * j, 0.2))
    x = _render(ev, room="0.6", level="0.5")
    x = x[:int(sec * SR)]
    return np.pad(x, (0, max(0, int(sec * SR) - len(x)))).astype(np.float32)

def hook_music(style, cut_beats, hit_beat, sec, stretch=1.0):
    """フックの曲を5通り（2026-12-03）。どれも音の頭をカットの切り替わり（拍＝0.5秒）にそろえ、締め（hit_beat）へ向かう。
    S1 ピアノ高音（今の形）／S2 ピアノの刻み（R1の音色・だんだん細かく）／S3 弦のピチカート＋ピアノ（クラシック風）
    S4 ピアノ単音が半音ずつ上がる（不穏・静か）／S5 チェンバロ（ダ・ヴィンチの時代の古風な響き）"""
    prog = [(74, 81), (70, 77), (67, 74), (69, 76), (73, 76), (74, 81)]
    ev = []
    last = cut_beats[-1]
    def run(top=86, prg=0):
        for j, n in enumerate([74, 77, 81, top]):
            ev.append((last + (hit_beat - last) * j / 4, n, 50 + 8 * j, 0.2, prg))
    if style == "S1":
        # 2026-12-03 直し：出だしが小さすぎて聞こえなかった（強さ34〜40＋声で下げていた）。出だしもはっきり鳴らし、強まり方はゆるやかに
        ev += [(0, 81, 104, 2, 0), (0, 86, 98, 2, 0), (0, 69, 92, 2, 0), (1, 77, 100, 1, 0)]
        # 2026-12-03：4・5回目（ラ・ミ／ド♯・ミ）が違和感 → ファ・ド（F）とシ♭・ファ（B♭）に。ド♯を使わない
        p1 = [(74, 81), (70, 77), (67, 74), (72, 77), (70, 77), (74, 81)]
        for i, b in enumerate(cut_beats):
            lo, hi = p1[i % 6]; v = 72 + 2 * i
            ev += [(b, lo, v, 0.9, 0), (b, hi, v, 0.9, 0), (b, lo - 12, v - 10, 0.9, 0)]
        run()
    elif style in ("S1x", "S1y", "S1z", "S1y2", "S1y3"):
        # 2026-12-04：S1（4・5回目直し）の5回目以降がまだ違和感 → 1〜4回目はS1のまま、5回目以降だけ3通り
        ev += [(0, 81, 104, 2, 0), (0, 86, 98, 2, 0), (0, 69, 92, 2, 0), (1, 77, 100, 1, 0)]
        p1 = [(74, 81), (70, 77), (67, 74), (72, 77)]
        for i, b in enumerate(cut_beats[:4]):
            lo, hi = p1[i]; v = 72 + 2 * i
            ev += [(b, lo, v, 0.9, 0), (b, hi, v, 0.9, 0), (b, lo - 12, v - 10, 0.9, 0)]
        b5, b6 = cut_beats[4], cut_beats[5]
        if style == "S1x":   # x：5・6回目は始まりと同じ和音（レとラ）を2回。駆け上がりなし、締めの前は静か
            for b, v in ((b5, 80), (b6, 86)):
                ev += [(b, 74, v, 0.45, 0), (b, 81, v, 0.45, 0), (b, 62, v - 10, 0.45, 0)]
        elif style == "S1y": # y：5回目で始まりの和音を長く伸ばし、6回目は鳴らさない。そのまま締めへ
            ev += [(b5, 74, 84, 2, 0), (b5, 81, 84, 2, 0), (b5, 62, 74, 2, 0)]
        elif style == "S1y2": # y2（12-04）：yの和音を伸ばしたまま、6回目に高いファを1音だけ重ねる（5回目と違う音に聞こえるように）
            ev += [(b5, 74, 84, 2, 0), (b5, 81, 84, 2, 0), (b5, 62, 74, 2, 0), (b6, 89, 80, 1.2, 0)]
        elif style == "S1y3": # y3（12-04）：yの和音を伸ばしたまま、6回目に低いレを1回だけ深く重ねる
            ev += [(b5, 74, 84, 2, 0), (b5, 81, 84, 2, 0), (b5, 62, 74, 2, 0), (b6, 38, 88, 1.2, 0), (b6, 50, 80, 1.2, 0)]
        else:                # z：5回目はシ♭、6回目で低いレのオクターブを1回。駆け上がりなし
            ev += [(b5, 70, 80, 0.45, 0), (b5, 77, 80, 0.45, 0), (b5, 58, 70, 0.45, 0),
                   (b6, 50, 88, 0.9, 0), (b6, 62, 84, 0.9, 0)]
    elif style in ("S1b", "S1c"):
        # 2026-12-03：S1の和音の動き（レ→シ♭→ソ→ラ→ド♯）が違和感、の対案。音色と出だしはS1と同じ
        ev += [(0, 81, 104, 2, 0), (0, 86, 98, 2, 0), (0, 69, 92, 2, 0), (1, 77, 100, 1, 0)]
        tops = [81, 82, 83, 84, 85, 86] if style == "S1b" else [81] * 6   # b：上の音だけ半音ずつ上がる／c：同じ和音のまま
        for i, b in enumerate(cut_beats):
            v = 72 + 2 * i
            ev += [(b, 74, v, 0.9, 0), (b, tops[i % 6], v, 0.9, 0), (b, 62, v - 10, 0.9, 0)]
        run()
    elif style == "S2":
        ev += [(0, 50, 46, 2, 0), (0, 57, 40, 2, 0)]
        for i, b in enumerate(cut_beats):
            nxt = cut_beats[i + 1] if i + 1 < len(cut_beats) else hit_beat
            lo, hi = prog[i % 6]; step = 0.5 if nxt - b >= 1 else 0.25
            t = b
            while t < nxt - 1e-6:
                acc = abs(t - b) < 1e-6
                ev.append((t, lo - 12, 60 + 6 * i if acc else 38, step * 0.8, 0))
                if acc: ev.append((t, hi - 12, 55 + 6 * i, 0.4, 0))
                t += step
    elif style == "S3":
        ev += [(0, 81, 38, 2, 0), (1, 77, 32, 1, 0), (0, 38, 60, 1, 45)]
        for i, b in enumerate(cut_beats):
            lo, hi = prog[i % 6]; v = 60 + 7 * i
            ev += [(b, lo - 24, v, 0.5, 45), (b, lo - 12, v - 8, 0.5, 45), (b, hi, v - 10, 0.8, 0)]
            nxt = cut_beats[i + 1] if i + 1 < len(cut_beats) else hit_beat
            if nxt - b >= 1: ev.append((b + 0.5, lo - 17, 45, 0.4, 45))
        run()
    elif style == "S4":
        ev += [(0, 38, 50, 4, 0), (0, 74, 40, 2, 0)]
        notes = [74, 75, 76, 77, 78, 79, 80]
        for i, b in enumerate(cut_beats):
            ev += [(b, notes[i], 48 + 7 * i, 1.0, 0), (b, notes[i] - 12, 40 + 6 * i, 1.0, 0)]
    elif style == "S5":
        arp = [62, 65, 69, 74]
        t = 0.0
        while t < hit_beat - 1e-6:
            i = sum(1 for b in cut_beats if b <= t + 1e-6)
            lo, hi = prog[(i - 1) % 6] if i else (62, 69)
            k = int(round(t * 2)) % 4
            ev.append((t, [lo - 12, lo, hi - 12 + 5, hi][k] if i else arp[k], 50 + 5 * i if k == 0 else 38 + 4 * i, 0.45, 6))
            t += 0.5 if t < cut_beats[-2] - 1e-6 else 0.25
        for b in cut_beats: ev.append((b, prog[cut_beats.index(b) % 6][0] - 24, 62, 0.8, 6))
    x = _render(ev, room="0.6", level="0.5", stretch=stretch)
    x = x[:int(sec * SR)]
    return np.pad(x, (0, max(0, int(sec * SR) - len(x)))).astype(np.float32)
