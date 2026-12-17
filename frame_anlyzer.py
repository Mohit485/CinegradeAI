import hashlib
import json
import os
import time
from typing import List, Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

VALID_LUTS = Literal[
    "dark_somber",
    "hard_boost",
    "long_beach_morning",
    "lush_green",
    "magic_hour",
    "natural_boost",
    "orange_and_blue",
    "soft_bw",
    "waves",
    "blue_architecture",
    "blue_hour",
    "cold_chrome",
    "crisp_autumn",
    "none",
]


class GradingAdjustments(BaseModel):
    brightness: int = Field(default=0, ge=-80, le=80)
    contrast: int = Field(default=0, ge=-50, le=50)
    saturation: float = Field(default=1.0, ge=0.5, le=2.0)
    color_temp: Literal["warm", "cool", "neutral"] = "neutral"
    lut: VALID_LUTS = "none"


class SceneAnalysis(BaseModel):
    scene_description: str
    mood: Literal["dark", "bright", "warm", "cold", "dramatic", "calm", "tense", "peaceful"]
    issues: List[str]
    director_note: str
    adjustments: GradingAdjustments


def setup_gemini():
    api_key = os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError(
            "GOOGLE_API_KEY not found.\n"
            "Either add it to a .env file in the project folder:\n"
            "  GOOGLE_API_KEY=your_key_here\n"
            "or set it directly in your terminal before running."
        )
    client = genai.Client(api_key=api_key)
    print("Gemini API Client created successfully")
    return client


def read_image_bytes(image_path):
    with open(image_path, "rb") as image_file:
        return image_file.read()


def compute_image_hash(image_bytes):
    return hashlib.sha256(image_bytes).hexdigest()


def analyze_frames(client, image_path, scene_number, max_retries=3):
    print(f"Analyzing Scene {scene_number}...")
    image_bytes = read_image_bytes(image_path)
    image_hash = compute_image_hash(image_bytes)

    prompt = """You are a professional cinematographer and colorist reviewing a film frame.
Analyze this image and return cinematography feedback and color grading adjustments.

Rules for adjustment values:
- brightness: integer -80 to +80. Negative = darken, positive = brighten.
- contrast: integer -50 to +50. Negative = flatten, positive = more punch.
- saturation: float 0.5 to 2.0. 1.0 = no change, 0.5 = grey, 1.8 = vivid.
- color_temp: exactly one of: "warm" / "cool" / "neutral"
- lut: pick the exact most fitting ONE from this list based on the scene mood, or "none":
  "dark_somber"        -> dark, moody, dramatic scenes
  "hard_boost"         -> high contrast punchy scenes, action or tension
  "long_beach_morning" -> bright outdoor daylight, beach, morning scenes
  "lush_green"         -> nature, forests, greenery, outdoor scenes
  "magic_hour"         -> golden hour, sunset, romantic warm scenes
  "natural_boost"      -> general natural look, slight enhancement, everyday scenes
  "orange_and_blue"    -> strong teal-orange Hollywood blockbuster look
  "soft_bw"            -> emotional, nostalgic, or timeless scenes, black and white
  "waves"              -> water, ocean, coastal, fluid calm scenes
  "blue_architecture"  -> urban, city, buildings, modern interiors
  "blue_hour"          -> dusk, twilight, nighttime, dark blue atmosphere
  "cold_chrome"        -> clinical, cold, sci-fi, desaturated metallic scenes
  "crisp_autumn"       -> autumn foliage, warm earthy tones, fall season
  "none"               -> if no LUT clearly fits this scene

Only suggest adjustments that genuinely improve cinematography. Use 0/1.0 for no change.
"""

    last_error = None
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=[
                    prompt,
                    types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=SceneAnalysis,
                ),
            )
            result = json.loads(response.text)
            result["scene_number"] = scene_number
            result["image_path"] = image_path
            result["image_hash"] = image_hash
            return result
        except Exception as e:
            last_error = e
            wait_sec = 2 ** (attempt + 1)
            if attempt < max_retries - 1:
                print(f"  Retry {attempt + 1}/{max_retries - 1} for scene {scene_number} in {wait_sec}s ({e})")
                time.sleep(wait_sec)

    raise last_error


def _fallback_analysis(scene_number, image_path, image_hash, error):
    return {
        "scene_description": "Analysis unavailable for this scene.",
        "mood": "unknown",
        "issues": [f"Gemini analysis failed: {error}"],
        "director_note": "",
        "adjustments": {
            "brightness": 0,
            "contrast": 0,
            "saturation": 1.0,
            "color_temp": "neutral",
            "lut": "none",
        },
        "scene_number": scene_number,
        "image_path": image_path,
        "image_hash": image_hash,
    }


def analyze_all_frames(client, keyframe_paths, cache_path="output/analysis_cache.json", progress_callback=None):
    cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r") as f:
                cached_list = json.load(f)
            # Key by content hash so different videos with the same filenames never collide
            cache = {item["image_hash"]: item for item in cached_list if "image_hash" in item}
        except (json.JSONDecodeError, OSError):
            cache = {}

    results = []
    total = len(keyframe_paths)

    for i, frame_path in enumerate(keyframe_paths):
        image_bytes = read_image_bytes(frame_path)
        image_hash = compute_image_hash(image_bytes)

        if image_hash in cache:
            cached_item = dict(cache[image_hash])
            cached_item["scene_number"] = i + 1
            cached_item["image_path"] = frame_path
            results.append(cached_item)
            print(f"  Scene {i + 1}: loaded from cache (no API call)")
            if progress_callback:
                progress_callback(i + 1, total)
            continue

        try:
            result = analyze_frames(client, frame_path, scene_number=i + 1)
            results.append(result)
            cache[image_hash] = result
            lut_val = result.get("adjustments", {}).get("lut", "none")
            print(f"Scene {i + 1}: {result.get('mood', 'N/A')} | LUT: {lut_val} | {result.get('scene_description', '')[:60]}...")
        except Exception as error:
            print(f"  Warning: Could not analyze scene {i + 1}. Error: {error}")
            results.append(_fallback_analysis(i + 1, frame_path, image_hash, error))

        if progress_callback:
            progress_callback(i + 1, total)

    os.makedirs(os.path.dirname(cache_path) if os.path.dirname(cache_path) else ".", exist_ok=True)
    with open(cache_path, "w") as f:
        json.dump(list(cache.values()), f, indent=2)

    print(f"\nAnalyzed {len(results)} scenes successfully.")
    return results