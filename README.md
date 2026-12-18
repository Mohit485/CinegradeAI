# CINEGRADEAI: AI Video Scene Analyzer & Color Grader

An end-to-end multimodal AI pipeline that analyzes video cinematography scene by scene using **Gemini 2.5 Flash-Lite**, applies intelligent **color grading** with 3D `.cube` LUTs, and exports a browser-ready **H.264 before/after comparison video** alongside a **scene-by-scene PDF report**.

Built as a portfolio project targeting **Applied / Generative AI Engineer**, **Computer Vision Engineer**, and **Media Pipeline Engineer** roles.

<div align="center">
  <img src="ss/lt_30.gif" alt="CineGradeAI Demo Preview" width="75%">
</div>

<div align="center">
  <img src="ss/repo.gif" alt="CineGradeAI Pipeline Preview" width="75%">
</div>

---

## 📊 Pipeline Metrics & Optimizations

| Metric | Measurement / Implementation | Engineering Impact |
| :--- | :--- | :--- |
| **Token & API Efficiency** | **> 95% Cost Reduction** | Analyzes 1 representative keyframe per scene cut instead of streaming raw video to LLMs. |
| **Content-Hashed Caching** | **SHA-256 Deduplication** | Persistent disk cache (`analysis_cache.json`) keys by image content hash so identical frames hit cache and different videos never collide. |
| **Structured AI Output** | **Pydantic `response_schema`** | Enforces strict JSON schema natively via `google-genai` with exponential backoff on rate limits. |
| **Fast Color Math** | **In-place `float32` + Pre-baked BGR LUTs** | Eliminates intermediate `uint8` banding, avoids ~25 MB/frame copies, and uses precomputed 256-entry LUT index maps. |
| **Browser-Ready Export** | **FFmpeg `libx264` (`veryfast`)** | Re-encodes to `yuv420p` H.264 with `+faststart` and re-muxes original audio for seamless web playback. |
| **Grading Depth** | **5 Dynamic Parameters** | Per-scene mapping across Brightness, Contrast, Saturation, Color Temp, and 13 3D `.cube` LUTs. |

---

## 🧠 How It Works

```text
Video Input
  → Scene boundary detection      (PySceneDetect)
  → Keyframe extraction           (OpenCV)
  → Cinematography analysis       (Gemini 2.5 Flash-Lite + Pydantic Schema + SHA-256 Cache)
  → Color grading per scene       (OpenCV + in-place float32 + pre-converted 3D .cube LUTs)
  → H.264 encoding & audio mux    (FFmpeg libx264 veryfast + AAC)
  → PDF report & JSON export      (fpdf2 + analysis_data.json)
```

Each scene is analyzed independently. Gemini returns validated structured JSON containing brightness, contrast, saturation, color temperature, and LUT recommendations. Those parameters are applied mathematically to every frame in the corresponding scene.

---

## 🛠️ Tech Stack

- **Gemini 2.5 Flash-Lite (`google-genai`)** — multimodal vision analysis with native structured JSON outputs
- **Pydantic** — schema validation for grading parameters and LUT names
- **PySceneDetect** — automatic scene boundary detection
- **OpenCV & NumPy** — frame extraction, in-place `float32` color math, and 3D LUT mapping
- **FFmpeg** — fast H.264 (`libx264`, `yuv420p`) encoding and original audio re-muxing
- **fpdf2** — Unicode-safe, layout-constrained PDF report generation
- **Gradio** — session-isolated web UI for side-by-side before/after comparisons

---

## 📁 Project Structure

```text
CinegradeAI/
├── main.py                   # Pipeline coordinator + FFmpeg H.264 muxing + metrics
├── Scene_analyzer.py         # PySceneDetect boundary detection + keyframe extraction
├── frame_anlyzer.py          # Gemini API, Pydantic schema, exponential backoff, SHA-256 cache
├── color_grader.py           # In-place float32 grading + pre-converted BGR 3D LUTs
├── report_generator.py       # Unicode-safe & portrait-safe PDF report generator
├── app.py                    # Session-isolated Gradio web interface
├── requirements.txt
└── lut/                      # Place your 13 .cube LUT files here
    ├── magic_hour.cube
    ├── dark_somber.cube
    └── ...
```

---

## ⚙️ Setup

**1. Install dependencies**
```bash
pip install -r requirements.txt
```
*(Ensure `ffmpeg` is installed and available on your system `PATH` for H.264 encoding and audio re-muxing.)*

**2. Get a Gemini API key**

