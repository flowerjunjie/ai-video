"""王阳明·心外无物 水墨 mix -> out/mix.wav. Kokoro cmn 人声 + 合成水墨音效(墨滴/落笔/朱印/纸面 room). 自包含, 无 numba/采样库."""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get('LIB', '/tmp/lemo-opuscar')
sys.path.insert(0, LIB)
_t = time.time()
import numpy as np, soundfile as sf, soxr, json
from core.audio.sfx import SR, add, noise, brown, lp, hp, whoosh, thump, clack
from scipy.ndimage import uniform_filter1d, maximum_filter1d
print('import', round(time.time() - _t, 1), flush=True)

EV = json.load(open(os.path.join(HERE, 'events.json')))
DUR = EV['dur']; ev = EV['ev']; N = int(round(DUR * SR))
vo = {e['id']: e['t'] for e in ev if e['type'] == 'vo'}
voice, fx = np.zeros((N, 2), np.float32), np.zeros((N, 2), np.float32)
rng = np.random.default_rng(11)


def _d(a, d):
    L = int(d * SR); out = np.zeros(L, np.float32)
    m = min(len(a), L)
    out[:m] = a[:m] if a.ndim == 1 else a[:m, 0]
    return out


def drip(d=.25, v=1.0):
    t = np.arange(int(d * SR)) / SR
    f = 1200 - 700 * (t / d)
    carrier = np.sin(2 * np.pi * f * t) * np.exp(-t / .02)
    wet = lp(noise(d), 900) * np.exp(-t / .04) * .5
    return (carrier * .8 + wet) * v


def brush(d=.4, v=1.0):
    t = np.arange(int((d + .15) * SR)) / SR
    n = noise(d + .15)
    return (lp(n, 3000) * np.exp(-t / .1) * .5 + lp(n, 500) * .3) * v


def sealSfx(d=.3, v=1.0):
    n = noise(d)
    knock = lp(n, 700) * np.exp(-np.arange(len(n)) / (SR * .012)) * .8
    paper = hp(noise(d), 3000) * np.exp(-np.arange(len(n)) / (SR * .04)) * .2
    return (knock + paper) * v


for vid, t in vo.items():
    p = os.path.join(HERE, 'vo', vid + '.wav')
    if not os.path.exists(p): continue
    x, sr = sf.read(p, dtype='float32')
    if x.ndim > 1: x = x.mean(1)
    x = soxr.resample(x, sr, SR).astype(np.float32)
    x = x / (np.sqrt(np.mean(x ** 2)) + 1e-9) * .34
    add(voice, x, t, 1.0, 0)
print('voice', round(time.time() - _t, 1), flush=True)

for e in ev:
    if e['type'] == 'drip': add(fx, _d(drip(e.get('d', .25), e.get('gain', 1.0)), e.get('d', .25)), e['t'], 1.0, 0)
    elif e['type'] == 'brush': add(fx, _d(brush(e.get('d', .4), e.get('gain', 1.0)), e.get('d', .4) + .15), e['t'], 1.0, 0)
    elif e['type'] == 'seal': add(fx, _d(sealSfx(.3, e.get('gain', 1.0)), .3), e['t'], 1.0, -.2)
print('fx', round(time.time() - _t, 1), flush=True)

# 纸面 room bed (quiet brown low-pass)
bed = lp(brown(DUR), 320) * .006
vpres = np.abs(voice[:, 0]); k = int(.2 * SR)
vpres = np.clip(uniform_filter1d(vpres, size=k, mode='nearest') / (vpres.max() + 1e-9) * 3, 0, 1)
mix = voice + fx * .8 + np.stack([bed, np.roll(bed, 617)], 1).astype(np.float32) * .7 * (1 - .9 * vpres)[:, None]
print('sum', round(time.time() - _t, 1), flush=True)


def lufs(x):
    from scipy.signal import lfilter
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585]
    b2, a2 = [1, -2, 1], [1, -1.99004745483398, .99007225036621]
    y = lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0); blk = int(.4 * SR); hop = int(.1 * SR)
    ms = np.array([np.mean(np.sum(y[i:i + blk] ** 2, 1)) for i in range(0, max(1, len(y) - blk), hop)])
    l = -.691 + 10 * np.log10(ms + 1e-12); g0 = -.691 + 10 * np.log10(ms[ms > -70].mean()) - 10
    ms = ms[-.691 + 10 * np.log10(ms + 1e-12) > g0]; return -.691 + 10 * np.log10(ms.mean())


def limit2(x, ceil=.5, look=.004):
    n = int(look * SR); m = maximum_filter1d(np.abs(x).max(1), size=2 * n + 1)
    g = uniform_filter1d(np.minimum(1, ceil / np.maximum(m, 1e-9)), size=n); return x * g[:, None]


for _ in range(3):
    mix *= 10 ** ((-14 - lufs(mix)) / 20); mix = limit2(mix)
mix = mix[:N].astype(np.float32)
if len(mix) < N: mix = np.pad(mix, ((0, N - len(mix)), (0, 0)))
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
sf.write(os.path.join(HERE, 'out', 'mix.wav'), mix, SR, subtype='PCM_24')
print(f'out/mix.wav {DUR:.2f}s {lufs(mix):.1f} LUFS peak {20 * np.log10(np.abs(mix).max()):.1f} dBFS total {time.time() - _t:.0f}s', flush=True)
