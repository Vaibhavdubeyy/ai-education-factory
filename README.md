# AI Education Factory (Phone-Only Starter)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Vaibhavdubeyy/ai-education-factory/blob/main/notebooks/phase1_60s_animation.ipynb)

Turn study topics into 2D animated educational videos with narration and subtitles — built to run **100% from an Android phone** using free cloud tools.

## What Works Right Now (Phase 1)

- A self-contained Google Colab notebook: [`notebooks/phase1_60s_animation.ipynb`](notebooks/phase1_60s_animation.ipynb)
- Generates a **~60-second educational animation** on **Photosynthesis**
- Supports **Hinglish**, **English**, and **Hindi** (with crisp Devanagari font rendering)
- Supports **16:9 YouTube** (`1280x720`) and **9:16 Shorts** (`720x1280`)
- Uses **Manim Community** (animated 2D diagrams), **edge-tts** (free natural voiceover), and **FFmpeg** (assembly + burned-in subtitles)
- **Zero API keys required** for this first demo!
- Preview and download the MP4 straight on your phone

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the complete system diagram, free vs. paid table, and roadmap.

## Quick Start on Android (No Laptop Needed)

1. Save `notebooks/phase1_60s_animation.ipynb` to your **Google Drive** (or push this folder to GitHub).
2. Open Chrome on Android and go to **colab.research.google.com**.
3. Tap **Upload** (or **GitHub** tab) and open `phase1_60s_animation.ipynb`.
4. Tap the **Play** button on **Step 1** (installs tools — takes ~1–2 minutes).
5. On **Step 2**, pick your **Language**, **Voice**, and **Video Format** using the dropdown menus, then tap **Play**.
6. Tap **Play** on **Step 3** to generate voice + animate + merge video.
7. Watch your 60-second MP4 in **Step 4** and tap **Download MP4** to save it to your phone!

> Tip for Android Chrome: Turn on **Desktop site** only if a Colab menu looks cramped — otherwise the form dropdowns work nicely in mobile portrait mode too!

## Security Reminder

Never paste API keys directly into code or upload `.env` / credential JSON files to GitHub. In Phase 2+, use **Colab Secrets** (the key icon in the left panel).
