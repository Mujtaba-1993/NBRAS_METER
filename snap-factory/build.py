#!/usr/bin/env python3
"""Nibras Snap clips factory.

Usage: python3 build.py [clip_id ...]
Reads clips.json, makes Gemini TTS voice-over, cuts source footage to
1080x1920, burns Arabic hook + captions (ASS/libass), appends a branded
end card, writes out/<id>.mp4.
"""
import base64, json, os, re, subprocess, sys, urllib.request
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT, TMP = os.path.join(ROOT, "out"), os.path.join(ROOT, "tmp")
W, H, FPS = 1080, 1920, 30
END_SEC = 3.0
TTS_MODEL = os.environ.get("TTS_MODEL", "gemini-3.8-flash-tts")
VOICE = os.environ.get("TTS_VOICE", "Orus")
GOLD, DARK = (201, 164, 92), (20, 20, 20)
FONT_B = subprocess.run(["fc-match", "-f", "%{file}", "Tajawal:bold"], capture_output=True, text=True).stdout
PHONE = "0594774046"


def sh(*cmd):
    subprocess.run(cmd, check=True)


def probe_dur(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip())


def tts(text, wav):
    if os.path.exists(wav):
        return
    prompt = ("اقرأ النص التالي بلهجة سعودية خليجية من المنطقة الشرقية، بصوت رجل واثق ودافي، "
              "إيقاع سريع وطبيعي مثل مقطع سناب، بدون مبالغة:\n" + text)
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}},
        },
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{TTS_MODEL}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": "proxy-injected"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.load(r)
    part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
    pcm = wav + ".pcm"
    with open(pcm, "wb") as f:
        f.write(base64.b64decode(part["data"]))
    # trim leading/trailing silence, normalise loudness
    sh("ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", pcm,
       "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
              "silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-14:TP=-1.5",
       "-ar", "48000", wav)
    os.remove(pcm)


def end_card(path):
    if os.path.exists(path):
        return
    im = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(im)
    f_big = ImageFont.truetype(FONT_B, 110)
    f_mid = ImageFont.truetype(FONT_B, 64)
    f_sm = ImageFont.truetype(FONT_B, 52)
    def c(y, txt, font, fill):
        d.text((W / 2, y), txt, font=font, fill=fill, anchor="mm", direction="rtl", language="ar")
    c(700, "النبراس للألمنيوم", f_big, (255, 255, 255))
    d.rectangle([W / 2 - 180, 790, W / 2 + 180, 798], fill=GOLD)
    c(880, "شبابيك • أبواب • واجهات", f_mid, GOLD)
    c(1060, "صوّر فتحتك وأرسلها لنا", f_sm, (230, 230, 230))
    d.rounded_rectangle([W / 2 - 330, 1140, W / 2 + 330, 1260], radius=60, fill=GOLD)
    d.text((W / 2, 1200), "واتساب " + PHONE, font=f_mid, fill=DARK, anchor="mm",
           direction="rtl", language="ar")
    c(1340, "الدمام • الخبر • القطيف", f_sm, (180, 180, 180))
    im.save(path)


def ass_time(t):
    h, t = divmod(t, 3600); m, s = divmod(t, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def make_ass(clip, vo_dur, path):
    phrases = [p.strip() for p in re.split(r"(?<=[،.؟!])\s*", clip["vo"]) if p.strip()]
    total_chars = sum(len(p) for p in phrases)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,Tajawal,92,&H005CA4C9,&H00FFFFFF,&H00141414,&HB4141414,1,0,0,0,100,100,0,0,3,26,0,8,60,60,300,1
Style: Cap,Tajawal,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,3,18,0,2,80,80,520,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [f"Dialogue: 1,{ass_time(0)},{ass_time(min(3.2, vo_dur))},Hook,,0,0,0,,{{\\fad(0,250)}}{clip['hook']}"]
    t = 0.0
    for p in phrases:
        dt = vo_dur * len(p) / total_chars
        txt = p.rstrip("،.").strip() + "\u200f"
        lines.append(f"Dialogue: 0,{ass_time(t)},{ass_time(t + dt)},Cap,,0,0,0,,{{\\fad(80,0)}}{txt}")
        t += dt
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(lines) + "\n")


def build(clip):
    cid = clip["id"]
    wav = os.path.join(TMP, cid + ".wav")
    tts(clip["vo"], wav)
    vo_dur = probe_dur(wav)
    body_dur = vo_dur + 0.6
    # "path@4" = start the source 4 s in
    srcs = [(os.path.join(ROOT, s.split("@")[0]), s.split("@")[1] if "@" in s else "0")
            for s in clip["src"]]
    seg = body_dur / len(srcs)
    norm = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"fps={FPS},setsar=1,format=yuv420p")
    inputs, fparts = [], []
    for i, (s, ss) in enumerate(srcs):
        inputs += ["-stream_loop", "-1", "-ss", ss, "-t", f"{seg:.3f}", "-i", s]
        fparts.append(f"[{i}:v]{norm},trim=duration={seg:.3f},setpts=PTS-STARTPTS[v{i}]")
    n = len(srcs)
    ass = os.path.join(TMP, cid + ".ass")
    make_ass(clip, vo_dur, ass)
    card = os.path.join(TMP, "endcard.png")
    end_card(card)
    inputs += ["-loop", "1", "-t", f"{END_SEC}", "-i", card, "-i", wav]
    concat = "".join(f"[v{i}]" for i in range(n))
    fparts.append(f"{concat}concat=n={n}:v=1:a=0[body0]")
    fparts.append(f"[body0]ass={ass}:fontsdir=/usr/share/fonts,fade=t=out:st={body_dur-0.25:.3f}:d=0.25[body]")
    fparts.append(f"[{n}:v]{norm},fade=t=in:st=0:d=0.3[end]")
    fparts.append("[body][end]concat=n=2:v=1:a=0[v]")
    fparts.append(f"[{n+1}:a]apad,atrim=0:{body_dur+END_SEC:.3f}[a]")
    out = os.path.join(OUT, f"nibras_snap_{cid}.mp4")
    sh("ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fparts),
       "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
       "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
       "-ar", "48000", "-movflags", "+faststart", out)
    print(f"{out}  {probe_dur(out):.1f}s")


def main():
    os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
    clips = json.load(open(os.path.join(ROOT, "clips.json"), encoding="utf-8"))
    want = set(sys.argv[1:])
    for c in clips:
        if not want or c["id"] in want:
            build(c)


if __name__ == "__main__":
    main()
