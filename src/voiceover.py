"""Modular Dual-Script Voiceover Engine for AI Education Factory.

Keeps audio pronunciation and on-screen captions strictly separated:
  - `narration_hi`: Conversational Hinglish written in Devanagari Hindi for
    natural pronunciation by Indian Hindi neural voices (`edge-tts`).
  - `subtitle_hinglish`: Exact matching sentence in clean Roman Hinglish for
    on-screen captions.

Default stack is 100% free (₹0):
  - `edge-tts` (`hi-IN-MadhurNeural` male default, `hi-IN-SwaraNeural` female)
  - FFmpeg two-pass `loudnorm` normalized to `-16 LUFS` for YouTube Shorts
  - Modular `provider="gemini_tts"` hook using `google-genai` (`v1beta`)
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple


DEFAULT_VOICE_BY_STYLE = {
    "Male": "hi-IN-MadhurNeural",
    "Female": "hi-IN-SwaraNeural",
}

DEFAULT_TTS_RATE = "+4%"
DEFAULT_TTS_PITCH = "-1Hz"
DEFAULT_PAUSE_SECONDS = 0.25
TARGET_LUFS = -16.0
TARGET_TP = -1.5
TARGET_LRA = 11.0


@dataclass
class DualScriptScene:
    id: str
    narration_hi: str
    subtitle_hinglish: str
    label: str = ""


def resolve_ffmpeg() -> str:
    """Return ffmpeg executable path (system PATH first, then imageio-ffmpeg)."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise RuntimeError(
            "FFmpeg not found. Install system ffmpeg or `pip install imageio-ffmpeg`."
        ) from exc


def resolve_ffprobe() -> Optional[str]:
    return shutil.which("ffprobe")


def get_audio_duration(path: Path) -> float:
    """Measure exact audio duration in seconds (WAV exact -> ffprobe -> ffmpeg)."""
    if path.suffix.lower() == ".wav":
        with wave.open(str(path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return frames / float(rate)

    ffprobe = resolve_ffprobe()
    if ffprobe:
        out = subprocess.check_output(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            text=True,
        ).strip()
        return float(out)

    ffmpeg = resolve_ffmpeg()
    proc = subprocess.run(
        [ffmpeg, "-i", str(path)],
        text=True,
        capture_output=True,
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", proc.stderr)
    if not match:
        raise RuntimeError(f"Could not determine duration for {path}")
    hrs, mins, secs = int(match.group(1)), int(match.group(2)), float(match.group(3))
    return hrs * 3600 + mins * 60 + secs


def fmt_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hrs, ms = divmod(ms, 3_600_000)
    mins, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def split_caption_chunks(text: str, max_chars: int = 42) -> List[str]:
    """Split a caption cleanly on word boundaries for mobile-readable subtitles."""
    words = text.split()
    chunks: List[str] = []
    current: List[str] = []
    length = 0
    for word in words:
        extra = len(word) + (1 if current else 0)
        if current and length + extra > max_chars:
            chunks.append(" ".join(current))
            current = [word]
            length = len(word)
        else:
            current.append(word)
            length += extra
    if current:
        chunks.append(" ".join(current))
    return chunks


def build_dual_script_prompt(topic: str, scene_count: int = 5) -> str:
    """Prompt template for Gemini API (Phase 2+) to generate dual-script JSON."""
    return f"""You are a friendly Indian science teacher creating a 60-second educational video on:
"{topic}"

Return ONLY valid JSON with {scene_count} scenes. Every scene MUST contain two perfectly aligned text fields:
1. "narration_hi": Conversational Hinglish written in DEVANAGARI HINDI for ALL Hindi words.
   - Use natural commas, question marks, and Hindi full stops (।) for teacher-like pauses.
   - Keep familiar English technical terms in English or phonetic Devanagari if clearer when spoken.
   - NEVER write Romanized Hindi words (like "kaise", "hai", "aur", "hota") in narration_hi.
2. "subtitle_hinglish": The exact same sentence written in clean Roman Hinglish for on-screen captions.

JSON schema:
{{
  "topic": "{topic}",
  "scenes": [
    {{
      "id": "scene_1",
      "label": "Short title",
      "narration_hi": "देवनागरी में स्वाभाविक वाक्य...",
      "subtitle_hinglish": "Roman Hinglish mein exact same sentence..."
    }}
  ]
}}
"""


async def _synth_edge_tts_async(
    text: str,
    out_path: Path,
    voice: str,
    rate: str,
    pitch: str,
) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        pitch=pitch,
    )
    await communicate.save(str(out_path))


def _run_async(coro):
    """Run async coroutine safely inside both regular Python and Jupyter/Colab."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    import nest_asyncio

    nest_asyncio.apply()
    return asyncio.get_event_loop().run_until_complete(coro)


def _synth_gemini_tts(
    text: str,
    out_path: Path,
    voice: str = "Kore",
    model: str = "gemini-3.8-flash-lite-tts",
) -> Path:
    """Optional swappable Gemini TTS backend (requires GEMINI_API_KEY & google-genai).

    Note: Verify current free-tier availability in Google AI Studio before using
    for high-volume generation. Uses v1beta API as required by Gemini 3.8 TTS.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Set it in Colab Secrets or environment, "
            "or keep provider='edge_tts' (₹0 default)."
        )

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    response = client.models.generate_content(
        model=model,
        contents=text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                )
            ),
        ),
    )

    audio_bytes = None
    for part in response.candidates[0].content.parts:
        inline = getattr(part, "inline_data", None)
        if inline and getattr(inline, "data", None):
            audio_bytes = inline.data
            break
    if not audio_bytes:
        raise RuntimeError("Gemini TTS returned no audio bytes.")

    out_wav = out_path.with_suffix(".wav")
    out_wav.write_bytes(audio_bytes)
    return out_wav


