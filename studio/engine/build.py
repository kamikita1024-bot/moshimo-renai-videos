#!/usr/bin/env python3
"""台本データ(YAML) → 音声生成 → 進行表.json → BGM・効果音・セリフのミックス を行う。
使い方: python3 build.py 制作/01_xxx
"""
import sys, os, json, re, subprocess, shutil, math, glob
import numpy as np, yaml
from scipy.io import wavfile
from scipy.signal import lfilter
MIN_LEN, MAX_LEN = 70.5, 90.0   # 2026-12-23 持ち主の希望：1本 1分10秒以上（収益化のため）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000
DIC = '/var/lib/mecab/dic/open-jtalk/naist-jdic'
VF = ROOT + '/voices/htsvoice-tohoku-f01/tohoku-f01-{}.htsvoice'
VM = '/usr/share/hts-voice/nitech-jp-atr503-m001/nitech_jp_atr503_m001.htsvoice'
EMO_F = {'smile': 'happy', 'relief': 'happy', 'shy': 'happy', 'smug': 'happy', 'angry': 'angry', 'jealous': 'angry', 'sad': 'sad', 'cry': 'sad', 'smilecry': 'sad'}
EMO_ADJ = {  # (半音, 速度倍率, 音量dB)
    'surprise': (2.0, 1.08, 1), 'angry': (0.5, 1.08, 1), 'jealous': (-0.5, 1.0, 0), 'sad': (-1.0, 0.92, -1), 'cry': (-0.5, 0.88, -1),
    'smilecry': (0, 0.9, -1), 'shy': (1.0, 0.96, -2), 'fear': (1.5, 1.1, 0), 'smile': (1.0, 1.0, 0), 'relief': (0.5, 0.95, 0),
    'confused': (0.8, 0.98, 0), 'smug': (-0.5, 0.97, 0), 'normal': (0, 1, 0), 'blank': (-0.5, 0.95, -1), 'closed': (0, 1, 0)}


def tts(text, ch, emo, over, out):
    v = ch.get('voice', {})
    base = v.get('base', 'f' if ch.get('sex') == 'F' else 'm')
    fm, r, g = v.get('fm', 0.0), v.get('r', 1.1), 0.0
    a = v.get('a', 0.55)
    e = EMO_ADJ.get(emo, (0, 1, 0)); fm += e[0]; r *= e[1]; g += e[2]
    fm += over.get('fm', 0); r *= over.get('r', 1.0); g += over.get('g', 0)
    model = VF.format(over.get('emo') or EMO_F.get(emo, 'neutral')) if base == 'f' else VM
    tf = out + '.txt'
    open(tf, 'w').write(text)
    subprocess.run(['open_jtalk', '-x', DIC, '-m', model, '-ow', out, '-fm', f'{fm:.2f}', '-r', f'{r:.3f}', '-a', f'{a:.3f}', '-g', f'{g:.1f}', '-jf', '1.2', tf], check=True)
    os.remove(tf)


def read_wav(p):
    sr, x = wavfile.read(p)
    x = x.astype(np.float32)
    if x.ndim > 1: x = x.mean(1)
    if np.abs(x).max() > 1.5: x /= 32768.0
    if sr != SR:
        n = int(len(x) * SR / sr); x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return x


def trim(x, th=0.01):
    idx = np.where(np.abs(x) > th)[0]
    if len(idx) == 0: return x
    a = max(0, idx[0] - int(0.03 * SR)); b = min(len(x), idx[-1] + int(0.06 * SR))
    return x[a:b]


def envelope(x):
    hop = SR // 30; n = int(math.ceil(len(x) / hop))
    e = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(n)])
    ref = np.percentile(e, 92) + 1e-6
    e = np.clip(e / ref, 0, 1)
    e = np.convolve(e, [0.25, 0.5, 0.25], mode='same')
    e[e < 0.12] = 0
    return [round(float(v), 3) for v in e]


# ---------- 字幕の分割（1行12文字・最大2行・1文字だけの行を作らない）
PUNCT = '、。！？!?…，．'
PARTICLE = 'はがをにでともへてねよなのや'


def clean_sub(s):
    # 2026-12-29: 「」は消さずに残す（分析ノート学び7：かぎかっこが消えると言葉がつながって読みにくい）
    return s.strip()


