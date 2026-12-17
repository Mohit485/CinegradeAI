import cv2
import os
from scenedetect import open_video, SceneManager
from scenedetect.detectors import ContentDetector


def find_scenes(video_path, threshold=45):
    video = open_video(video_path)
    scene_manager = SceneManager()
    # ContentDetector threshold: higher means less sensitive to cuts
    scene_manager.add_detector(ContentDetector(threshold=threshold))
    scene_manager.detect_scenes(video)
    scene_list = scene_manager.get_scene_list()
    print(f"Found {len(scene_list)} scenes in the video...")
    return scene_list


def extract_keyframes(video_path, scene_list, output_folder="keyframes"):
    os.makedirs(output_folder, exist_ok=True)
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise IOError(f"Could not open video file: {video_path}")

    keyframe_paths = []
    try:
        for i, scene in enumerate(scene_list):
            start_frame = scene[0].get_frames()
            cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
            ret, frame = cap.read()
            if ret:
                frame_path = os.path.join(output_folder, f"scene_{str(i + 1).zfill(3)}.jpg")
                cv2.imwrite(frame_path, frame)
                keyframe_paths.append(frame_path)
                print(f"Saved keyframe for scene_{i + 1}: {frame_path}")
    finally:
        cap.release()

    print(f"\nExtracted {len(keyframe_paths)} keyframes total.")
    return keyframe_paths