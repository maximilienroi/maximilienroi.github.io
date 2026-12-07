# fnv.py — falling-notes video renderer (MAXRØ "playing the most famous songs" style), config-driven.
# usage: python3 fnv.py config.json preview T out.png | python3 fnv.py config.json full out.mp4
# Keeps the iPhone HLG HDR picture untouched; overlays converted SDR->HLG. See README.md for the config keys.
import sys, json, subprocess, os, numpy as np, pretty_midi as pm
from PIL import Image, ImageDraw, ImageFont, ImageFilter
CFG = json.load(open(sys.argv[1])); sys.argv = sys.argv[1:]
SRC = CFG['video']; WAV = CFG['audio']; MIDI = CFG['midi']
W, H = CFG.get('out_size', [2160, 3840]); FPS = 60000/1001
DUR = CFG['duration']; OFF_MIDI = CFG['off_midi']; OFF_WAV = CFG.get('off_wav', 0.0)
SW, SHH = CFG['src_size']; SX = W/SW; SY = H/SHH
HIT = int(CFG['hit_y_src']*SY); SPEED = CFG.get('speed', 1150)
NOTE = tuple(CFG.get('note_rgb', [26, 44, 120])); EDGE = tuple(CFG.get('edge_rgb', [88, 120, 220]))
FT = CFG.get('font_bold', '/home/claude/sd/fonts/tiktok-sans-latin-700.ttf')
FT6 = CFG.get('font', '/home/claude/sd/fonts/tiktok-sans-latin-600.ttf')
FCJK = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
BG = CFG.get('background', {'mode': 'black'})
IMGS = json.load(open(BG['events'])) if BG.get('mode') == 'photos' else []
# ---------- colour: sRGB (0..1) -> HLG signal (0..1) ----------
M709_2020 = np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]], np.float32)
def srgb_lin(x): return np.where(x <= 0.04045, x/12.92, ((x+0.055)/1.055)**2.4)
def hlg_oetf(E):
    a, b, c = 0.17883277, 0.28466892, 0.55991073
    E = np.clip(E, 0, 1)
    return np.where(E <= 1/12, np.sqrt(3*E), a*np.log(np.maximum(12*E-b, 1e-6))+c)
def to_hlg(rgb):  # rgb float32 0..1 sRGB, (...,3)
    lin = srgb_lin(rgb) @ M709_2020.T
    return hlg_oetf(lin*0.265).astype(np.float32)

# ---------- keyboard geometry (fitted on the real black keys) ----------
WHITE = [0, 2, 4, 5, 7, 9, 11]
def wpos(p):  # position in white-key units (key centre)
    o, s = divmod(p, 12)
    if s in WHITE: return o*7 + WHITE.index(s) + 0.5
    return o*7 + WHITE.index(s-1) + 1.0 + {1: -0.08, 3: 0.08, 6: -0.1, 8: 0.0, 10: 0.1}[s]
blk = [tuple(b) for b in CFG['black_keys']]   # [[midi_pitch, x_in_source_px], ...] from calib_keys.py
A = np.array([[wpos(p), 1] for p, _ in blk]); bx = np.array([x for _, x in blk])
U, B0 = np.linalg.lstsq(A, bx, rcond=None)[0]
def keyx(p): return (U*wpos(p)+B0)*SX
KW = U*SX  # white key width in output px
def isblack(p): return p % 12 not in WHITE

# ---------- MIDI ----------
mid = pm.PrettyMIDI(MIDI)
notes = sorted([n for i in mid.instruments for n in i.notes], key=lambda n: n.start)
NOTES = [dict(p=n.pitch, s=n.start-OFF_MIDI, e=n.end-OFF_MIDI, name=pm.note_number_to_name(n.pitch)[:-1].replace('#', '♯')) for n in notes]
ons = []
for n in NOTES:
    if not ons or n['s']-ons[-1] > 0.04: ons.append(n['s'])
CHORDS = [tuple(c) for c in CFG.get('chords', [])]   # [[video_time, 'Cmaj9'], ...]

