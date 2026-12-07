# calib_keys.py video.mov [time] -> prints black-key x centres + keyboard top edge (source pixels) and a check image.
# Then name the octave: give the MIDI pitch of the FIRST F# group key (e.g. 42 = F#2) -> black_keys list for the config.
import sys, subprocess, numpy as np
from PIL import Image, ImageDraw
src = sys.argv[1]; t = sys.argv[2] if len(sys.argv) > 2 else '0.2'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', t, '-i', src, '-frames:v', '1', '/tmp/kb.png'])
im = np.asarray(Image.open('/tmp/kb.png').convert('L')).astype(float); H, W = im.shape
# keyboard top edge = strongest dark->bright transition in the middle third
prof = im[:, W//3:2*W//3].mean(1); edge = int(np.argmax(np.diff(prof[H//4:3*H//4]))+H//4)
row = im[edge+30] < 90; xs = []; i = 0
while i < W:
    if row[i]:
        j = i
        while j < W and row[j]: j += 1
        if 8 < j-i < 40: xs.append((i+j-1)/2)
        i = j
    else: i += 1
gaps = np.diff(xs); print('top edge y =', edge); print('black key x =', [round(x, 1) for x in xs]); print('gaps =', np.round(gaps))
big = np.median(gaps)*1.3
groups = []; cur = [xs[0]]
for x, g in zip(xs[1:], gaps):
    if g > big: groups.append(cur); cur = [x]
    else: cur.append(x)
groups.append(cur); print('group sizes =', [len(g) for g in groups], '(3 = F# G# A#, 2 = C# D#)')
