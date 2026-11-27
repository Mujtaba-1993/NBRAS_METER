#!/usr/bin/env python3
"""Commentator-style reaction over the 2022 water-test reel.
One TTS call for the whole script (blocks split by blank lines); block timings
come from silencedetect and drive the video cut, so picture follows the voice."""
import base64, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src.mp4")
END_CARD = os.path.join(HERE, "..", "tmp", "endcard.png")
MODEL = os.environ.get("TTS_MODEL", "gemini-2.5-flash-preview-tts")
VOICE = os.environ.get("TTS_VOICE", "Puck")
# (block text, source start sec, max source sec available)
BLOCKS = [
    ("شوفوا هالرجّال! ماسك الخرطوم ويرش الشبّاك بكل قوّته… تتوقعون كم قطرة بتدخل؟", 0.0, 9.0),
    ("يالله ندخل… الحين نشوف!", 9.2, 4.5),
    ("الله الله! الموية تضرب من برّا… ومن داخل؟ ولا قطرة!", 14.0, 6.0),
    ("الزوايا ناشفة، المفصلات ناشفة… هذا مو شبّاك، هذي خزنة!", 20.0, 12.0),
    ("تبي شبّاك مثله؟ النِّبراس للألمنيوم، كلّمهم واتساب.", None, None),  # over end card
]
# Style notes kept in a separate section; only the TRANSCRIPT is spoken.
DIRECTION = """# AUDIO PROFILE
A young Saudi man from Dammam, a playful sports-style commentator reacting to a video.

## DIRECTOR'S NOTES
Accent: native Saudi Gulf (Khaleeji, Eastern Province) dialect from the first word to the last.
Never Levantine, never Egyptian, never Modern Standard Arabic.
Pronounce ق as a hard "g" like Saudis in casual speech (قطرة = gatra, قوّته = guwwateh).
Energy: excited and fun, natural pauses at "…" and between paragraphs.

## TRANSCRIPT
"""
END_MIN = 3.0


def api(model, parts, extra=None):
    body = {"contents": [{"parts": parts}]}
    body.update(extra or {})
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": "proxy-injected"})
    return json.load(urllib.request.urlopen(req, timeout=300))


def run(*cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def dur(p):
    return float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p).stdout)


def tts(wav):
    if os.path.exists(wav):
        return
    text = DIRECTION + "\n\n".join(b[0] for b in BLOCKS)
    d = api(MODEL, [{"text": text}], {"generationConfig": {
        "responseModalities": ["AUDIO"],
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}})
    raw = base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    tmp = wav + ".raw"
    open(tmp, "wb").write(raw)
    fmt = [] if raw[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1"]
    run("ffmpeg", "-v", "error", "-y", *fmt, "-i", tmp, "-af",
        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-14:TP=-1.5",
        "-ar", "48000", wav)
    os.remove(tmp)


def block_bounds(wav, n):
    """Return n (start, end) speech spans, splitting at the n-1 longest pauses."""
    err = subprocess.run(["ffmpeg", "-i", wav, "-af", "silencedetect=n=-38dB:d=0.25", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    gaps = sorted(zip(starts, ends), key=lambda g: g[1] - g[0], reverse=True)[: n - 1]
    gaps.sort()
    total = dur(wav)
    cuts = [(s + e) / 2 for s, e in gaps]
    edges = [0.0] + cuts + [total]
    print("pauses used:", [(round(s, 2), round(e - s, 2)) for s, e in gaps])
    return list(zip(edges[:-1], edges[1:]))


def main():
    wav = os.path.join(HERE, "commentary.wav")
    tts(wav)
    spans = block_bounds(wav, len(BLOCKS))
    for (s, e), b in zip(spans, BLOCKS):
        print(f"{s:5.2f}-{e:5.2f}  {b[0]}")
    if "--check" in sys.argv:
        return
    norm = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1,format=yuv420p"
    inputs, f, labels = [], [], []
    for i, ((s, e), (_, ss, avail)) in enumerate(zip(spans[:-1], BLOCKS[:-1])):
        seg = e - s
        speed = max(1.0, seg / avail)  # slow the shot only if the voice outlasts the footage
        inputs += ["-ss", f"{ss}", "-t", f"{min(avail, seg)}", "-i", SRC]
        f.append(f"[{i}:v]{norm},setpts={speed:.4f}*(PTS-STARTPTS),trim=duration={seg:.3f}[v{i}]")
        f.append(f"[{i}:a]aresample=48000,atempo={1/speed:.4f},apad,atrim=0:{seg:.3f},volume=0.35[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    k = len(labels)
    end_len = max(END_MIN, spans[-1][1] - spans[-1][0] + 0.8)
    inputs += ["-loop", "1", "-t", f"{end_len:.3f}", "-i", END_CARD, "-i", wav]
    f.append(f"[{k}:v]{norm},fade=t=in:st=0:d=0.25[v{k}]")
    f.append(f"anullsrc=r=48000:cl=mono,atrim=0:{end_len:.3f}[a{k}]")
    labels.append(f"[v{k}][a{k}]")
    f.append(f"{''.join(labels)}concat=n={k+1}:v=1:a=1[v][amb]")
    f.append(f"[{k+1}:a]aformat=channel_layouts=mono,apad[vo]")
    f.append("[amb]aformat=channel_layouts=mono[amb2]")
    f.append("[amb2][vo]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5[a]")
    out = os.path.join(HERE, "nibras_water_test_commentator.mp4")
    run("ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out)
    print(out, round(dur(out), 1))


if __name__ == "__main__":
    main()
