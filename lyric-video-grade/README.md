# Lyric video: motion + colour grade

Adds motion-graphics camera moves and an HD colour grade to the footage in a
1920×1080 / 25 fps lyric video. **The lyrics and the voice are not changed.**

| Rows      | Content       | Treatment                                     |
|-----------|---------------|-----------------------------------------------|
| 0–109     | black bar     | copied unchanged                              |
| 110–879   | footage/photos| animated + graded                             |
| 880–1079  | lyric band    | copied unchanged (diff vs source ≈ 0.07/255)  |
| audio     | voice/nasheed | `-c:a copy`, MD5-identical to the source      |

## Motion (`scripts/animate.py`)
- Every shot gets an eased zoom / pan / slight rotation. Values ping-pong
  between keyframes at the shot boundaries, so the motion never jumps, even
  when a dissolve is detected a little early or late.
- A short punch-in and a warm light-leak sweep play over each transition.
- A zoom-out reveal plays at the start.

## Grade (`scripts/render.sh`)
Contrast/saturation lift, a gentle S-curve, teal shadows with warm highlights,
a soft bloom, sharpening, a vignette and fine grain.

## Usage
```sh
pip install numpy opencv-python-headless
scripts/shots.py SRC > scripts/cuts.txt     # shot boundaries (dissolve-aware)
scripts/render.sh SRC master.mp4            # CRF 17 master (~350 MB)
scripts/deliver.sh master.mp4 final.mp4     # ~89 MB upload copy
```
`render.sh SRC out.mp4 "-t 20"` renders a 20-second preview.