# ---------- bubbles (white, black text, CapCut style) ----------
def segs(line, f, fc):
    out = []; cur = ''; curf = None
    for ch in line:
        ff = fc if ord(ch) > 0x2E80 else f
        if ff is not curf and cur: out.append((cur, curf)); cur = ''
        cur += ch; curf = ff
    if cur: out.append((cur, curf))
    return out
def bubble(text, size, padx=44, pady=26):
    f = ImageFont.truetype(FT6, size); fc = ImageFont.truetype(FCJK, int(size*0.95))
    lines = text.split('\n'); lh = size*1.2
    tl = lambda l: sum(ff.getlength(t) for t, ff in segs(l, f, fc))
    w = int(max(tl(l) for l in lines)+2*padx); h = int(lh*len(lines)+2*pady); r = int(size*0.55)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w-1, h-1), r, fill=(255, 255, 255, 255))
    for i, l in enumerate(lines):
        x = (w-tl(l))/2; y = pady+i*lh+(lh-size)/2-size*0.1
        for t, ff in segs(l, f, fc):
            d.text((x, y+(size*0.06 if ff is fc else 0)), t, font=ff, fill=(0, 0, 0, 255)); x += ff.getlength(t)
    return im
def prep(im):  # RGBA PIL -> (hlg rgb, alpha)
    a = np.asarray(im).astype(np.float32)/255
    return to_hlg(a[..., :3]), a[..., 3:4]
B_TITLE = prep(bubble(CFG['title'], 84))
B_SONG = prep(bubble(CFG['song'], 84))
B_CH = {c: prep(bubble(c, 96, padx=52, pady=24)) for _, c in CHORDS}
TITLE_CY, SONG_CY, CHORD_CY = CFG.get('title_cy', 640), CFG.get('song_cy', 1010), CFG.get('chord_cy', 2842)

# ---------- photo panel ----------
PH = HIT
GR = {
 'day':   dict(mul=(1.0, 1.0, 1.0),   gain=0.92, gamma=1.05, sat=1.0),
 'golden':dict(mul=(1.18, 0.93, 0.66), gain=0.92, gamma=1.08, sat=1.15),
 'dusk':  dict(mul=(1.05, 0.78, 1.02), gain=0.80, gamma=1.12, sat=1.1),
 'night': dict(mul=(0.5, 0.62, 1.0),  gain=0.8, gamma=1.35, sat=0.8),
 'dim':   dict(mul=(0.9, 0.92, 1.0),   gain=0.62, gamma=1.25, sat=0.6),
 'cold':  dict(mul=(0.84, 0.98, 1.16), gain=0.85, gamma=1.08, sat=0.9),
 'red':   dict(mul=(1.2, 0.35, 0.35),  gain=0.55, gamma=1.3, sat=1.2),
}
def grade(a, g):
    p = GR[g]; lum = a.mean(2, keepdims=True); a = lum+(a-lum)*p['sat']
    a = np.clip(a*np.array(p['mul'], np.float32), 0, 1)**p['gamma']*p['gain']
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    v = 1-0.35*(((xx/a.shape[1]-0.5)*1.6)**2+((yy/a.shape[0]-0.45)*1.3)**2)
    return np.clip(a*v[..., None], 0, 1).astype(np.float32)
def load_photo(fn):
    im = Image.open(fn).convert('RGB'); iw, ih = im.size
    s = max(W/iw, PH/ih); im = im.resize((int(iw*s+1), int(ih*s+1)), Image.LANCZOS)
    x = (im.width-W)//2; y = (im.height-PH)//2
    a = np.asarray(im.crop((x, y, x+W, y+PH))).astype(np.float32)/255
    g = np.linspace(0, 1, PH)[:, None, None]
    a = a*(1-0.35*np.clip((g-0.55)/0.45, 0, 1))   # gentle darkening towards the keys so the notes read
    return a
_cache = {}
_raw = {}
def photo(i):
    i = min(i, len(IMGS)-1); fn, g = IMGS[i]
    if (fn, g) not in _cache:
        _cache.clear()
        if fn not in _raw: _raw.clear(); _raw[fn] = load_photo(fn)
        _cache[(fn, g)] = to_hlg(grade(_raw[fn], g))
    return _cache[(fn, g)]
    return _cache[i]

