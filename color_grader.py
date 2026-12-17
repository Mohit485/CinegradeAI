import os
import cv2
import numpy as np


lut_files = {
    "dark_somber": "dark_somber.cube",
    "hard_boost": "hard_boost.cube",
    "long_beach_morning": "long_beach_morning.cube",
    "lush_green": "lush_green.cube",
    "magic_hour": "magic_hour.cube",
    "natural_boost": "natural_boost.cube",
    "orange_and_blue": "orange_and_blue.cube",
    "soft_bw": "soft_bw.cube",
    "waves": "waves.cube",
    "blue_architecture": "blue_architecture.cube",
    "blue_hour": "blue_hour.cube",
    "cold_chrome": "cold_chrome.cube",
    "crisp_autumn": "crisp_autumn.cube",
}


def load_lut(lut_path):
    try:
        lut_size = None
        lut_data = []

        with open(lut_path, "r") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("LUT_3D_SIZE"):
                    lut_size = int(line.split()[-1])
                    continue
                if line[0].isalpha():
                    continue
                values = list(map(float, line.split()))
                if len(values) == 3:
                    lut_data.append(values)

        if lut_size is None or not lut_data:
            return None

        # .cube order: red varies fastest, green middle, blue slowest.
        # Pre-convert RGB [0..1] -> BGR float32 [0..255] once at load time
        # so we never flip channels or multiply by 255 on every frame.
        lut_array = np.array(lut_data, dtype=np.float32).reshape(
            lut_size, lut_size, lut_size, 3
        )
        lut_bgr = np.clip(lut_array[:, :, :, ::-1] * 255.0, 0.0, 255.0).astype(np.float32)

        # Precompute 256-entry uint8 -> LUT index map once per LUT
        idx_map = np.clip(
            np.rint(np.arange(256, dtype=np.float32) * ((lut_size - 1) / 255.0)),
            0,
            lut_size - 1,
        ).astype(np.int32)

        return {
            "table_bgr": lut_bgr,
            "idx_map": idx_map,
        }
    except Exception as e:
        print(f"Could not load LUT {lut_path}: {e}")
        return None


def load_lut_lib(lut_folder="lut"):
    if not os.path.isabs(lut_folder):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        lut_folder = os.path.join(base_dir, lut_folder)

    lut_lib = {}
    for style_name, file_name in lut_files.items():
        file_path = os.path.join(lut_folder, file_name)
        if os.path.exists(file_path):
            lut_data = load_lut(file_path)
            lut_lib[style_name] = lut_data
            status = "loaded" if lut_data is not None else "failed to parse"
            print(f"  LUT '{style_name}': {status}")
        else:
            lut_lib[style_name] = None
            print(f"  LUT '{style_name}': file not found — will skip for this style")
    return lut_lib


def apply_lut2frame(frame, lut_data, strength=0.4):
    """Fast vectorized 3D LUT lookup using pre-converted BGR table & index map."""
    lut_bgr = lut_data["table_bgr"]
    idx_map = lut_data["idx_map"]

    frame_u8 = np.clip(frame, 0.0, 255.0).astype(np.uint8)
    b = idx_map[frame_u8[:, :, 0]]
    g = idx_map[frame_u8[:, :, 1]]
    r = idx_map[frame_u8[:, :, 2]]

    mapped_bgr = lut_bgr[b, g, r]
    # Blend in-place to minimize allocations
    frame *= (1.0 - strength)
    frame += mapped_bgr * strength
    return np.clip(frame, 0.0, 255.0, out=frame)


def apply_brightness_contrast(frame, brightness, contrast):
    if brightness != 0:
        frame += float(brightness)
    if contrast != 0:
        alpha = 1.0 + (float(contrast) / 100.0)
        frame -= 128.0
        frame *= alpha
        frame += 128.0
    return np.clip(frame, 0.0, 255.0, out=frame)


def apply_saturation(frame, saturation_scale):
    """Apply saturation scaling in float32 HSV space without uint8 quantization."""
    frame_norm = np.clip(frame, 0.0, 255.0) * (1.0 / 255.0)
    hsv = cv2.cvtColor(frame_norm, cv2.COLOR_BGR2HSV)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * float(saturation_scale), 0.0, 1.0)
    bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    bgr *= 255.0
    return np.clip(bgr, 0.0, 255.0, out=bgr)


def apply_temperature(frame, temp):
    if temp == "warm":
        frame[:, :, 2] *= 1.04  # R
        frame[:, :, 0] *= 0.96  # B
    elif temp == "cool":
        frame[:, :, 2] *= 0.96  # R
        frame[:, :, 0] *= 1.04  # B
    return np.clip(frame, 0.0, 255.0, out=frame)


def grade_frame(frame, analysis, lut_lib):
    adjustments = analysis.get("adjustments", {})
    graded = frame.astype(np.float32)

    brightness = adjustments.get("brightness", 0)
    contrast = adjustments.get("contrast", 0)
    if brightness != 0 or contrast != 0:
        graded = apply_brightness_contrast(graded, brightness, contrast)

    saturation = adjustments.get("saturation", 1.0)
    if saturation != 1.0:
        graded = apply_saturation(graded, saturation)

    color_temp = adjustments.get("color_temp", "neutral")
    if color_temp in ("warm", "cool"):
        graded = apply_temperature(graded, color_temp)

    lut_style = adjustments.get("lut", "none")
    if lut_style and lut_style != "none" and lut_style in lut_lib:
        lut_data = lut_lib[lut_style]
        if lut_data is not None:
            graded = apply_lut2frame(graded, lut_data)

    return np.clip(graded, 0.0, 255.0).astype(np.uint8)


def build_scene_map(scene_list, all_analyses):
    scene_map = []
    for i, scene in enumerate(scene_list):
        start_frame = scene[0].get_frames()
        end_frame = scene[1].get_frames()
        if i < len(all_analyses):
            analysis = all_analyses[i]
        else:
            analysis = all_analyses[-1] if all_analyses else {}
        scene_map.append((start_frame, end_frame, analysis))
    return scene_map


def get_analysis(frame_number, scene_map):
    for start, end, analysis in scene_map:
        if start <= frame_number < end:
            return analysis
    if scene_map:
        return scene_map[-1][2]
    return {}


def apply_grading2video(video_path, scene_list, analysis_results, output_path="output_graded.mp4", lut_folder="lut"):
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    lut_library = load_lut_lib(lut_folder)
    scene_map = build_scene_map(scene_list, analysis_results)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise IOError(f"Could not open video file: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"\nVIDEO INFO: {width} x {height} @ {fps}, {total_frames} frames total")

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    if not out.isOpened():
        cap.release()
        raise IOError(f"Could not initialize VideoWriter for: {output_path}")

    frame_number = 0
    progress_interval = max(1, total_frames // 20) if total_frames > 0 else 30

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            adjustments = get_analysis(frame_number, scene_map)
            if adjustments:
                graded_frame = grade_frame(frame, adjustments, lut_library)
            else:
                graded_frame = frame

            out.write(graded_frame)
            frame_number += 1

            if total_frames > 0 and frame_number % progress_interval == 0:
                percent = 50 + int((frame_number / total_frames) * 50)
                print(f"  Progress: {percent}%  ({frame_number}/{total_frames} frames)")
    finally:
        cap.release()
        out.release()

    print(f"Graded video saved to {output_path}")
    return output_path