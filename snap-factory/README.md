# Nibras Snap clips factory

`python3 build.py [clip_id ...]` builds 1080x1920 Snap clips from `clips.json`:
Gemini TTS voice-over (Saudi dialect), source footage cut to vertical, Arabic hook + captions (Tajawal), branded end card with WhatsApp.

- Source footage goes in `raw/` (not committed). `"path@4"` in `src` starts that source 4 s in.
- Gemini key is injected by the session proxy; set `TTS_MODEL` / `TTS_VOICE` to change voice.
- Output: `out/nibras_snap_<id>.mp4`.
