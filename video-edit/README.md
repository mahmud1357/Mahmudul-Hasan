# Course Point BD — "Claude AI Creative Studio" ad edit

A reproducible, code-driven edit of the 75 s presenter video. It produces a 76.8 s, 960×540 25 fps
H.264/AAC ad with B-roll matched to the narration, Bangla kinetic typography, a ৬৫০ টাকা price
reveal, sound design and an end card. The editing style follows the reference video
(see `STYLE_NOTES.md`).

## Layout

Run everything from a project directory that holds the media. Media is not committed.

```
main/main.mp4            presenter video (voice is kept untouched, only lightly compressed)
footage/clip1..15.mp4    B-roll, in upload order
images/img1.jpg          Course Point BD logo (img2/img3 = typography/colour reference only)
fonts/                   AnekBangla, BalooDa2, HindSiliguri, Galada, Poppins (Google Fonts, OFL)
scripts/                 this folder
```

| script | role |
|---|---|
| `transcribe.py` | faster-whisper large-v3, pause-aligned chunks → word timestamps |
| `gfx.py` | fonts, text sprites (glow/stroke/gradient, 2× supersampled), easing, compositing |
| `elements.py` | animated overlays: `Words`, `Pill`, `Icon`, `Phone`, `Steps`, `Price`, `Badge`, `BrandPill`, `GlassCard`, `UrlBar`, `EndCard`; collects SFX cues |
| `render.py` | shot list + transitions (zoom-blur / whip / blur-mix), presenter punch-ins, overlay timeline (`build()`) |
| `audio_assets.py` | synthesises the music bed and SFX (whoosh, pop, ding, impact, riser, click, shimmer) |
| `mix.py` | places SFX cues → `work/audio/sfx_track.wav` |
| `render_all.sh` / `final.sh` | parallel frame render → mix (music side-chain ducked under voice, −14 LUFS) → final MP4 |

## Build

```sh
python3 -m venv .venv && .venv/bin/pip install faster-whisper numpy pillow   # Pillow needs libraqm for Bangla shaping
.venv/bin/python -I scripts/audio_assets.py work/audio 76.8 58.3 59.82
.venv/bin/python -I scripts/render.py prep
sh scripts/render_all.sh
.venv/bin/python -I scripts/render.py sfx work/sfx_cues.json && .venv/bin/python -I scripts/mix.py work/sfx_cues.json 76.8
sh scripts/final.sh            # → output/CoursePointBD_Claude_AI_Creative_Studio_edit.mp4
```

`render.py still DIR T…` renders single frames to check them.

## Timeline (narration → visuals)

| time (s) | narration | visual |
|---|---|---|
| 0–2 | আপনি কি AI দিয়ে | presenter, slow push-in |
| 2.05 / 3.05 / 4.6 / 6.0 | সিনেমাটিক ভিডিও / কার্টুন অ্যানিমেশন / মোশন গ্রাফিক্স / প্রফেশনাল বিজ্ঞাপন | clip3 / clip14 / clip15 (visual-effects cards) / clip12 |
| 8–13.4 | তাহলে … Course Point BD-র Claude AI Creative Studio কোর্স | punch-in, brand pill (logo) + title + "কোর্স" tag |
| 13.7–15.2 | এই কোর্সে আপনি শিখবেন | presenter |
| 15.2–20.9 | Claude AI … আইডিয়া, স্ক্রিপ্ট ও প্রম্পট | clip15 Claude UI → clip1 → clip15 script studio; stacking pills |
| 20.9–24.7 | Google Flow দিয়ে সিনেমাটিক ভিডিও ও কার্টুন অ্যানিমেশন | clip15 generator UI → clip10 → clip11 |
| 24.7–30.5 | মোশন গ্রাফিক্স, লোগো ইন্ট্রো, প্রোমো, প্রোডাক্ট ডিজাইন, ব্র্যান্ডিং | accumulating checklist; animated logo intro, clip5, clip8, clip13 |
| 30.5–36.4 | ফেসবুক, ইউটিউব ও রিলস … বিজ্ঞাপন | platform icons; phone mockup playing clip12 |
| 36.4–41 | CapCut দিয়ে ভিডিও এডিট … ফাইনাল ভিডিও | clip15 editor UI, "ফাইনাল ভিডিও প্রস্তুত ✓" |
| 41–45.2 | নতুন হলেও সমস্যা নেই, ধাপে ধাপে | ১→২→৩ step chips |
| 45.2–54.8 | সৃজনশীল কাজ, দক্ষতা, কনটেন্ট/ব্যবসা/ফ্রিল্যান্সিং | clip5, presenter, numbered clip7 / clip9 / presenter |
| 54.9–61.5 | সবচেয়ে ভালো বিষয় … মাত্র ৬৫০ টাকা | riser, background blur, "কোর্স ফি" + ৬৫০ slam + impact, shine |
| 61.5–67 | আজই ভর্তি হয়ে যান … কোর্সে | ৬৫০ টাকা badge, glass course card |
| 67–70.7 | ভিজিট করুন coursepointbd.com | URL bar typing + click |
| 70.7–76.8 | Course Point BD – AI দিয়ে তৈরি করুন … | end card |

clip2, clip4 and clip6 are unused. Their content (a nasheed with Urdu text, couple scenes) has no
matching line in the narration.
