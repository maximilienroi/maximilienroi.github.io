# synth_match.py — render a MIDI with the Salamander grand (git clone sfzinstruments/SalamanderGrandPiano to /tmp/sgp), pedal held per bar,
# then match long-term spectrum + reverb to a REFERENCE recording (env REF=path REF_END=seconds, RT/WET for reverb). Edit OFF/bars/paths at the top.
import numpy as np, soundfile as sf, pretty_midi as pm, scipy.signal as ss, os, sys
SR = 48000; OFF = 5.37; DUR = 22.7
SMP = '/tmp/sgp/Samples'
NAMES = {'C':0,'D#':3,'F#':6,'A':9}
avail = {}
for f in os.listdir(SMP):
    if not f.endswith('.flac') or 'v' not in f: continue
    n, v = f[:-5].rsplit('v', 1)
    if not v.isdigit(): continue
    k = [k for k in NAMES if n.startswith(k) and n[len(k):].lstrip('-').isdigit()]
    if not k: continue
    k = max(k, key=len); octv = int(n[len(k):]); midi = 12*(octv+1)+NAMES[k]
    avail.setdefault(midi, {})[int(v)] = os.path.join(SMP, f)
_cache = {}
def sample(midi, layer):
    if (midi, layer) not in _cache:
        x, sr = sf.read(avail[midi][layer], dtype='float32')
        if x.ndim == 1: x = np.stack([x, x], 1)
        if sr != SR: x = ss.resample_poly(x, SR, sr, axis=0)
        _cache[(midi, layer)] = x
    return _cache[(midi, layer)]

m = pm.PrettyMIDI('/tmp/bs/bs.mid')
notes = sorted([n for i in m.instruments for n in i.notes], key=lambda n: n.start)
bars = [5.785, 8.445, 11.058, 13.765, 16.556, 19.311, 22.066, 24.772]   # chord starts (midi time)
def pedal_off(t):   # pedal lifted just before the next chord
    nxt = [b for b in bars if b > t + 0.05]
    return (nxt[0] - 0.04) if nxt else 1e9
out = np.zeros((int((DUR+1)*SR), 2), np.float32)
for n in notes:
    keys = np.array(sorted(avail)); base = keys[np.argmin(np.abs(keys - n.pitch))]
    layer = int(np.clip(round(n.velocity/127*16), 1, 16)); layer = min(avail[base], key=lambda L: abs(L-layer))
    x = sample(base, layer)
    ratio = 2**((n.pitch-base)/12)
    if ratio != 1:
        L = int(len(x)/ratio); idx = np.arange(L)*ratio
        x = np.stack([np.interp(idx, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1).astype(np.float32)
    t0 = n.start - OFF; end = max(n.end, pedal_off(n.start)) - OFF
    s0 = int(t0*SR); L = min(len(x), int((end - t0 + 0.35)*SR), len(out)-max(s0, 0))
    if s0 < 0 or L <= 0: continue
    env = np.ones(L, np.float32); r = int(0.3*SR); rel0 = int((end-t0)*SR)
    if rel0 < L: env[rel0:] = np.exp(-np.arange(L-rel0)/(0.08*SR))
    out[s0:s0+L] += x[:L]*env[:, None]*(n.velocity/100)**1.2
sf.write('/tmp/bs/dry.wav', out, SR)

# ---- match to the original intro (solo piano, same arpeggios) ----
o, osr = sf.read('/tmp/bs/insp/orig_Bandcamp.wav', dtype='float32'); o = o[:int(17.6*osr)]
if osr != SR: o = ss.resample_poly(o, SR, osr, axis=0)
def ltas(x):
    f, p = ss.welch(x.mean(1), SR, nperseg=8192); return f, p
def reverb(x, rt60, wet):
    n = int(rt60*1.2*SR); t = np.arange(n)/SR
    rng = np.random.default_rng(3)
    ir = np.stack([rng.standard_normal(n)*np.exp(-6.9*t/rt60) for _ in (0, 1)], 1).astype(np.float32)
    ir[:int(0.012*SR)] = 0; ir /= np.sqrt((ir**2).sum(0))
    w = np.stack([ss.fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in (0, 1)], 1)
    return x*(1-wet) + w*wet
RT, WET = float(os.environ.get('RT', '2.2')), float(os.environ.get('WET', '0.35'))
y = reverb(out, RT, WET)
f, po = ltas(o); _, py = ltas(y[int(0.4*SR):int(18*SR)])
g = np.sqrt((po+1e-12)/(py+1e-12))
# smooth gain in 1/3-octave bands, limit to +/-15 dB
lf = np.log2(np.maximum(f, 20)); gs = np.array([np.exp(np.mean(np.log(g[(lf > l-1/6) & (lf < l+1/6)] + 1e-9))) if ((lf > l-1/6) & (lf < l+1/6)).any() else 1 for l in lf])
gs = np.clip(gs, 10**(-15/20), 10**(15/20)); gs[f < 25] = gs[f >= 25][0]; gs /= gs[(f > 800) & (f < 1200)].mean()
fir = ss.firwin2(4097, f/(SR/2), gs, fs=2)
y = np.stack([ss.fftconvolve(y[:, c], fir)[2048:2048+len(y)] for c in (0, 1)], 1)
y = y[:int(DUR*SR)]
fade = int(1.2*SR); y[-fade:] *= np.linspace(1, 0, fade)[:, None]
y /= np.abs(y).max()/0.7
sf.write('/tmp/bs/piano_match.wav', y.astype(np.float32), SR)
print('ok', RT, WET)
