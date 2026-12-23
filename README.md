# background-music-change

New music for the daily Bodhlu Bytes video: seven slow, soothing flute tunes over river waves, rotating by date, in a new key each week. `RIVER` in `bodhlu_music.py` sets how loud the water is.

| File | What it does |
|---|---|
| `bodhlu_music.py` | Makes the day's tune and replaces a video's sound with it |
| `bodhlu_video.py` | Renders the 30-second video. This copy only has the lotus pond scene used on 23 December 2026 |
| `config.json` | Text and scene settings for the 23 December video |
| `check_tunes.py` | Writes all seven tunes as `t0.wav` to `t6.wav` and prints level, balance and hiss measurements |
| `logo.png`, `logo_full.png` | Watermark logo, and the full logo the panda is cut from |

## Use

Needs Python 3, numpy, Pillow, scipy and ffmpeg. For the original look, put the Poppins and Lora fonts in `/usr/share/fonts/truetype/google-fonts/`; otherwise it uses DejaVu.

```
mkdir -p output
python3 bodhlu_video.py config.json logo.png output/base.mp4
python3 bodhlu_music.py output/base.mp4 output/final.mp4 2026-12-23
```

Rendered video and audio are not saved in this repository. The daily scheduled task carries its own copy of `bodhlu_music.py`, so changes here do not reach it automatically.
