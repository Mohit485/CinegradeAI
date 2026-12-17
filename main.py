import json
import os
import subprocess
import time

from Scene_analyzer import extract_keyframes, find_scenes
from color_grader import apply_grading2video
from frame_anlyzer import analyze_all_frames, setup_gemini
from report_generator import create_report


def _print_analysis_progress(current, total):
    pct = int((current / total) * 50) if total else 0
    print(f"  Progress: {pct}%  (analyzed {current}/{total} scenes)")


def run_pipeline(video_path, output_dir="output", cache_path=None):
    """Pipeline steps:
    1. Find all scene cuts in the video
    2. Extract one keyframe image per scene
    3. Send each keyframe to Gemini for analysis
    4. Apply the suggested color grading to the full video & re-encode H.264 + audio
    5. Generate a PDF report & save analysis_data.json
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"File not found: {video_path}")

    pipeline_start_time = time.time()

    print("=" * 50)
    print("AI VIDEO SCENE ANALYZER & COLOR GRADER")
    print("=" * 50)
    print(f"Input video: {video_path}")
    print(f"Output folder: {output_dir}\n")

    keyframe_dir = os.path.join(output_dir, "keyframes")
    graded_path = os.path.join(output_dir, "graded_video.mp4")
    report_path = os.path.join(output_dir, "analysis_report.pdf")
    json_path = os.path.join(output_dir, "analysis_data.json")
    if cache_path is None:
        cache_path = os.path.join(output_dir, "analysis_cache.json")

    os.makedirs(output_dir, exist_ok=True)

    # STEP 1: Scene Detection
    print("STEP-1: Detecting scenes...")
    scene_start_time = time.time()
    scene_list = find_scenes(video_path)
    scene_detection_time = time.time() - scene_start_time

    if not scene_list:
        print("Warning! No scenes detected. The video might be a single uncut shot.")
        return None

    total_scenes = len(scene_list)

    # STEP 2: Keyframe Extraction
    print("STEP-2: Extracting keyframes...")
    keyframe_paths = extract_keyframes(video_path, scene_list, output_folder=keyframe_dir)

    # STEP 3: AI Vision Analysis
    print("STEP-3: Analyzing frames with Gemini AI...")
    ai_start_time = time.time()
    model = setup_gemini()
    analysis_results = analyze_all_frames(
        model,
        keyframe_paths,
        cache_path=cache_path,
        progress_callback=_print_analysis_progress,
    )
    ai_analysis_time = time.time() - ai_start_time

    # Save structured analysis JSON
    with open(json_path, "w") as f:
        json.dump(analysis_results, f, indent=2)

    # STEP 4: Color Grading & Rendering
    print("STEP-4: Applying Color Grading to Video...")
    grading_start_time = time.time()
    graded_path = apply_grading2video(
        video_path=video_path,
        scene_list=scene_list,
        analysis_results=analysis_results,
        output_path=graded_path,
    )
    video_grading_time = time.time() - grading_start_time

    # Fast H.264 re-encode (browser-compatible) + original audio re-mux
    print("  Encoding H.264 (veryfast) and merging original audio...")
    final_path = graded_path.replace(".mp4", "_final.mp4")
    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-i", graded_path,
        "-i", video_path,
        "-map", "0:v:0", "-map", "1:a:0?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-shortest",
        final_path,
        "-loglevel", "error",
    ]
    try:
        subprocess.run(ffmpeg_cmd, check=True)
        graded_path = final_path
    except FileNotFoundError:
        print("  FFmpeg not found — output uses mp4v and has no audio.")
    except subprocess.CalledProcessError as e:
        print(f"  FFmpeg failed (exit code {e.returncode}) — keeping raw graded video.")

    # STEP 5: Report Generation
    print("STEP-5: Generating PDF Report...")
    report = create_report(analysis_results, output_path=report_path)

    total_pipeline_time = time.time() - pipeline_start_time

    print("\n" + "=" * 50)
    print("PIPELINE PERFORMANCE METRICS")
    print("=" * 50)
    print(f"  Total Pipeline Time:   {total_pipeline_time:.2f} seconds")
    print(f"  Total Scenes Detected: {total_scenes} scenes")
    print(f"  Scene Detection Time:  {scene_detection_time:.2f}s (~{scene_detection_time / total_scenes:.2f}s/scene)")
    print(f"  Gemini AI Analysis:    {ai_analysis_time:.2f}s (~{ai_analysis_time / total_scenes:.2f}s/keyframe)")
    print(f"  Video Grading Time:    {video_grading_time:.2f}s")
    print("=" * 50 + "\n")

    return {
        "graded_video": graded_path,
        "report": report,
        "json_data": json_path,
        "keyframe_dir": keyframe_dir,
        "analysis": analysis_results,
        "metrics": {
            "total_time_sec": round(total_pipeline_time, 2),
            "scene_count": total_scenes,
            "scene_detection_sec": round(scene_detection_time, 2),
            "ai_analysis_sec": round(ai_analysis_time, 2),
            "video_grading_sec": round(video_grading_time, 2),
        },
    }


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python main.py path/to/your/video.mp4 [output_dir]")
        sys.exit(1)
    video_file = sys.argv[1]
    out_directory = sys.argv[2] if len(sys.argv) > 2 else "output"
    run_pipeline(video_file, output_dir=out_directory)