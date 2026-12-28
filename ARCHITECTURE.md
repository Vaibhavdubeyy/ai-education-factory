# AI Education Factory — Architecture & Implementation Plan

> Built to be created and operated **100% from an Android phone** (no laptop or desktop required), starting on **free tiers**.

---

## 1. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Phone["Android Phone (Your Control Center)"]
        Browser["Mobile Browser / Web Dashboard<br/>(Large buttons, preview, download, approve)"]
        Sheet["Google Sheets App<br/>(Topic Queue: Pending → Done)"]
    end

    subgraph Cloud["Free Cloud Pipeline (Google Colab → later Cloud Run / GitHub Actions)"]
        ScriptGen["1. Script & Storyboard Generator<br/>Gemini API (google-genai SDK)"]
        TTS["2. Voiceover & Timing<br/>edge-tts (free neural voices) + ffprobe"]
        Visuals["3. 2D Visual Animation<br/>Manim Community + SVG diagrams"]
        Assembler["4. Video Assembler<br/>FFmpeg (Audio + Video + Subtitles)"]
    end

    subgraph Storage["Storage & Publishing"]
        GH["GitHub<br/>(Code & Notebooks)"]
        Drive["Google Drive<br/>(Output MP4 & SRT archive)"]
        YT["YouTube Data API v3<br/>(Upload after YOUR approval)"]
    end

    Sheet -->|"Batch topics"| ScriptGen
    Browser -->|"Single topic / Run"| ScriptGen
    ScriptGen --> TTS
    ScriptGen --> Visuals
    TTS -->|"MP3 + exact scene durations"| Visuals
    TTS -->|"MP3 + SRT subtitles"| Assembler
    Visuals -->|"MP4 (16:9 or 9:16)"| Assembler
    Assembler -->|"Final MP4"| Drive
    Drive -->|"Preview & Approval"| Browser
    Browser -->|"Approved = YES"| YT
    GH -.->|"Loads latest code"| Cloud
