# রমজানের পরশ সিজন ৬ — Facebook feed ad (4:5)

A narration-driven motion-graphics ad for Katib TV's school Qur'an-recitation reality show, built from the
`Facebook_Ads_Motion_Graphics_Project` asset ZIP. The edit is code: a Python compositor renders every frame, synthesizes
the sound effects, and ffmpeg encodes the result.

## Deliverables (`delivery/`)

| File | What it is |
| --- | --- |
| `Ramjaner_Porosh_S6_FB_Feed_4x5_1080x1350.mp4` | Final ad: 1080×1350 (4:5), H.264 High, yuv420p, BT.709 SDR, 30 fps, AAC 48 kHz stereo 192 kb/s, 68.17 s, −14.2 LUFS / −1.1 dBTP |
| `Ramjaner_Porosh_S6_Captions.srt` | The supplied SRT's words, unchanged, grouped into short caption pages with word-refined timing. It is a sidecar file for Facebook's optional captions; the video itself has no burned-in subtitles |

`prep.py` also writes `Money_Animation_Keyed_Alpha_ProRes4444.mov` (keyed money animation with alpha). It is ~78 MB, so it
is delivered as an upload rather than committed.

## How the edit is built (`src/`)

| Module | Role |
| --- | --- |
| `timing.py` | Parses the SRT, detects pauses in the voice-over, and spreads each cue's words over its speech time; pauses snap to word boundaries. All animation timing derives from this. `pages()` groups words into the pages of the sidecar SRT. |
| `prep.py` | Extracts the footage ranges used (30 fps), face-tracks the close-ups for auto-reframing, chroma-keys the green-screen money animation (green-dominance key, edge choke and despill), and cuts the round logo badge from its square backing without altering the design. |
| `lib.py` | Compositing primitives: Bengali text sprites shaped with HarfBuzz/raqm, easing, 4:5 crop windows (never stretched), grade and vignette, brand backgrounds (Islamic star lattice, rays, particles), and the transitions (zoom-punch, push, band wipe, iris, flash). |
| `timeline.py` | The edit. It has 21 scenes keyed to spoken words via `wt()`, plus kinetic type, pills, cards, the phone mock-up, the keyed money composite, the counter, confetti, and the persistent logo and contact chip. There are no burned-in subtitles; on-screen text is motion-graphics headlines only. Elements register their SFX as they are built. `frame(scenes, t)` returns one frame. |
| `render.py` | `preview t…` writes PNG stills. `video [jobs]` renders all frames in parallel chunks. `events` dumps the SFX cue list. `srt PATH` exports the captions. |
| `sfx.py` | Synthesizes whooshes, whips, pops, ticks, impacts, risers, shimmers, cash and coin hits, dings and the counter ticks, then mixes them at the event times. |
| `mix.sh` | Applies two-pass loudnorm to the original voice-over (words untouched), adds the SFX bus underneath, runs a true-peak limiter and muxes the AAC audio. |

### Rebuild

```sh
export PROJ=/path/to/workdir           # will contain fonts/ models/ src/ work/
unzip "Facebook_Ads_Motion_Graphics_Project.zip" -d "$PROJ/src"
src/fetch_assets.sh                     # OFL fonts, Material Icons, OpenCV face cascade
P=$PROJ/src/Facebook_Ads_Motion_Graphics_Project
python3 src/prep.py "$P" "$PROJ/work" "$P/06_Export_and_Delivery"
cd src && python3 render.py video 16 && python3 render.py events
python3 sfx.py "$PROJ/work/sfx_events.json" "$PROJ/work/sfx.wav" 68.16
./mix.sh "$P/01_Audio_and_Subtitles/Poros-enhanced-v2.wav" "$PROJ/work/sfx.wav" "$PROJ/work/video_noaudio.mp4" out.mp4
```

Requires Python 3 with Pillow (raqm layout), NumPy and OpenCV, plus ffmpeg with libx264. A full render takes about 25 s on 16 cores.

## Delivery note

- **Timing:** the original narration is the master clock. It is not cut, retimed or replaced. Scene changes land on
  pauses, and key words pop as they are spoken.
- **Money animation:** it appears only for «মাত্র ১০০ টাকা registration ফি» (43.1–47.5 s). It is keyed from the
  supplied green screen and composited with a soft shadow and glow; the note artwork is unaltered.
- **Contact:** the number `01886131541` appears exactly as given. It shows as a persistent chip from 4.6 s, as the
  WhatsApp panel when the narration says «নির্ধারিত WhatsApp নম্বরে», and on the end card for its last 5.8 s.
  No website, QR code or link was added.
- **Content:** no prices, offers or claims beyond the narration were added. Prize labels translate the spoken words
  (ফ্রিজ, বাইসাইকেল, ওভেন). Ordinal badges (৮ম, ৭ম, ১–৩) restate the spoken grades and top-three.
- **Music:** none. This is a Qur'an-recitation competition, so the ad uses only voice and subtle SFX, which also keeps
  the narration clear.
- **Footage limits:** source video is 720p. The 4:5 crops are upscaled (never stretched), so close-ups are slightly soft.
  Footage A carries a picture-in-picture inset and dissolves, so it is used only where crops avoid them. The stage
  backdrops in the footage show past seasons' branding.
- **No Premiere or After Effects project:** the edit is defined in `src/timeline.py`, which serves as the editable
  project. Change timing, text or layout there and re-render.