def best_break(s, maxlen=12):
    n = len(s); cands = []
    for i in range(2, n - 1):
        l, r = s[:i], s[i:]
        if len(l.rstrip(PUNCT)) > maxlen or len(r.rstrip(PUNCT)) > maxlen: continue
        if len(l) < 2 or len(r) < 2: continue
        if r[0] in PUNCT or r[0] in 'ーっゃゅょぁぃぅぇぉッャュョァィゥェォ」』': continue
        if l[-1] in '「『': continue
        score = abs(len(l) - len(r))
        if l[-1] in PUNCT: score -= 6
        elif l[-1] in PARTICLE: score -= 3
        if re.match(r'[ぁ-ん]', l[-1]) and re.match(r'[ァ-ヶ一-龠]', r[0]): score -= 1
        cands.append((score, i))
    return min(cands)[1] if cands else None


def fit_line(s):
    if len(s) <= 12: return s
    s2 = s.rstrip('、。')
    return s2 if len(s2) <= 12 else None


def split_sub(text):
    s = clean_sub(text)
    if len(s) <= 12: return [[s]]
    if len(s.rstrip('、。')) <= 12: return [[s.rstrip('、。')]]
    i = best_break(s)
    if i:
        l, r = fit_line(s[:i]), fit_line(s[i:])
        if l and r: return [[l.rstrip('、'), r]]
    # 2行に収まらない → 句読点で分けて複数回に
    parts = [p for p in re.split(r'(?<=[、。！？!?…])', s) if p]
    chunks, cur = [], ''
    for p in parts:
        if len(cur + p) <= 22 or not cur: cur += p
        else: chunks.append(cur); cur = p
    if cur: chunks.append(cur)
    out = []
    for c in chunks:
        if len(c) > 24:
            mid = len(c) // 2
            for half in (c[:mid], c[mid:]): out.extend(split_sub(half))
        else: out.extend(split_sub(c))
    return out


# ---------- 効果音・BGMの合成
def env_ad(n, a=0.005, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / max(d, 1e-4))


def tone(f, dur, kind='sine', a=0.005, d=0.3, vol=1.0, f2=None):
    n = int(dur * SR); t = np.arange(n) / SR
    fr = f if f2 is None else np.linspace(f, f2, n)
    ph = 2 * np.pi * np.cumsum(np.full(n, fr) if np.isscalar(fr) else fr) / SR
    if kind == 'sine': w = np.sin(ph)
    elif kind == 'tri': w = 2 / np.pi * np.arcsin(np.sin(ph))
    elif kind == 'sq': w = np.sign(np.sin(ph)) * 0.6
    elif kind == 'saw': w = 2 * ((ph / (2 * np.pi)) % 1) - 1
    elif kind == 'piano': w = np.sin(ph) + 0.4 * np.sin(2 * ph) * np.exp(-t * 3) + 0.15 * np.sin(3 * ph) * np.exp(-t * 5)
    else: w = np.sin(ph)
    return (w * env_ad(n, a, d) * vol).astype(np.float32)


def noise(dur, vol=1.0, lp=None, d=0.3, a=0.002):
    n = int(dur * SR); x = np.random.RandomState(int(dur * 1000) % 999).randn(n).astype(np.float32)
    if lp: al = math.exp(-2 * math.pi * lp / SR); x = lfilter([1 - al], [1, -al], x).astype(np.float32)
    return x * env_ad(n, a, d) * vol


def cat(*xs): return np.concatenate(xs)


def S(*xs):
    n = max(len(x) for x in xs); o = np.zeros(n, np.float32)
    for x in xs: o[:len(x)] += x
    return o


def mixin(dst, src, at):
    i = int(at * SR)
    if i >= len(dst) or i + len(src) <= 0: return
    if i < 0: src = src[-i:]; i = 0
    m = min(len(src), len(dst) - i); dst[i:i + m] += src[:m]


