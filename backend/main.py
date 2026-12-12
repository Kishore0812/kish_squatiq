from pathlib import Path
import uuid
import subprocess
import shutil
import cv2
import mediapipe as mp

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from squat_analyzer import extract_measurements, detect_repetitions
from assessment_engine import assess_repetitions

app = FastAPI(title="SquatIQ API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://squatiq.vercel.app"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
MODEL_PATH = BASE_DIR / "pose_landmarker_lite.task"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app.mount(
    "/outputs",
    StaticFiles(directory=OUTPUT_DIR),
    name="outputs"
)

MAX_SIZE = 100 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".avi",
    ".mkv"
}

# MediaPipe body landmark connections
CONNECTIONS = [
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (25, 27),
    (24, 26),
    (26, 28),
    (27, 29),
    (28, 30),
    (27, 31),
    (28, 32),
]


@app.get("/")
def home():
    return {
        "message": "SquatIQ backend is running"
    }


@app.get("/health")
def health():
    return {
        "status": "ok"
    }


@app.post("/analyze")
async def analyze_video(file: UploadFile = File(...)):

    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format. Use MP4, MOV, AVI or MKV."
        )

    video_id = uuid.uuid4().hex

    input_path = UPLOAD_DIR / f"{video_id}{extension}"
    raw_output_path = OUTPUT_DIR / f"{video_id}_raw.mp4"
    final_output_path = OUTPUT_DIR / f"{video_id}.mp4"

    size = 0

    try:
        with input_path.open("wb") as destination:

            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                size += len(chunk)

                if size > MAX_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Maximum upload size is 100 MB."
                    )

                destination.write(chunk)

        result = process_video(
            input_path,
            raw_output_path
        )

        convert_video(
            raw_output_path,
            final_output_path
        )

        return {
            "video_id": video_id,
            "status": "completed",
            "annotated_video_url": (
                f"/outputs/{video_id}.mp4"
            ),
            **result
        }

    finally:
        await file.close()

        try:
            input_path.unlink(missing_ok=True)
        except PermissionError:
            print("Warning: Uploaded file is still locked.")

        try:
            raw_output_path.unlink(missing_ok=True)
        except PermissionError:
            print("Warning: Raw output is still locked.")


def convert_video(input_path, output_path):
    """
    Convert OpenCV MP4 output to browser-compatible H.264.
    """

    ffmpeg = shutil.which("ffmpeg")

    if ffmpeg is None:
        raise HTTPException(
            status_code=500,
            detail=(
                "FFmpeg is not available. "
                "Install FFmpeg and restart the backend."
            )
        )

    command = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(output_path)
    ]

    try:
        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=120
        )

    except subprocess.TimeoutExpired:
        raise HTTPException(
            status_code=500,
            detail="Video conversion timed out."
        )

    except subprocess.CalledProcessError as error:
        print("FFmpeg error:", error.stderr)

        raise HTTPException(
            status_code=500,
            detail="Video conversion failed."
        )


def draw_pose(frame, landmarks):
    """
    Draw visible body landmarks and skeleton connections.
    """

    height, width = frame.shape[:2]

    points = {}

    for index, landmark in enumerate(landmarks):

        visibility = getattr(
            landmark,
            "visibility",
            1.0
        )

        if visibility < 0.5:
            continue

        x = int(landmark.x * width)
        y = int(landmark.y * height)

        if not (
            0 <= x < width
            and 0 <= y < height
        ):
            continue

        points[index] = (x, y)

    for start, end in CONNECTIONS:

        if start in points and end in points:

            cv2.line(
                frame,
                points[start],
                points[end],
                (0, 255, 0),
                2
            )

    for index, point in points.items():

        color = (0, 255, 255)

        if index in [
            23, 24,
            25, 26,
            27, 28
        ]:
            color = (0, 0, 255)

        cv2.circle(
            frame,
            point,
            5,
            color,
            -1
        )