# ---------- note bars layer (drawn in sRGB then converted) ----------
FN = ImageFont.truetype(FT, 44)
def bars_layer(t):
    lay = Image.new('RGBA', (W, PH), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    glow = Image.new('RGBA', (W, PH), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    for n in NOTES:
        y1 = HIT-(n['s']-t)*SPEED; y0 = HIT-(n['e']-t)*SPEED
        if y1 < 0 or y0 > PH: continue
        bw = KW*(0.62 if isblack(n['p']) else 0.86); cx = keyx(n['p'])
        x0, x1 = cx-bw/2, cx+bw/2; yy0, yy1 = max(y0, -50), min(y1, PH)
        if yy1-yy0 < 2: continue
        g.rounded_rectangle((x0-6, yy0-6, x1+6, yy1+6), 18, fill=(80, 120, 255, 150))
        d.rounded_rectangle((x0, yy0, x1, yy1), 14, fill=NOTE+(255,), outline=EDGE+(255,), width=4)
        if yy1-yy0 > 70:
            tw = FN.getlength(n['name']); d.text((cx-tw/2, yy1-62), n['name'], font=FN, fill=(255, 255, 255, 255))
    glow = glow.resize((W//4, PH//4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3.5)).resize((W, PH), Image.BILINEAR)
    out = Image.alpha_composite(glow, lay)
    # hit line glow on sounding keys
    hl = Image.new('RGBA', (W, PH), (0, 0, 0, 0)); h = ImageDraw.Draw(hl)
    for n in NOTES:
        if n['s'] <= t < n['e']:
            cx = keyx(n['p']); h.ellipse((cx-KW*0.9, PH-40, cx+KW*0.9, PH+40), fill=(120, 160, 255, 200))
    out = Image.alpha_composite(out, hl.resize((W//4, PH//4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4.5)).resize((W, PH), Image.BILINEAR))
    return out

# ---------- bottom keyboard strip ----------
LO, HI = CFG.get('strip_range', [36, 84])     # C2 .. C6
SY0, SH = CFG.get('strip_y', 3070), 300
nwhite = sum(1 for p in range(LO, HI+1) if not isblack(p)); sw = W/nwhite
FL = ImageFont.truetype(FT, 34)
def strip(t):
    on = {n['p'] for n in NOTES if n['s'] <= t < n['e']}
    im = Image.new('RGBA', (W, SH), (0, 0, 0, 0)); d = ImageDraw.Draw(im); xs = {}
    i = 0
    for p in range(LO, HI+1):
        if isblack(p): continue
        x = i*sw; xs[p] = x
        d.rectangle((x+1, 0, x+sw-2, SH), fill=(NOTE if p in on else (238, 238, 238))+(255,))
        if p % 12 == 0: d.text((x+sw/2-FL.getlength(f'C{p//12-1}')/2, SH-52), f'C{p//12-1}', font=FL, fill=(255, 255, 255, 255) if p in on else (90, 90, 90, 255))
        i += 1
    for p in range(LO, HI+1):
        if not isblack(p): continue
        x = xs[p-1]+sw*0.68
        d.rectangle((x, 0, x+sw*0.62, SH*0.62), fill=(NOTE if p in on else (25, 25, 25))+(255,))
    return im

def compose(fr, t):
    """fr: float32 HLG signal (H,W,3) 0..1"""
    # image index: one new photo per note onset, with a short brightness pop
    k = sum(1 for o in ons if o <= t); last = max([o for o in ons if o <= t], default=-9)
    pop = 1+0.28*np.exp(-(t-last)/0.12) if t-last < 0.6 else 1.0
    mode = BG.get('mode', 'black')
    if mode == 'photos':                      # new photo / new grade on every note (events list)
        panel = np.clip(photo(k)*pop**0.45, 0, 1)
    elif mode == 'pulse':                     # colour wash that changes on every note
        cols = BG.get('colours', [[20, 30, 70], [60, 30, 80], [15, 50, 70], [70, 40, 30]])
        c = np.array(cols[k % len(cols)], np.float32)/255*min(pop, 1.3)
        g = np.linspace(1.0, 0.35, PH, dtype=np.float32)[:, None, None]
        panel = to_hlg(np.clip(c*g*np.ones((1, W, 1), np.float32), 0, 1))
    else:                                     # classic black
        panel = np.zeros((PH, W, 3), np.float32)
    bl = np.asarray(bars_layer(t)).astype(np.float32)/255
    a = bl[..., 3:4]; rows = np.where(a[..., 0].max(axis=1) > 0)[0]
    if len(rows):
        r0, r1 = rows[0], rows[-1]+1; aa = a[r0:r1]
        panel[r0:r1] = panel[r0:r1]*(1-aa)+to_hlg(bl[r0:r1, :, :3])*aa
    fr[:PH] = panel
    fr[PH-3:PH+2] = to_hlg(np.array([0.45, 0.55, 0.95], np.float32))   # thin blue hit line
    s = np.asarray(strip(t)).astype(np.float32)/255
    reg = fr[SY0:SY0+SH]; reg[:] = reg*(1-s[..., 3:4])+to_hlg(s[..., :3])*s[..., 3:4]
    def put(b, cy):
        rgb, al = b; h, w = al.shape[:2]; x = (W-w)//2; y = int(cy-h/2)
        r = fr[y:y+h, x:x+w]; r[:] = r*(1-al)+rgb*al
    put(B_TITLE, TITLE_CY)
    if t >= 0.9: put(B_SONG, SONG_CY)
    ch = [c for t0, c in CHORDS if t0 <= t]
    if ch and t >= ons[0]-0.05: put(B_CH[ch[-1]], CHORD_CY)
    return fr

DEC = ['ffmpeg', '-v', 'error']
VF = f'scale={W}:{H}:flags=lanczos:in_color_matrix=bt2020:in_range=tv,format=rgb48le'
if sys.argv[1] == 'preview':
    t = float(sys.argv[2])
    raw = subprocess.run(DEC+['-ss', str(t), '-i', SRC, '-frames:v', '1', '-vf', VF, '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint16).reshape(H, W, 3).astype(np.float32)/65535
    fr = compose(fr, t)
    a, b, c = 0.17883277, 0.28466892, 0.55991073
    E = np.where(fr <= 0.5, fr**2/3, (np.exp((fr-c)/a)+b)/12)
    E = E/0.265
    lin = E @ np.linalg.inv(M709_2020).T
    srgb = np.where(lin <= 0.0031308, 12.92*lin, 1.055*np.clip(lin, 0, None)**(1/2.4)-0.055)
    Image.fromarray((srgb.clip(0, 1)*255).astype(np.uint8)).save(sys.argv[3])
else:
    out = sys.argv[2]
    dec = subprocess.Popen(DEC+['-i', SRC, '-vf', VF, '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s', f'{W}x{H}', '-r', '60000/1001', '-i', '-',
        '-ss', str(OFF_WAV), '-i', WAV, '-map', '0:v', '-map', '1:a', '-shortest',
        '-af', f'afade=t=out:st={DUR-1.2}:d=1.2',
        '-vf', 'scale=out_color_matrix=bt2020:out_range=tv,format=yuv420p10le', '-c:v', 'libx265', '-preset', 'fast', '-b:v', '45M', '-tag:v', 'hvc1',
        '-x265-params', 'colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited:log-level=error',
        '-color_primaries', 'bt2020', '-color_trc', 'arib-std-b67', '-colorspace', 'bt2020nc', '-color_range', 'tv',
        '-c:a', 'aac', '-b:a', '320k', '-ar', '48000', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    fs = W*H*6; i = 0
    while True:
        buf = dec.stdout.read(fs)
        if len(buf) < fs: break
        fr = np.frombuffer(buf, np.uint16).reshape(H, W, 3).astype(np.float32)/65535
        enc.stdin.write((compose(fr, i/FPS).clip(0, 1)*65535).astype(np.uint16).tobytes()); i += 1
        if i % 120 == 0: print('frame', i, flush=True)
    enc.stdin.close(); enc.wait(); print('frames', i)
