"""Minimal mix for 王阳明·心外无物 -> out/mix.wav. Kokoro voice bed + a light synthesized
room/chalk layer (no recorded foley, no numba, no sample library). Levelled to ~-14 LUFS.
Run from the project dir after events.json exists.
"""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get('LIB', '/tmp/lemo-opuscar')
sys.path.insert(0, LIB)
_t = time.time()
import numpy as np, soundfile as sf, soxr, json
from core.audio.sfx import SR, add, brown, lp, thump, whoosh, clack, noise, hp
print('import', round(time.time() - _t, 1), flush=True)

EV = json.load(open(os.path.join(HERE, 'events.json')))
DUR = EV['dur']; ev = EV['ev']; N = int(round(DUR * SR))
vo = {e['id']: e['t'] for e in ev if e['type'] == 'vo'}
voice, fx = np.zeros((N, 2), np.float32), np.zeros((N, 2), np.float32)
rng = np.random.default_rng(7)


def fade(x, a=.004, b=.03):
    n = len(x); a, b = min(int(a * SR), n // 2), min(int(b * SR), n // 2)
    x = x.copy(); x[:a] *= np.linspace(0, 1, a); x[n - b:] *= np.linspace(1, 0, b); return x


# voice (Kokoro)
for vid, t in vo.items():
    p = os.path.join(HERE, 'vo', vid + '.wav')
    if not os.path.exists(p): continue
    x, sr = sf.read(p, dtype='float32')
    if x.ndim > 1: x = x.mean(1)
    x = soxr.resample(x, sr, SR).astype(np.float32)
    x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * .3
    add(voice, x, t, 1.0, 0)
print('voice', round(time.time() - _t, 1), flush=True)

from scipy.ndimage import uniform_filter1d
vpres = np.abs(voice[:, 0]); k = int(.25 * SR)
vpres = np.clip(uniform_filter1d(vpres, size=k, mode='nearest') / (vpres.max() + 1e-9) * 3, 0, 1)

# a quiet chalk grain bed (one pre-filtered 2 s bed, reused) - keeps the board feeling alive without 126 filters
BED = hp(noise(2.0) * .5, 2500).astype(np.float32); BED /= np.abs(BED).max() + 1e-9


def chalk(d, v):
    L = int((d + .05) * SR); i = int(rng.integers(max(1, len(BED) - L)))
    out = np.zeros(L, np.float32)
    if L <= len(BED): out[:L] = BED[i:i + L]
    else: out[:len(BED)] = BED; out[len(BED):] = BED[rng.integers(len(BED)):]
    a = int(.012 * SR); env = np.ones(L); env[:a] *= np.linspace(.3, 1, a); env[-int(.04 * SR):] *= np.linspace(1, 0, int(.04 * SR))
    return (out * env * v).astype(np.float32)


for e in ev:
    if e['type'] != 'chalk' or e['t'] < 0: continue
    d = max(.04, e.get('d', .1)); size = min(1.0, e.get('len', 300) / 700)
    add(fx, chalk(d, (.08 + .22 * size) * (.8 if not e.get('big') else 1.2)), e['t'], 1.0, e.get('pan', 0))
print('chalk', round(time.time() - _t, 1), flush=True)

room = lp(brown(DUR), 900) * .004; fx[:, 0] += room[:N]; fx[:, 1] += np.roll(room, 997)[:N]
for e in [x for x in ev if x['type'] == 'slide']:
    add(fx, thump(v=.6, f=60) * .6, e['t'] + e.get('d', .8), 1.0, .3)
for e in [x for x in ev if x['type'] == 'whip']:
    add(fx, whoosh(.32, .7) * .35, e['t'] - .05, 1.0, -.3)
for e in [x for x in ev if x['type'] == 'tap']:
    add(fx, clack(v=1) * .4, e['t'], 1.0, 0)
bed = lp(brown(DUR), 400) * .004
mix = voice * 1.0 + fx * .8 + np.stack([bed, np.roll(bed, 733)], 1).astype(np.float32) * .6 * (1 - .85 * vpres)[:, None]
print('sum', round(time.time() - _t, 1), flush=True)


def lufs(x):
    from scipy.signal import lfilter
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]
    b2, a2 = [1, -2, 1], [1, -1.99004745483398, .99007225036621]
    y = lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0); blk = int(.4 * SR); hop = int(.1 * SR)
    ms = np.array([np.mean(np.sum(y[i:i + blk] ** 2, 1)) for i in range(0, max(1, len(y) - blk), hop)])
    l = -.691 + 10 * np.log10(ms + 1e-12); g0 = -.691 + 10 * np.log10(ms[ms > -70].mean()) - 10
    ms = ms[-.691 + 10 * np.log10(ms + 1e-12) > g0]; return -.691 + 10 * np.log10(ms.mean())


def limit2(x, ceil=.65, look=.004):
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    n = int(look * SR); m = maximum_filter1d(np.abs(x).max(1), size=2 * n + 1)
    g = uniform_filter1d(np.minimum(1, ceil / np.maximum(m, 1e-9)), size=n); return x * g[:, None]


for _ in range(3):
    print('pass', _); mix *= 10 ** ((-14 - lufs(mix)) / 20); mix = limit2(mix)
mix = mix[:N].astype(np.float32)
if len(mix) < N: mix = np.pad(mix, ((0, N - len(mix)), (0, 0)))
sf.write(os.path.join(HERE, 'out', 'mix.wav'), mix, SR, subtype='PCM_24')
print(f'out/mix.wav {DUR:.2f}s {lufs(mix):.1f} LUFS peak {20*np.log10(np.abs(mix).max()):.1f} dBFS total {time.time()-_t:.0f}s', flush=True)