def synthesize_speech(
    text: str,
    out_path: Path,
    *,
    provider: str = "edge_tts",
    voice: str = "hi-IN-MadhurNeural",
    rate: str = DEFAULT_TTS_RATE,
    pitch: str = DEFAULT_TTS_PITCH,
    fallback_lang: str = "hi",
    retries: int = 2,
) -> Path:
    """Synthesize spoken audio from `narration_hi` using a swappable TTS backend."""
    if not text or not text.strip():
        raise ValueError("TTS text cannot be empty.")

    out_path.parent.mkdir(parents=True, exist_ok=True)

    if provider == "gemini_tts":
        return _synth_gemini_tts(text=text, out_path=out_path, voice=voice)

    if provider != "edge_tts":
        raise ValueError(f"Unsupported TTS provider: {provider!r}")

    last_err: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            _run_async(_synth_edge_tts_async(text, out_path, voice, rate, pitch))
            if out_path.exists() and out_path.stat().st_size > 1000:
                return out_path
            last_err = RuntimeError("edge-tts returned an empty audio file.")
        except Exception as err:
            last_err = err
            if attempt < retries:
                import time

                time.sleep(1.0 * (attempt + 1))

    # Last-resort fallback only if edge-tts is temporarily unavailable
    from gtts import gTTS

    print(
        f"  [fallback] edge-tts failed ({last_err}); falling back to gTTS ({fallback_lang})."
    )
    gTTS(text=text, lang=fallback_lang, tld="co.in").save(str(out_path))
    return out_path


def measure_loudness(audio_path: Path, target_lufs: float = TARGET_LUFS) -> dict:
    """Run FFmpeg loudnorm pass 1 and return measured loudness JSON stats."""
    ffmpeg = resolve_ffmpeg()
    af = f"loudnorm=I={target_lufs}:TP={TARGET_TP}:LRA={TARGET_LRA}:print_format=json"
    proc = subprocess.run(
        [ffmpeg, "-i", str(audio_path), "-af", af, "-f", "null", "-"],
        text=True,
        capture_output=True,
        check=True,
    )
    match = re.search(r"\{\s*\"input_i\".*?\}", proc.stderr, re.DOTALL)
    if not match:
        raise RuntimeError("Could not parse FFmpeg loudnorm measurement JSON.")
    return json.loads(match.group(0))


def normalize_loudness(
    in_wav: Path,
    out_wav: Path,
    target_lufs: float = TARGET_LUFS,
) -> Tuple[dict, dict]:
    """Normalize final narration audio to -16 LUFS using two-pass FFmpeg loudnorm."""
    ffmpeg = resolve_ffmpeg()
    before = measure_loudness(in_wav, target_lufs=target_lufs)

    af_pass2 = (
        f"loudnorm=I={target_lufs}:TP={TARGET_TP}:LRA={TARGET_LRA}:"
        f"measured_I={before['input_i']}:"
        f"measured_TP={before['input_tp']}:"
        f"measured_LRA={before['input_lra']}:"
        f"measured_thresh={before['input_thresh']}:"
        f"offset={before['target_offset']}:"
        f"linear=true:print_format=summary"
    )
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(in_wav),
            "-af",
            af_pass2,
            "-ar",
            "44100",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )
    after = measure_loudness(out_wav, target_lufs=target_lufs)
    return before, after