Go to [aistudio.google.com](https://aistudio.google.com) → Get API key.

**3. Set your API key**

Create a `.env` file in the project root:
```env
GOOGLE_API_KEY=your_key_here
```
Or export it in your terminal:
```bash
# macOS / Linux
export GOOGLE_API_KEY="your_key_here"

# Windows
set GOOGLE_API_KEY=your_key_here
```

**4. Add your LUT files**

Place your `.cube` LUT files inside the `lut/` folder. The pipeline supports these 13 LUTs:
```text
dark_somber.cube        hard_boost.cube         long_beach_morning.cube
lush_green.cube         magic_hour.cube         natural_boost.cube
orange_and_blue.cube    soft_bw.cube            waves.cube
blue_architecture.cube  blue_hour.cube          cold_chrome.cube
crisp_autumn.cube
```

---

## 🚀 Usage

### Option 1 — Terminal (CLI)
```bash
python main.py path/to/your_video.mp4 [output_dir]
```

Output files are saved to `output/` (or your custom `output_dir`):
```text
output/
├── graded_video_final.mp4    # H.264 color-graded video with original audio
├── graded_video.mp4          # Raw OpenCV intermediate video
├── analysis_report.pdf       # Scene-by-scene PDF report
├── analysis_data.json        # Structured Gemini analysis for the run
├── analysis_cache.json       # SHA-256 content-hashed API cache
└── keyframes/                # Extracted scene keyframes
```

### Option 2 — Gradio Web Interface
```bash
python app.py
```

Open `http://localhost:7860` in your browser. Each upload runs in its own isolated session folder under `gradio_output/<session_id>/` while sharing a single content-hashed `gradio_output/analysis_cache.json`.

![Gradio Interface](ss/cinegrade_app.png)

---

## 📊 Example Output

**JSON analysis per scene (`analysis_data.json`):**
```json
{
  "scene_number": 3,
  "mood": "warm",
  "scene_description": "Golden hour exterior shot of a street with long shadows.",
  "director_note": "Boost warmth to enhance the golden feel of the shot.",
  "issues": ["slightly underexposed", "low contrast"],
  "adjustments": {
    "brightness": 20,
    "contrast": 15,
    "saturation": 1.3,
    "color_temp": "warm",
    "lut": "magic_hour"
  }
}
```

---

## 🎛️ Tuning Settings for Different Videos

### Scene Detection Threshold — `Scene_analyzer.py`
```python
def find_scenes(video_path, threshold=45):
```
| Video Type | Recommended Threshold |
| :--- | :--- |
| Personal raw footage, mixed scenes | `25 – 30` |
| Nature documentary, slow cuts | `20 – 25` |
| Music video, fast cuts | `30 – 35` |
| Pre-graded film / CGI / animation | `40 – 50` |

### LUT Blend Strength — `color_grader.py`
```python
def apply_lut2frame(frame, lut_data, strength=0.4):
```
| Video Type | Recommended Strength |
| :--- | :--- |
| Personal raw / flat footage | `0.6 – 0.7` |
| Mixed personal clips | `0.5 – 0.6` |
| Already color-graded footage | `0.3 – 0.4` |
| CGI / animation | `0.25 – 0.35` |

### Color Temperature Multipliers — `color_grader.py`
```python
# In apply_temperature()
if temp == "warm":
    frame[:, :, 2] *= 1.04  # Red channel
    frame[:, :, 0] *= 0.96  # Blue channel
```
Use `1.08 / 0.92` for flat/raw footage, `1.04 / 0.96` for pre-graded film clips, and `1.03 / 0.97` for CGI/animation.

---

## ⚠️ Known Limitations

1. **CPU-Bound Frame Loop:** Processing happens frame-by-frame on the CPU. Using pre-converted BGR LUTs, in-place `float32` math, and FFmpeg `veryfast` significantly improves throughput, but long 1080p/4K videos are still slower than GPU rendering. Short clips (30–60s) are recommended for demos.
2. **Gemini API Rate Limits:** Free-tier quotas limit requests per minute/day. While keyframe extraction and SHA-256 caching minimize calls, videos with dozens of rapid cuts can hit rate limits on uncached runs (handled automatically with exponential backoff).
3. **Temporal Consistency Across Scenes:** Each keyframe is analyzed independently without memory of adjacent shots, so visually similar shots across different cuts may receive slightly different LUT or temperature recommendations.
4. **Single-Shot Videos:** `PySceneDetect` requires at least one detectable cut. Uncut single-take videos will detect zero scenes and exit early.
5. **FFmpeg Dependency for Audio & H.264:** If `ffmpeg` is not installed on the host machine, `main.py` falls back to OpenCV's silent `mp4v` output.

---

## 🗺️ Roadmap

- [ ] **GPU Acceleration (CuPy / PyTorch):** Move color math and 3D LUT indexing to CUDA tensors for real-time (60+ FPS) grading.
- [ ] **FFmpeg Direct `stdin` Piping:** Stream graded frames straight into FFmpeg to eliminate the intermediate `graded_video.mp4` disk write.
- [ ] **Temporal Consistency Memory:** Pass prior-scene grading context to Gemini so sequential shots in the same location maintain cohesive looks.
- [ ] **Pre-baked Combined LUT per Scene:** Bake brightness, contrast, saturation, color temp, and `.cube` LUT into a single 3D table once per scene for 10×+ faster rendering.
- [ ] **Automated Shot Matching & NLE Export:** Match grades to a reference hero frame and export `.xml` / `.edl` timelines for DaVinci Resolve and Premiere Pro.

---

## 📄 License

MIT License — free to use, modify, and distribute.
