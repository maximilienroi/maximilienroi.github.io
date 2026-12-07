# Falling-notes video toolkit (MAXRØ piano videos)

Free Python scripts for building a "playing the most famous songs" style video without spending Claude credits on each step. You need Python with numpy, pillow, pretty_midi, librosa, soundfile and scipy, plus ffmpeg.

## Inputs (one folder per song)
- Hand video from above (iPhone, HLG HDR is fine).
- MIDI exported from Logic.
- Optionally the Logic audio.

## Steps

1. **Find the keys:** `python3 calib_keys.py hands.mov`
   - Prints the keyboard top edge (`hit_y_src`) and the x position of every black key.
   - The group sizes show where the F# G# A# triplets and C# D# pairs are. Give each black key its MIDI pitch, for example the first triplet is F#2 = 42. Put the pairs into `black_keys` as [pitch, x].
   - Check it by drawing C lines on a frame where a known note is struck.
2. **Sync:** `python3 sync.py hands.mov logic.wav song.mid`
   - Gives `off_wav` and `off_midi` (offsets measured from the start of the video).
3. **Sound (optional):** `synth_match.py` re-renders the MIDI with a sampled grand piano, with the pedal held for each bar.
   - It then matches the EQ and reverb of a reference recording, such as the original song's solo-piano intro.
   - Use it when the Logic sound is not the one wanted. Its output is already aligned to the video, so set `off_wav = 0`.
4. **Background photos (optional):**
   - Search with `python3 commons_search.py "term" "term"`, then download with `python3 commons_download.py`. Downloads are free-licence only, with credits saved in `meta2.json`.
   - Build the photo list with `python3 events.py <number of notes + 1> events.json photo1.jpg photo2.jpg ...`, or write the list by hand.
5. **Config:** copy `bluesky_part9.json` and change the paths, title, song, chords (`[video_time, name]`), colour and background.
6. **Preview a frame:** `python3 fnv.py config.json preview 9.6 frame.png`. Send this to Max before rendering.
7. **Render:** `python3 fnv.py config.json full master.mp4`
   - Renders a 4K HLG master, about 1 frame per second.
   - Then make the 1080×1920 versions: Instagram around −17 LUFS with peaks at −2 dB, TikTok around −12.5 LUFS.

## Background modes (`background.mode`)
- `black`: the classic Falling Notes look.
- `photos`: a new photo, or the same photo re-lit with a different colour grade, on every note, with a short brightness pop. Grades are day, golden, cold, dusk, night, dim and red.
- `pulse`: a colour wash that changes on every note. `colours` is a list of RGB values.

## Rules kept by the scripts
- The original video's lighting is never changed. Only the overlays are converted into the HDR picture.
- Bubbles are white with black text. The chord bubble sits halfway between the real keys and the bottom keyboard strip.
- Falling notes are one colour and show the note name.
