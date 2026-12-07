# sync.py video.mov audio.wav midi.mid -> offsets: wav_time = video_time + off_wav ; midi_time = video_time + off_midi
import sys, subprocess, numpy as np, librosa, pretty_midi as pm
v, a, m = sys.argv[1:4]
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-vn', '-ac', '1', '-ar', '22050', '/tmp/phone.wav'])
pa, sr = librosa.load('/tmp/phone.wav', sr=22050); wa, _ = librosa.load(a, sr=22050)
ea = librosa.onset.onset_strength(y=pa, sr=sr); eb = librosa.onset.onset_strength(y=wa, sr=sr)
c = np.correlate(eb-eb.mean(), ea-ea.mean(), 'full'); off_wav = (c.argmax()-(len(ea)-1))*512/sr
won = librosa.onset.onset_detect(y=wa, sr=sr, units='time')
mon = sorted(n.start for i in pm.PrettyMIDI(m).instruments for n in i.notes)
off_mw = mon[0]-won[0]
print(f'off_wav = {off_wav:.3f}   off_midi = {off_wav+off_mw:.3f}   (check: midi first note {mon[0]:.3f}, wav first onset {won[0]:.3f})')