def process_video(input_path, output_path):
    """
    Process uploaded video using MediaPipe Tasks API.

    Detect pose landmarks, annotate frames, extract
    joint measurements and identify candidate squat reps.
    """

    if not MODEL_PATH.exists():
        raise HTTPException(
            status_code=500,
            detail="Pose Landmarker model file is missing."
        )

    cap = cv2.VideoCapture(str(input_path))

    writer = None

    try:
        if not cap.isOpened():
            raise HTTPException(
                status_code=400,
                detail="Unable to open video."
            )

        fps = cap.get(cv2.CAP_PROP_FPS)

        width = int(
            cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        )

        height = int(
            cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        )

        total_frames = int(
            cap.get(cv2.CAP_PROP_FRAME_COUNT)
        )

        if (
            not 1 <= fps <= 120
            or width <= 0
            or height <= 0
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid video metadata."
            )

        if (
            total_frames > 0
            and total_frames / fps > 60
        ):
            raise HTTPException(
                status_code=400,
                detail="Maximum video duration is 60 seconds."
            )

        writer = cv2.VideoWriter(
            str(output_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height)
        )

        if not writer.isOpened():
            raise HTTPException(
                status_code=500,
                detail="Unable to create annotated video."
            )

        BaseOptions = mp.tasks.BaseOptions

        PoseLandmarker = (
            mp.tasks.vision.PoseLandmarker
        )

        PoseLandmarkerOptions = (
            mp.tasks.vision.PoseLandmarkerOptions
        )

        RunningMode = (
            mp.tasks.vision.RunningMode
        )

        options = PoseLandmarkerOptions(
            base_options=BaseOptions(
                model_asset_path=str(MODEL_PATH)
            ),
            running_mode=RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5
        )

        processed_frames = 0
        detected_frames = 0
        frame_measurements = []

        with PoseLandmarker.create_from_options(
            options
        ) as landmarker:

            while True:

                success, frame = cap.read()

                if not success:
                    break

                timestamp_ms = int(
                    processed_frames * 1000 / fps
                )

                processed_frames += 1

                if processed_frames / fps > 60:
                    raise HTTPException(
                        status_code=400,
                        detail="Video exceeds 60 seconds."
                    )

                rgb = cv2.cvtColor(
                    frame,
                    cv2.COLOR_BGR2RGB
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb
                )

                result = landmarker.detect_for_video(
                    mp_image,
                    timestamp_ms
                )

                if result.pose_landmarks:

                    detected_frames += 1

                    landmarks = result.pose_landmarks[0]

                    draw_pose(
                        frame,
                        landmarks
                    )

                    measurement = extract_measurements(
                        landmarks,
                        timestamp_ms / 1000,
                        width,
                        height
                    )

                    frame_measurements.append(
                        measurement
                    )

                else:

                    frame_measurements.append({
                        "timestamp": timestamp_ms / 1000,
                        "valid": False
                    })

                cv2.putText(
                    frame,
                    (
                        f"SquatIQ | "
                        f"{processed_frames / fps:.1f}s"
                    ),
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (255, 255, 255),
                    2
                )

                writer.write(frame)

        if processed_frames == 0:
            raise HTTPException(
                status_code=400,
                detail="No readable video frames."
            )

        repetitions = detect_repetitions(
            frame_measurements,
            fps
        )
        findings = assess_repetitions(repetitions)
        return {
            "duration_seconds": round(
                processed_frames / fps,
                2
            ),
            "processed_frames": processed_frames,
            "pose_detected_frames": detected_frames,
            "pose_detection_rate": round(
                detected_frames / processed_frames * 100,
                1
            ),
            "repetitions": repetitions,
            "findings": findings,
            "message": (
                "Pose annotation and candidate repetition "
                "detection completed. Barbell tracking and "
                "document-based form assessment are not "
                "yet implemented."
            )
        }

    finally:
        cap.release()

        if writer is not None:
            writer.release()