```

---

## 2. How Each Tool Fits (Plain-English Roles)

| Component | Role (Simple Analogy) | Phase Introduced |
| --- | --- | --- |
| **Android Phone** | The remote control & review screen | Phase 1 |
| **GitHub** | Safe online folder for your code (so nothing is lost) | Phase 1 |
| **Google Colab** | Free rented cloud computer running inside Chrome | Phase 1 |
| **Manim + SVG** | The animator that draws shapes, arrows, and diagrams | Phase 1 |
| **edge-tts** | The voice actor that reads Hindi, English, or Hinglish | Phase 1 |
| **FFmpeg** | The video editor that glues video, voice, and subtitles | Phase 1 |
| **Gemini API** | The scriptwriter that turns any topic into scenes | Phase 2 |
| **Google Sheets** | The conveyor belt / to-do list of study topics | Phase 3 |
| **Mobile Dashboard** | Clean big-button control screen (Gradio or web UI) | Phase 4 |
| **YouTube Data API v3** | The uploader that posts videos after you approve them | Phase 5 |

---

## 3. Free vs. Paid Breakdown (Verified Late 2026)

> Never put a credit card in during Phase 1–3 unless you intentionally choose to scale up.

| Service | Free Option (Start Here) | Free Limits / Caveats | Paid Upgrade (Only When Scaling) |
| --- | --- | --- | --- |
| **Video Rendering** | Google Colab Free Tier (CPU) | Temporary sessions (~idle timeout); fast enough for 60s 720p animations | Colab Pro / Cloud Run Jobs (always-on, faster renders) |
| **Code Storage** | GitHub Free | Unlimited public/private repos | Not needed |
| **Topic Queue** | Google Sheets Free | Easy mobile app editing; free Google Drive quota | Cloud database (Firestore / PostgreSQL) for huge teams |
| **Script Writing** | Gemini API Free Tier (`gemini-3.5-flash-lite` or `gemini-3.8-flash` via `google-genai`) | Rate limits apply; free-tier prompts may be used to improve Google products; Pro-tier models are paid-only | Gemini API Paid Tier (higher limits, data privacy guarantees) |
| **Voiceover (TTS)** | `edge-tts` (Python package) | **No API key**, natural Indian voices (`hi-IN-SwaraNeural`, `en-IN-NeerjaNeural`, etc.), **unofficial** Edge endpoint — best for prototyping/personal use, not high-concurrency commercial SLAs | Google Cloud Text-to-Speech, Azure AI Speech, or Gemini TTS models (official SLAs, pay-per-use) |
| **Animation & Editing** | Manim Community + SVG + FFmpeg | 100% open source and free forever | Paid GPU/CPU servers only for faster bulk rendering |
| **Publishing** | YouTube Data API v3 | Free! Default quota: **100 `videos.insert` calls/day** (separate bucket), **100 `search.list` calls/day**, and **10,000 units/day** for other endpoints. Keep uploads `private`/`unlisted` first until you tap Approve. | No fee for extra quota — requires free YouTube API compliance audit & extension request |
| **Output Storage** | Google Drive Free (15 GB) | Plenty for hundreds of compressed 60s MP4s | Google One / Cloud Storage |

---

## 4. API Key Security Rules (Never Skip These!)

1. **Never paste API keys directly into Python code** or commit them to GitHub.
2. In **Google Colab**, tap the **Key icon (Secrets)** in the left sidebar and store:
   - `GEMINI_API_KEY`
   - (Later) OAuth credentials for Google Sheets / YouTube
3. In code, read keys safely using `google.colab.userdata.get("GEMINI_API_KEY")` (or environment variables via `os.environ`).
4. `.gitignore` blocks `.env`, `*.json` credential files, and generated videos so they never leak to GitHub.

---

## 5. Phased Implementation Plan (One Small Win at a Time)

### Phase 1 — First Working 60-Second Animation *(WE ARE HERE)*
- **Goal:** Generate ONE polished 60-second animated science video (*Photosynthesis*) directly in Google Colab from your phone.
- **No API keys required yet!** (Built-in sample scripts in **Hinglish**, **English**, and **Hindi**.)
- **Output:**
  - `16:9` YouTube (1280×720) **or** `9:16` Shorts (720×1280)
  - Natural voice narration + burned-in readable subtitles + downloadable `.srt` file
  - In-browser video preview + one-tap MP4 download
- **Why no LaTeX in Phase 1?** Installing full TeX Live takes 10+ minutes on Colab free tier. Using Manim `Text` + Pango + `Noto Sans Devanagari` installs in ~1–2 minutes and renders crisp Hindi, English, and Hinglish text.

### Phase 2 — AI Script & Storyboard Generator (Gemini API)
- Connect your free Gemini API key via **Colab Secrets**.
- Enter **any study topic** (e.g., *"Newton's 3rd Law"*, *"Water Cycle"*, *"How Wi-Fi Works"*).
- Gemini returns strict JSON: 5 scenes with narration text, on-screen labels, diagram type, and YouTube title/description/tags.
- Start with reusable visual templates (Cycle diagram, Cause→Effect flow, Equation builder, Comparison split-screen, Labelled SVG).

### Phase 3 — Google Sheets Batch Topic Queue
- Create a Google Sheet with columns:
  `Topic | Language | Format (16:9 or 9:16) | Status | Video Link | Approval | YouTube URL`
- Colab reads rows where `Status = Pending`, generates each video, saves it to Google Drive, updates `Status = Ready for Review`, and waits for your approval.

### Phase 4 — Mobile-Friendly Dashboard
- Wrap the pipeline in a **Gradio** web interface (or lightweight mobile web app) with:
  - Large thumb-friendly buttons
  - Single topic box + CSV/Sheets batch upload
  - Progress bar per video
  - Embedded MP4 video player preview
  - Big **Download MP4** and **Approve for YouTube** buttons

### Phase 5 — Semi-Automatic YouTube Publishing (Human-in-the-Loop)
- Enable **YouTube Data API v3** in Google Cloud Console (free).
- Upload approved videos via `videos.insert` (always starting as `unlisted` or `private` until you verify in YouTube Studio, then flipping to `public`).
- Automatically include category `27` (Education), tags, description, and `.srt` captions (`captions.insert`).

### Phase 6 — Scale & Hardening (Optional)
- Add official paid TTS (if generating at high volume).
- Move rendering off Colab to an automated cloud worker (e.g., Cloud Run Jobs / GitHub Actions with budget caps) so your phone doesn't need to keep a browser tab open.
- Add SVG icon packs and optional LaTeX (`MathTex`) mode for advanced math/physics equations.

---

## 6. Target Future Folder Structure

We only create files as each phase starts. Here is where the repo will grow:

```text
ai-education-factory/
├── README.md
├── ARCHITECTURE.md
├── .env.example
├── .gitignore
├── requirements-phase1.txt
└── notebooks/
    └── phase1_60s_animation.ipynb   # Phase 1 (ready now!)
# Added in later phases (NOT built yet):
# ├── src/script_gen.py              # Phase 2: Gemini structured JSON script generator
# ├── src/tts_engine.py              # Phase 2: Modular TTS + SRT builder
# ├── src/templates/                 # Phase 2: Reusable Manim + SVG diagram templates
# ├── src/sheets_queue.py            # Phase 3: Google Sheets reader/updater
# ├── src/dashboard.py               # Phase 4: Mobile-friendly Gradio dashboard
# └── src/youtube_uploader.py        # Phase 5: YouTube Data API v3 uploader
```
