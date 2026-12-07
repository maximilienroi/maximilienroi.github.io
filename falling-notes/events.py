# events.py n_events out.json img1.jpg img2.jpg ...  -> photo/grade event list for fnv.py (background mode "photos").
# Each photo is shown for 1-3 notes with a different colour grade each time (day -> golden -> dusk -> night arc over the video),
# like the visual-novel edits: sometimes a new picture, sometimes the same picture re-lit. Grades: day golden dusk night dim cold red.
import sys, json, random
n = int(sys.argv[1]); out = sys.argv[2]; imgs = sys.argv[3:]; random.seed(7)
arc = ['day', 'golden', 'cold', 'dusk', 'night', 'dim']
ev = []; i = 0
while len(ev) < n:
    stage = arc[min(len(arc)-1, int(len(ev)/n*len(arc)))]
    nxt = arc[min(len(arc)-1, arc.index(stage)+1)]
    img = imgs[i % len(imgs)]; i += 1
    for g in [stage, nxt][:random.choice([1, 2, 2])]: ev.append([img, g])
json.dump(ev[:n], open(out, 'w'), indent=0); print(len(ev[:n]), 'events ->', out)
