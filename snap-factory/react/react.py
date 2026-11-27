#!/usr/bin/env python3
"""Live first-person commentary over the 2022 water-test reel.
Each line = one Gemini TTS call (script text only), placed at its timestamp,
original ambience kept and ducked under the voice, light room reverb."""
import base64, json, os, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, CUT = os.path.join(HERE, "src.mp4"), 33.0
MODEL, VOICE = os.environ.get("TTS_MODEL", "gemini-3.1-flash-tts-preview"), os.environ.get("TTS_VOICE", "Orus")
# (start_sec, slot_end_sec, text)
LINES = [
    (0.4, 5.3, "شوف شوف، الحين نرش الشبّاك من برا، بقوّة."),
    (5.6, 9.2, "خلّه يرش… الحين ندخل نشوف من داخل."),
    (11.2, 14.3, "يا الله، شوف الموية على القزاز."),
    (14.6, 17.3, "ومن داخل… ولا قطرة. ناشف."),
    (18.2, 21.0, "حط يدك هنا… ناشف تمام."),
    (21.1, 24.7, "شوف الزوايا والجوانب، ما فيه شي."),
    (25.0, 28.8, "هذا شغل الجلود والتركيب الصح."),
    (29.2, 32.6, "وهذا اللي نبيه، شبّاك يسكّر عليك صدق."),
]


def api(model, parts, extra=None):
    body = {"contents": [{"parts": parts}]}
    body.update(extra or {})
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": "proxy-injected"})
    import time
    for attempt in range(6):
        try:
            return json.load(urllib.request.urlopen(req, timeout=300))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 503) or attempt == 5:
                raise
            time.sleep(15 * (attempt + 1))


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "csv=p=0", p], capture_output=True, text=True).stdout)


def tts(i, text):
    wav = os.path.join(HERE, f"line{i}.wav")
    if os.path.exists(wav):
        return wav
    d = api(MODEL, [{"text": text}], {"generationConfig": {
        "responseModalities": ["AUDIO"],
        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}})
    pcm = wav + ".raw"
    raw = base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    open(pcm, "wb").write(raw)
    fmt = [] if raw[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *fmt, "-i", pcm,
                    "-af", "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                           "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                    "-ar", "48000", wav], check=True)
    os.remove(pcm)
    return wav


def transcribe(path, mime="audio/mp3"):
    data = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-b:a", "48k", "-f", "mp3", "-"],
                          capture_output=True).stdout
    d = api("gemini-3-flash-preview", [{"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}},
                                       {"text": "Transcribe this Arabic audio verbatim. Output only the transcript."}])
    return d["candidates"][0]["content"]["parts"][-1]["text"].strip()


def main():
    wavs = []
    for i, (t, end, text) in enumerate(LINES):
        w = tts(i, text)
        dd = dur(w)
        print(f"line{i} {t:5.1f}-{t+dd:5.1f} (slot {end})  {'OVER' if t+dd > end else 'ok'}")
        wavs.append(w)
    if "--check" in sys.argv:
        return
    inputs = ["-t", str(CUT), "-i", SRC]
    for w in wavs:
        inputs += ["-i", w]
    n = len(wavs)
    f = []
    for i, (t, _, _) in enumerate(LINES):
        ms = int(t * 1000)
        f.append(f"[{i+1}:a]highpass=f=110,lowpass=f=9000,volume=1.0,adelay={ms}|{ms}[l{i}]")
    mix_in = "".join(f"[l{i}]" for i in range(n))
    f.append(f"{mix_in}amix=inputs={n}:normalize=0,apad,atrim=0:{CUT},"
             f"aecho=0.85:0.6:35|60:0.22|0.12,asplit=2[vo][sc]")
    f.append(f"[0:a]aresample=48000,volume=0.9[amb]")
    f.append(f"[amb][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[duck]")
    f.append(f"[duck][vo]amix=inputs=2:normalize=0,loudnorm=I=-15:TP=-1.5,"
             f"afade=t=out:st={CUT-0.6}:d=0.6[a]")
    f.append(f"[0:v]fade=t=out:st={CUT-0.6}:d=0.6[v]")
    out = os.path.join(HERE, "nibras_water_test_commentary.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(f),
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out],
                   check=True)
    print(out, dur(out))
    print("TRANSCRIPT:", transcribe(out))


if __name__ == "__main__":
    main()