def sfx(name):
    if name == 'pop': return tone(500, 0.18, 'sine', 0.002, 0.05, 0.8, 900)
    if name == 'whoosh': return noise(0.6, 0.5, 1200, 0.25, 0.15)
    if name == 'float': return S(tone(300, 0.7, 'sine', 0.05, 0.4, 0.5, 700), tone(450, 0.7, 'sine', 0.05, 0.4, 0.3, 1000))
    if name == 'boing_up': return tone(220, 0.35, 'sine', 0.005, 0.2, 0.7, 660)
    if name == 'boing_down': return tone(660, 0.35, 'sine', 0.005, 0.2, 0.7, 220)
    if name == 'bonk': return S(tone(140, 0.25, 'sq', 0.001, 0.08, 0.7, 90), noise(0.08, 0.6, 3000, 0.03))
    if name == 'notify': return cat(tone(1318, 0.12, 'sine', 0.002, 0.08, 0.6), tone(1760, 0.3, 'sine', 0.002, 0.15, 0.6))
    if name == 'ping': return tone(1568, 0.5, 'sine', 0.002, 0.2, 0.6)
    if name == 'heartbeat': return cat(tone(60, 0.14, 'sine', 0.005, 0.06, 1.0), np.zeros(int(0.08 * SR), np.float32), tone(55, 0.3, 'sine', 0.005, 0.08, 0.9))
    if name == 'thump': return tone(70, 0.4, 'sine', 0.003, 0.12, 1.0, 45)
    if name == 'shutter': return cat(noise(0.04, 0.9, 6000, 0.015), np.zeros(int(0.05 * SR), np.float32), noise(0.05, 0.8, 5000, 0.02))
    if name == 'glitch': return S((noise(0.4, 0.5, 8000, 0.3) * np.sign(np.sin(np.arange(int(0.4 * SR)) / SR * 2 * np.pi * 37))).astype(np.float32), tone(80, 0.4, 'sq', 0.001, 0.3, 0.2))
    if name == 'crack': return S(noise(0.15, 1.0, 9000, 0.04), tone(2200, 0.2, 'tri', 0.001, 0.05, 0.3, 1500))
    if name == 'click': return noise(0.03, 0.8, 7000, 0.008)
    if name == 'boom': return S(tone(55, 1.4, 'sine', 0.005, 0.5, 1.0, 35), noise(1.0, 0.4, 300, 0.4))
    if name == 'sparkle': return sum(tone(f, 0.6, 'sine', 0.002, 0.25, 0.25) for f in (2093, 2637, 3136)) if False else cat(*[tone(f, 0.09, 'sine', 0.002, 0.08, 0.35) for f in (1568, 2093, 2637, 3136, 2637)])
    if name == 'scratch': return S((noise(0.35, 0.6, 2500, 0.2) * np.linspace(1, 0.2, int(0.35 * SR))).astype(np.float32), tone(600, 0.35, 'saw', 0.001, 0.2, 0.2, 80))
    if name == 'tick': return tone(2000, 0.04, 'sine', 0.001, 0.015, 0.5)
    if name == 'beep': return tone(880, 0.15, 'sine', 0.002, 0.1, 0.5)
    if name == 'whiteout': return S(tone(3000, 1.2, 'sine', 0.3, 0.6, 0.35), noise(1.2, 0.2, 9000, 0.6, 0.3))
    if name == 'rain': return noise(8.0, 0.18, 4000, 99, 0.3)
    if name == 'wind': return S(noise(3.0, 0.4, 600, 99, 0.5) * (0.6 + 0.4 * np.sin(np.arange(int(3 * SR)) / SR * 2)).astype(np.float32))
    if name == 'door': return S(tone(90, 0.35, 'sine', 0.002, 0.12, 0.9), noise(0.2, 0.5, 900, 0.08))
    if name == 'step': return noise(0.08, 0.5, 900, 0.03)
    if name == 'steps': return cat(*[cat(noise(0.08, 0.5, 900, 0.03), np.zeros(int(0.25 * SR), np.float32)) for _ in range(4)])
    if name == 'magic': return cat(*[tone(f, 0.08, 'tri', 0.002, 0.1, 0.35) for f in (523, 659, 784, 1046, 1318, 1568)])
    if name == 'thunder': return noise(1.8, 0.9, 400, 0.7, 0.01)
    if name == 'buzz': return tone(110, 0.4, 'sq', 0.002, 0.3, 0.4)
    if name == 'chime': return cat(tone(784, 0.4, 'piano', 0.002, 0.5, 0.5), tone(1046, 0.8, 'piano', 0.002, 0.7, 0.5))
    if name == 'cheer': return noise(1.6, 0.35, 2500, 0.8, 0.2)
    if name == 'kira': return cat(*[tone(f, 0.07, 'sine', 0.002, 0.1, 0.3) for f in (2637, 3136, 3520, 4186)])
    if name == 'stinger': return S(tone(98, 1.0, 'saw', 0.002, 0.6, 0.35), tone(103.8, 1.0, 'saw', 0.002, 0.6, 0.35), noise(0.3, 0.5, 2000, 0.15))
    if name == 'gasp': return noise(0.35, 0.35, 2500, 0.15, 0.08)
    if name == 'train': return noise(4.0, 0.35, 500, 99, 1.0)
    if name == 'kiss': return tone(1200, 0.08, 'sine', 0.001, 0.03, 0.4, 600)
    if name == 'swing': return noise(0.25, 0.5, 2500, 0.1, 0.08)
    if name == 'coin': return cat(tone(988, 0.08, 'sq', 0.001, 0.06, 0.35), tone(1318, 0.4, 'sq', 0.001, 0.2, 0.35))
    if name == 'drop': return tone(900, 0.25, 'sine', 0.001, 0.1, 0.5, 300)
    if name == 'fall': return tone(900, 1.0, 'sine', 0.01, 0.6, 0.45, 150)
    if name == 'paper': return noise(0.3, 0.4, 5000, 0.12, 0.02)
    if name == 'freeze': return S(tone(4000, 0.8, 'sine', 0.001, 0.5, 0.3, 2000), noise(0.3, 0.3, 8000, 0.1))
    if name == 'resume': return tone(2000, 0.5, 'sine', 0.01, 0.3, 0.25, 4000)
    if name == 'laugh': return cat(*[tone(300 + i * 10, 0.12, 'tri', 0.005, 0.06, 0.3) for i in range(5)])
    print('unknown sfx', name); return np.zeros(100, np.float32)


