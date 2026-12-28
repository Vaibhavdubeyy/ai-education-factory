"""Verification test: 'Human heart kaise kaam karta hai?'

Generates:
  1. Dual-script narration_hi (Devanagari) + subtitle_hinglish (Roman) pairs
  2. Scene-by-scene voiceover using edge-tts (`hi-IN-MadhurNeural`, +4%, -1Hz)
  3. Clean 0.25s pauses and two-pass FFmpeg loudnorm (-16 LUFS)
  4. Strict-synced Roman Hinglish SRT captions
  5. A playable 9:16 Shorts preview MP4 so you can listen & check pronunciation
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.voiceover import (  # noqa: E402
    DEFAULT_PAUSE_SECONDS,
    DEFAULT_TTS_PITCH,
    DEFAULT_TTS_RATE,
    generate_synced_voiceover,
    resolve_ffmpeg,
)

TOPIC = "Human heart kaise kaam karta hai?"

HUMAN_HEART_SCENES = [
    {
        "id": "hook",
        "label": "1. Intro & Hook",
        "narration_hi": (
            "क्या आप जानते हैं, कि आपका दिल बिना रुके, हर दिन लगभग एक लाख बार धड़कता है? "
            "आज सिर्फ़ पचास सेकंड में समझते हैं, कि ह्यूमन हार्ट असल में काम कैसे करता है।"
        ),
        "subtitle_hinglish": (
            "Kya aap jaante hain ki aapka dil bina ruke har din lagbhag 1 lakh baar dhadakta hai? "
            "Aaj sirf 50 seconds mein samajhte hain ki Human Heart asal mein kaam kaise karta hai."
        ),
    },
    {
        "id": "chambers",
        "label": "2. Four Chambers",
        "narration_hi": (
            "हमारा हार्ट एक मज़बूत मस्क्युलर पंप है, और इसके चार हिस्से होते हैं। "
            "ऊपर के दो चेंबर्स को एट्रिया कहते हैं, और नीचे के दो पावरफुल चेंबर्स को वेंट्रिकल्स।"
        ),
        "subtitle_hinglish": (
            "Hamara heart ek mazboot muscular pump hai, aur iske 4 hisse hote hain. "
            "Upar ke 2 chambers ko Atria kehte hain, aur neeche ke 2 powerful chambers ko Ventricles."
        ),
    },
    {
        "id": "right_side",
        "label": "3. Lungs Route (Right Side)",
        "narration_hi": (
            "सबसे पहले शरीर से आया हुआ कम ऑक्सीजन वाला खून, दिल के राइट साइड में आता है। "
            "फिर हार्ट इसे फेफड़ों में भेज देता है, जहाँ यह ताज़ी ऑक्सीजन लेकर साफ़ हो जाता है।"
        ),
        "subtitle_hinglish": (
            "Sabse pehle shareer se aaya hua kam oxygen wala khoon dil ke right side mein aata hai. "
            "Phir heart ise lungs mein bhej deta hai, jahan yeh taazi oxygen lekar saaf ho jaata hai."
        ),
    },
    {
        "id": "left_side",
        "label": "4. Body Pump (Left Side)",
        "narration_hi": (
            "अब यह ऑक्सीजन वाला खून, दिल के लेफ्ट साइड में लौटता है। "
            "लेफ्ट वेंट्रिकल पूरी ताकत से इसे पूरे शरीर, दिमाग़, और मसल्स तक पंप कर देता है।"
        ),
        "subtitle_hinglish": (
            "Ab yeh oxygen wala khoon dil ke left side mein lautata hai. "
            "Left ventricle poori taakat se ise poore shareer, dimaag aur muscles tak pump kar deta hai."
        ),
    },
    {
        "id": "recap",
        "label": "5. Quick Recap",
        "narration_hi": (
            "यानी सीधा नियम याद रखिए! राइट साइड खून को फेफड़ों तक भेजता है, "
            "और लेफ्ट साइड पूरे शरीर में। और यही चक्र हर धड़कन में, लगातार चलता रहता है!"
        ),
        "subtitle_hinglish": (
            "Yaani seedha niyam yaad rakhiye! Right side khoon ko lungs tak bhejta hai, "
            "aur left side poore shareer mein. Aur yahi cycle har dhadkan mein lagataar chalta rehta hai!"
        ),
    },
]


def render_preview_mp4(report: dict, out_mp4: Path) -> None:
    """Render a lightweight synced 9:16 Shorts preview MP4 with FFmpeg (visual test card)."""
    ffmpeg = resolve_ffmpeg()
    audio_path = Path(report["audio_path"])
    srt_path = Path(report["srt_path"])
    total_dur = float(report["final_audio_duration"])
    srt_escaped = str(srt_path.resolve()).replace("\\", "/").replace(":", r"\:")

    # Clean, high-contrast animated scene indicator & subtle pulsing heart circle
    # matched strictly to each scene's real measured start/end time.
    draw_filters = [
        "format=yuv420p",
        # Subtle pulsing dark-blue radial card look via animated red heartbeat dot
        "drawbox=x=0:y=0:w=720:h=110:color=#0F172A@0.95:t=fill",
        "drawbox=x=0:y=110:w=720:h=4:color=#EF4444@0.9:t=fill",
        (
            "drawtext=text='Human Heart Kaise Kaam Karta Hai?':"
            "fontcolor=#FDE047:fontsize=30:x=(w-text_w)/2:y=38"
        ),
        # Animated progress bar along bottom edge synced to total audio length
        (
            f"drawbox=x=0:y=1268:w='720*(t/{total_dur:.3f})':h=12:"
            "color=#38BDF8@1.0:t=fill"
        ),
        # Animated heartbeat indicator bar in center area
        (
            "drawbox=x=210:y=420:w=300:h=300:color=#7F1D1D@0.35:t=fill"
        ),
        (
            "drawbox=x='240+10*sin(2*PI*t*1.2)':y='450+10*sin(2*PI*t*1.2)':"
            "w='240-20*sin(2*PI*t*1.2)':h='240-20*sin(2*PI*t*1.2)':"
            "color=#EF4444@0.85:t=fill"
        ),
        (
            "drawtext=text='HEARTBEAT TEST':"
            "fontcolor=white:fontsize=26:x=(w-text_w)/2:y=558"
        ),
    ]

    for sc in report["scenes"]:
        lbl = sc["label"].replace("'", "").replace(":", r"\:")
        s, e = sc["start"], sc["end"]
        draw_filters.append(
            f"drawtext=text='{lbl}  ({sc['scene_duration']:.2f}s)':"
            f"fontcolor=#E2E8F0:fontsize=32:x=(w-text_w)/2:y=245:"
            f"enable='between(t,{s:.3f},{e:.3f})'"
        )
        draw_filters.append(
            f"drawtext=text='Voice\\: {report['voice']} | {report['loudness'].get('after_lufs', '-16')} LUFS':"
            f"fontcolor=#94A3B8:fontsize=22:x=(w-text_w)/2:y=830:"
            f"enable='between(t,{s:.3f},{e:.3f})'"
        )

    # Burn ONLY subtitle_hinglish captions onto screen
    sub_style = (
        "FontName=DejaVu Sans,FontSize=15,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,BorderStyle=3,BackColour=&HAA000000,"
        "Outline=1,MarginV=52,Alignment=2"
    )
    draw_filters.append(f"subtitles='{srt_escaped}':force_style='{sub_style}'")

    vf = ",".join(draw_filters)
    cmd = [
        ffmpeg,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c=#0B132B:s=720x1280:r=24:d={total_dur:.3f}",
        "-i",
        str(audio_path),
        "-vf",
        vf,
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "fast",
        "-crf",
        "24",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def main():
    work_dir = ROOT / "work" / "human_heart_test"
    out_dir = ROOT / "output"
    srt_path = out_dir / "human_heart_voiceover_test.srt"
    mp4_path = out_dir / "human_heart_voiceover_test.mp4"

    print(f"Topic: {TOPIC}")
    print("Generating scene-by-scene Hinglish voiceover (edge-tts -> hi-IN-MadhurNeural)...")
    report = generate_synced_voiceover(
        HUMAN_HEART_SCENES,
        work_dir=work_dir,
        srt_path=srt_path,
        provider="edge_tts",
        voice="hi-IN-MadhurNeural",
        rate=DEFAULT_TTS_RATE,
        pitch=DEFAULT_TTS_PITCH,
        pause_seconds=DEFAULT_PAUSE_SECONDS,
        normalize=True,
        target_lufs=-16.0,
        max_caption_chars=36,
    )

    print("\n=== SIDE-BY-SIDE DUAL SCRIPT & EXACT TIMINGS ===")
    for sc in report["scenes"]:
        print(f"\n[{sc['id']}] {sc['label']} | {sc['start']:.2f}s -> {sc['end']:.2f}s (speech {sc['speech_duration']:.2f}s)")
        print(f"  narration_hi      : {sc['narration_hi']}")
        print(f"  subtitle_hinglish : {sc['subtitle_hinglish']}")

    print("\n=== AUDIO & SYNC REPORT ===")
    print(f"  Voice              : {report['voice']} (rate={report['rate']}, pitch={report['pitch']})")
    print(f"  Pause between sc.  : {report['pause_seconds']}s")
    print(f"  Total scene sum    : {report['total_scene_duration']:.3f}s")
    print(f"  Final audio length : {report['final_audio_duration']:.3f}s")
    print(f"  Sync drift         : {report['sync_drift_seconds']:.4f}s")
    if report["loudness"]:
        ld = report["loudness"]
        print(f"  Loudness before    : {ld['before_lufs']} LUFS (TP {ld['before_tp']} dB)")
        print(f"  Loudness after     : {ld['after_lufs']} LUFS (TP {ld['after_tp']} dB) [target {ld['target_lufs']} LUFS]")

    print("\nRendering test MP4 preview...")
    render_preview_mp4(report, mp4_path)
    size_mb = mp4_path.stat().st_size / (1024 * 1024)
    print(f"DONE! Test MP4: {mp4_path} ({size_mb:.2f} MB)")
    print(f"SRT captions  : {srt_path}")


if __name__ == "__main__":
    main()