def generate_synced_voiceover(
    scenes: Iterable[dict],
    work_dir: Path,
    srt_path: Path,
    *,
    provider: str = "edge_tts",
    voice: str = "hi-IN-MadhurNeural",
    rate: str = DEFAULT_TTS_RATE,
    pitch: str = DEFAULT_TTS_PITCH,
    pause_seconds: float = DEFAULT_PAUSE_SECONDS,
    normalize: bool = True,
    target_lufs: float = TARGET_LUFS,
    max_caption_chars: int = 42,
    fallback_lang: str = "hi",
) -> dict:
    """Generate scene-by-scene voiceover from `narration_hi` and captions from `subtitle_hinglish`.

    Returns exact durations, SRT path, final normalized WAV path, and loudness stats
    so visual scenes, captions, and audio stay strictly synchronized.
    """
    ffmpeg = resolve_ffmpeg()
    work_dir.mkdir(parents=True, exist_ok=True)
    srt_path.parent.mkdir(parents=True, exist_ok=True)

    timings: dict[str, float] = {}
    scene_details: List[dict] = []
    srt_entries: List[str] = []
    padded_wavs: List[Path] = []
    cursor = 0.0
    sub_idx = 1

    scene_list = list(scenes)
    for idx, sc in enumerate(scene_list):
        scene_id = sc["id"]
        # Strict Dual-Script rule: TTS gets narration_hi ONLY; captions get subtitle_hinglish ONLY.
        tts_text = sc.get("narration_hi") or sc.get("narration", "")
        sub_text = sc.get("subtitle_hinglish") or sc.get("narration", "")
        if not tts_text.strip():
            raise ValueError(f"Scene {scene_id!r} is missing narration_hi text.")
        if not sub_text.strip():
            raise ValueError(f"Scene {scene_id!r} is missing subtitle_hinglish text.")

        raw_audio = work_dir / f"scene_{idx}_{scene_id}.mp3"
        wav_padded = work_dir / f"scene_{idx}_{scene_id}.wav"

        raw_audio = synthesize_speech(
            tts_text,
            raw_audio,
            provider=provider,
            voice=voice,
            rate=rate,
            pitch=pitch,
            fallback_lang=fallback_lang,
        )

        speech_dur = get_audio_duration(raw_audio)
        pause = pause_seconds if idx < len(scene_list) - 1 else 0.35
        scene_dur = speech_dur + pause
        timings[scene_id] = round(scene_dur, 3)

        # Convert to uniform PCM WAV with exact tail pause so concatenation has zero drift
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(raw_audio),
                "-af",
                f"apad=pad_dur={pause:.3f}",
                "-t",
                f"{scene_dur:.3f}",
                "-ar",
                "44100",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(wav_padded),
            ],
            check=True,
        )
        exact_wav_dur = get_audio_duration(wav_padded)
        timings[scene_id] = round(exact_wav_dur, 3)
        padded_wavs.append(wav_padded)

        # Build subtitle_hinglish captions matched strictly to this scene's real speech window
        chunks = split_caption_chunks(sub_text, max_chars=max_caption_chars)
        total_chars = max(1, sum(len(c) for c in chunks))
        local_t = cursor
        for c in chunks:
            c_dur = speech_dur * (len(c) / total_chars)
            srt_entries.append(
                f"{sub_idx}\n{fmt_srt_time(local_t)} --> {fmt_srt_time(local_t + c_dur)}\n{c}\n"
            )
            local_t += c_dur
            sub_idx += 1

        scene_details.append(
            {
                "id": scene_id,
                "label": sc.get("label", ""),
                "narration_hi": tts_text,
                "subtitle_hinglish": sub_text,
                "start": round(cursor, 3),
                "speech_duration": round(speech_dur, 3),
                "scene_duration": round(exact_wav_dur, 3),
                "end": round(cursor + exact_wav_dur, 3),
            }
        )
        cursor += exact_wav_dur

    # Concatenate all padded WAVs
    concat_list = work_dir / "audio_list.txt"
    concat_list.write_text(
        "\n".join(f"file '{w.resolve()}'" for w in padded_wavs), encoding="utf-8"
    )
    raw_full_wav = work_dir / "full_narration_raw.wav"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c:a",
            "pcm_s16le",
            str(raw_full_wav),
        ],
        check=True,
    )

    final_wav = work_dir / "full_narration.wav"
    loudness_stats = {}
    if normalize:
        before, after = normalize_loudness(
            raw_full_wav, final_wav, target_lufs=target_lufs
        )
        loudness_stats = {
            "before_lufs": before["input_i"],
            "before_tp": before["input_tp"],
            "after_lufs": after["input_i"],
            "after_tp": after["input_tp"],
            "target_lufs": target_lufs,
        }
    else:
        shutil.copy2(raw_full_wav, final_wav)

    final_dur = get_audio_duration(final_wav)
    srt_path.write_text("\n".join(srt_entries), encoding="utf-8")
    (work_dir / "timings.json").write_text(
        json.dumps(timings, indent=2), encoding="utf-8"
    )

    report = {
        "provider": provider,
        "voice": voice,
        "rate": rate,
        "pitch": pitch,
        "pause_seconds": pause_seconds,
        "timings": timings,
        "scenes": scene_details,
        "total_scene_duration": round(cursor, 3),
        "final_audio_duration": round(final_dur, 3),
        "sync_drift_seconds": round(abs(final_dur - cursor), 4),
        "loudness": loudness_stats,
        "audio_path": str(final_wav),
        "srt_path": str(srt_path),
    }
    (work_dir / "voiceover_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report