NOTE = lambda m: 440.0 * 2 ** ((m - 69) / 12)
CHORDS = {'C': [60, 64, 67], 'G': [55, 59, 62], 'Am': [57, 60, 64], 'F': [53, 57, 60], 'Dm': [50, 53, 57], 'Em': [52, 55, 59], 'E': [52, 56, 59], 'Bb': [58, 62, 65]}


def bgm_track(mood, dur, t0):
    n = int(dur * SR); out = np.zeros(n, np.float32)
    def place(sig, t):
        if t - t0 < -2 or t - t0 > dur: return
        mixin(out, sig, t - t0)
    if mood in ('kyun', 'happy'):
        bpm = 112; beat = 60 / bpm; prog = ['C', 'G', 'Am', 'F']
        for bar in range(int((t0 + dur) / (beat * 4)) + 2):
            ch = CHORDS[prog[bar % 4]]; tb = bar * beat * 4
            place(sum(tone(NOTE(m - 12), beat * 4, 'sine', 0.2, 1.5, 0.12) for m in ch), tb)
            for i in range(8): place(tone(NOTE(ch[i % 3] + 12 * (i // 3 % 2)), 0.4, 'tri', 0.003, 0.18, 0.16), tb + i * beat / 2)
            for i in range(4): place(noise(0.04, 0.05, 8000, 0.015), tb + i * beat + beat / 2)
    elif mood in ('sad', 'piano'):
        bpm = 68; beat = 60 / bpm; prog = ['Am', 'F', 'C', 'G']
        for bar in range(int((t0 + dur) / (beat * 4)) + 2):
            ch = CHORDS[prog[bar % 4]]; tb = bar * beat * 4
            place(tone(NOTE(ch[0] - 24), beat * 4, 'piano', 0.005, 2.0, 0.22), tb)
            for i, m in enumerate([ch[0], ch[1], ch[2], ch[1]]): place(tone(NOTE(m + 12), 1.6, 'piano', 0.004, 1.0, 0.14), tb + i * beat)
    elif mood in ('tense', 'twist', 'mystery'):
        bpm = 92; beat = 60 / bpm
        n0 = int(dur * SR); tt = (np.arange(n0) / SR + t0)
        out += (0.10 * np.sin(2 * np.pi * 36.7 * tt) + 0.06 * np.sin(2 * np.pi * 37.3 * tt)).astype(np.float32)
        for i in range(int((t0 + dur) / (beat / 2)) + 2): place(tone(NOTE(38), 0.18, 'saw', 0.002, 0.08, 0.10 if mood != 'mystery' else 0.06), i * beat / 2)
        if mood != 'mystery': out += (0.025 * np.sin(2 * np.pi * 622 * tt) * (0.5 + 0.5 * np.sin(2 * np.pi * 7 * tt))).astype(np.float32)
        else:
            for i in range(int((t0 + dur) / (beat * 2)) + 2): place(tone(NOTE([69, 72, 68, 71][i % 4]), 1.2, 'sine', 0.01, 0.8, 0.07), i * beat * 2)
    elif mood == 'horror':
        n0 = int(dur * SR); tt = (np.arange(n0) / SR + t0)
        out += (0.12 * np.sin(2 * np.pi * 41 * tt) + 0.09 * np.sin(2 * np.pi * 43.5 * tt) + 0.03 * np.sin(2 * np.pi * 311 * tt) * np.sin(2 * np.pi * 0.2 * tt)).astype(np.float32)
        out += noise(dur, 0.04, 500, 99, 0.5)[:n0]
        for i in range(int((t0 + dur) / 3.1) + 2): place(tone(NOTE(84 + (i * 5) % 7), 2.0, 'sine', 0.3, 1.2, 0.04), i * 3.1 + 1.3)
    elif mood == 'comedy':
        bpm = 128; beat = 60 / bpm; bass = [53, 53, 60, 57, 55, 55, 62, 60]
        mel = [77, 79, 81, 77, 0, 72, 74, 77, 79, 77, 74, 72, 0, 74, 76, 77]
        for bar in range(int((t0 + dur) / (beat * 4)) + 2):
            tb = bar * beat * 4
            for i in range(8): place(tone(NOTE(bass[i] - 12), 0.14, 'sq', 0.002, 0.07, 0.11), tb + i * beat / 2)
            for i in range(8):
                m = mel[(bar % 2) * 8 + i]
                if m: place(tone(NOTE(m), 0.12, 'tri', 0.002, 0.06, 0.10), tb + i * beat / 2)
    elif mood == 'sf':
        bpm = 100; beat = 60 / bpm; prog = ['Am', 'F', 'C', 'E']
        for bar in range(int((t0 + dur) / (beat * 4)) + 2):
            ch = CHORDS[prog[bar % 4]]; tb = bar * beat * 4
            place(sum(tone(NOTE(m), beat * 4, 'saw', 0.4, 2.0, 0.025) + tone(NOTE(m) * 1.005, beat * 4, 'saw', 0.4, 2.0, 0.025) for m in ch), tb)
            for i in range(16): place(tone(NOTE(ch[i % 3] + 12 + (12 if i % 8 > 5 else 0)), 0.12, 'sine', 0.002, 0.07, 0.08), tb + i * beat / 4)
    elif mood == 'warm':
        bpm = 80; beat = 60 / bpm; prog = ['F', 'C', 'Dm', 'Bb']
        for bar in range(int((t0 + dur) / (beat * 4)) + 2):
            ch = CHORDS[prog[bar % 4]]; tb = bar * beat * 4
            for i, m in enumerate(ch + [ch[1]]): place(tone(NOTE(m + 12), 1.4, 'piano', 0.004, 0.9, 0.12), tb + i * beat)
            place(tone(NOTE(ch[0] - 12), beat * 4, 'sine', 0.3, 2, 0.12), tb)
    return out


def build(folder):
    spec = yaml.safe_load(open(os.path.join(folder, '台本データ.yaml'), encoding='utf-8'))
    chars = spec['chars']; yomi = spec.get('yomi', {})
    vdir = os.path.join(folder, '声'); os.makedirs(vdir, exist_ok=True)
    user_vdir = os.path.join(ROOT, '声', os.path.basename(folder)[:2])
    speed_scale = spec.get('speed', 1.0); silent_scale = 1.0
    for attempt in range(6):
        # セリフ単位で音声を作る
        lines = []; n = 0
        for i, b in enumerate(spec['beats']):
            if 't' in b:
                n += 1; fn = f'{n:02d}.wav'; out = os.path.join(vdir, fn)
                user = [p for p in glob.glob(os.path.join(user_vdir, f'{n:02d}.*')) if p.lower().endswith(('.wav', '.mp3', '.m4a'))]
                if user:
                    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', user[0], '-ar', str(SR), '-ac', '1', out], check=True)
                else:
                    txt = b.get('yomi') or b['t']
                    for k2, v2 in yomi.items(): txt = txt.replace(k2, v2)
                    txt = clean_sub(txt).replace('…', '、').replace('—', '、').replace('〜', 'ー')
                    over = dict(b.get('v', {})); over['r'] = over.get('r', 1.0) * speed_scale
                    tts(txt, chars[b['s']], b.get('e', 'normal'), over, out)
                x = trim(read_wav(out)); wavfile.write(out, SR, (x * 32767).astype(np.int16))
                lines.append((i, fn, x))
        # 時間割
        cur = 0.0; beats_out = []; li = {i: (fn, x) for i, fn, x in lines}
        state = {cid: {'表情': 'normal', '動作': 'idle', '小物': None, '表示': True} for cid in chars}
        pos = {cid: list(c.get('pos', [0, 0])) for cid, c in chars.items()}
        cam, setn, bgm = 'two', spec.get('set'), spec.get('mood', 'kyun')
        for i, b in enumerate(spec['beats']):
            start = cur
            if i in li:
                fn, x = li[i]; dur = len(x) / SR; sp = start + b.get('pre', 0.0); end = sp + dur
                cur = end + b.get('gap', 0.1)
            else:
                fn, x = None, None; sp = start; end = start + b.get('d', 1.0) * silent_scale; cur = end
            for cid in chars:
                if cid in b:
                    for tokn in str(b[cid]).split():
                        if tokn in ('hide', 'show'): state[cid]['表示'] = tokn == 'show'
                        elif tokn.startswith('look:'): state[cid]['視線'] = tokn[5:] if tokn[5:] != 'auto' else None
                        elif tokn.startswith('prop:'): state[cid]['小物'] = None if tokn[5:] == 'none' else tokn[5:]
                        elif tokn.startswith('face:'): state[cid]['向き'] = None if tokn[5:] == 'auto' else float(tokn[5:])
                        elif tokn.startswith('neck:'): state[cid]['首'] = float(tokn[5:])
                        elif tokn == 'warp': state[cid]['瞬間移動'] = True
                        elif tokn == 'frozen': state[cid]['凍結'] = True
                        elif tokn == 'unfrozen': state[cid].pop('凍結', None)
                        elif tokn in EMO_ADJ or tokn in ('cry', 'smilecry'): state[cid]['表情'] = tokn
                        else: state[cid]['動作'] = tokn
            for cid, pp in (b.get('pos') or {}).items(): pos[cid] = list(pp)
            if 'cam' in b: cam = b['cam']
            if 'set' in b: setn = b['set']
            if 'bgm' in b: bgm = b['bgm']
            subs = []
            if fn:
                segs = split_sub(b.get('sub', b['t'])); tot = sum(sum(len(l) for l in s) for s in segs)
                ts = sp
                for s in segs:
                    w = sum(len(l) for l in s) / tot; te = ts + (end - sp) * w
                    subs.append({'行': s, '開始': round(ts, 3), '終了': round(te, 3), '強調': b.get('hl', []) if isinstance(b.get('hl', []), list) else [b['hl']], '赤': bool(b.get('red'))})
                    ts = te
            sfxl = []
            for s in b.get('sfx', []) or []:
                nm, _, off = str(s).partition('@'); sfxl.append({'音': nm, '時刻': round(start + float(off or 0), 3)})
            fxl = []
            for f in b.get('fx', []) or []:
                f = dict(f); typ = next(iter(f)); val = f.pop(typ); obj = {'type': typ}
                if typ == 'stop': obj['what'] = val
                elif isinstance(val, str) and typ == 'tint': obj['mode'] = val
                elif isinstance(val, str) and typ == 'particles': obj['kind'] = val
                elif isinstance(val, str): obj['who' if val in chars else 'text'] = val
                elif isinstance(val, dict): obj.update(val)
                elif val is not None and typ in ('tint',): obj['mode'] = val
                elif val is not None and typ == 'particles': obj['kind'] = val
                elif val is not None: obj['value'] = val
                obj.update(f); fxl.append(obj)
            st = {cid: {k: v for k, v in state[cid].items() if v is not None} for cid in chars}
            for cid in chars:
                state[cid].pop('瞬間移動', None)
            beats_out.append({
                'シーン番号': i + 1, '話者': b.get('s'), '話者名': chars[b['s']]['name'] if b.get('s') else None,
                'セリフ': b.get('t'), '字幕': subs, '音声ファイル': f'声/{fn}' if fn else None,
                '開始': round(start, 3), '終了': round(end, 3), '発話開始': round(sp, 3),
                '位置': {cid: p[:] for cid, p in pos.items()}, '表情動作': st, 'カメラ': cam, '背景': setn,
                '効果音': sfxl, 'BGM': bgm, '特殊演出': fxl, '口パク': envelope(x) if fn else None, 'メモ': b.get('memo', '')})
        total = beats_out[-1]['終了'] + spec.get('tail', 0.1)
        if total > MAX_LEN and attempt < 3:
            speed_scale *= min(1.25, total / (MAX_LEN - 0.7)) ; print(f'  長さ {total:.2f}s → 読み上げ速度を {speed_scale:.3f} 倍にして再生成'); continue
        if total < MIN_LEN and attempt < 5 and speed_scale <= 0.95:
            sil = sum(b.get('d', 1.0) for b in spec['beats'] if 't' not in b) * silent_scale
            if sil > 0 and silent_scale < 1.49: silent_scale = min(1.5, silent_scale * (1 + (MIN_LEN + 0.4 - total) / sil)); print(f'  長さ {total:.2f}s → 無言の間を {silent_scale:.2f} 倍に'); continue
            spec['tail'] = spec.get('tail', 0.1) + (MIN_LEN + 0.2 - total); total = MIN_LEN + 0.2; print('  最後の余韻を延長')
        if total < MIN_LEN and attempt < 5 and speed_scale > 0.95:
            speed_scale *= max(0.86, (total - 3) / (MIN_LEN - 1.5)) ; print(f'  長さ {total:.2f}s → 読み上げ速度を {speed_scale:.3f} 倍にして再生成'); continue
        break
    # ミックス
    n = int(total * SR) + 1
    voice = np.zeros(n, np.float32); fxa = np.zeros(n, np.float32); music = np.zeros(n, np.float32)
    for b in beats_out:
        if b['音声ファイル']:
            x = read_wav(os.path.join(folder, b['音声ファイル'])); rms = np.sqrt(np.mean(x ** 2)) + 1e-9
            x = x * (0.12 / rms); pk = np.abs(x).max()
            if pk > 0.89: x *= 0.89 / pk
            mixin(voice, x, b['発話開始'])
        for s in b['効果音']:
            mixin(fxa, sfx(s['音']) * 0.42, s['時刻'])
    # BGM（区間ごとに切り替え、セリフ中は下げる）
    segs = []; cur_m = None
    for b in beats_out:
        if b['BGM'] != cur_m: segs.append([b['開始'], b['BGM']]); cur_m = b['BGM']
    for j, (t0, m) in enumerate(segs):
        t1 = segs[j + 1][0] if j + 1 < len(segs) else total
        if m in (None, 'stop', 'none'): continue
        tr = bgm_track(m, t1 - t0 + 0.5, t0)
        fade = int(0.25 * SR); tr[:fade] *= np.linspace(0, 1, fade); tr[-fade:] *= np.linspace(1, 0, fade)
        mixin(music, tr, t0)
    vb = np.abs(voice); k = int(0.15 * SR); sm = np.convolve(vb, np.ones(k) / k, mode='same')
    duck = 1 - 0.55 * np.clip(sm / 0.04, 0, 1)
    mix = voice + fxa + music * 0.55 * duck
    pk = np.abs(mix).max()
    mix = np.tanh(mix * 1.0) if pk > 1 else mix
    mix *= 0.93 / max(np.abs(mix).max(), 1e-6)
    wavfile.write(os.path.join(folder, 'mix.wav'), SR, (mix * 32767).astype(np.int16))
    meta = {'id': spec['id'], 'タイトル': spec['title'], 'ジャンル': spec.get('genre'), '長さ': round(total, 3), 'fps': 30, '解像度': [1080, 1920],
            '影': bool(spec.get('shadows')), '顔ライト': spec.get('facelight', 1.1), '黒板': spec.get('board'), '表記秒': spec.get('fiction_sec', 2.0),
            '音声クレジット': 'tohoku-f01 (CC BY 4.0, Tohoku University ICN Lab) / nitech-jp-atr503-m001 (Modified BSD)'}
    js = {'作品情報': meta, '登場人物': chars, '進行': beats_out}
    json.dump(js, open(os.path.join(folder, '進行表.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    shutil.copy(os.path.join(ROOT, 'engine', 'scene.html'), os.path.join(folder, 'scene.html'))
    print(f'{os.path.basename(folder)}: {total:.2f}s, {len(lines)} lines, speed x{speed_scale:.3f}')
    return total


if __name__ == '__main__':
    for f in sys.argv[1:]: build(f)
