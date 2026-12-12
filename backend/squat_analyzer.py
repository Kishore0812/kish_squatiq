import math
from statistics import median


def calculate_angle(a, b, c):
    """Calculate the angle ABC in degrees."""
    if any(point is None for point in (a, b, c)):
        return None

    ba = (a[0] - b[0], a[1] - b[1])
    bc = (c[0] - b[0], c[1] - b[1])

    denominator = math.hypot(*ba) * math.hypot(*bc)

    if denominator < 1e-8:
        return None

    cosine = sum(x * y for x, y in zip(ba, bc)) / denominator
    cosine = max(-1.0, min(1.0, cosine))

    return round(math.degrees(math.acos(cosine)), 1)


def get_point(landmarks, index, minimum_visibility=0.6):
    """Return a normalized landmark or None if unreliable."""
    if index >= len(landmarks):
        return None

    point = landmarks[index]

    if getattr(point, "visibility", 0.0) < minimum_visibility:
        return None

    if not (0 <= point.x <= 1 and 0 <= point.y <= 1):
        return None

    return (point.x, point.y)


def extract_measurements(landmarks, timestamp, width, height):
    """Extract measurements from one video frame."""
    sides = []

    for shoulder_id, hip_id, knee_id, ankle_id in [
        (11, 23, 25, 27),
        (12, 24, 26, 28)
    ]:
        shoulder = get_point(landmarks, shoulder_id)
        hip = get_point(landmarks, hip_id)
        knee = get_point(landmarks, knee_id)
        ankle = get_point(landmarks, ankle_id)

        if all(p is not None for p in (shoulder, hip, knee, ankle)):
            sides.append((shoulder, hip, knee, ankle))

    if not sides:
        return {
            "timestamp": round(timestamp, 3),
            "valid": False
        }

    # Prefer the side with the longest visible leg projection.
    shoulder, hip, knee, ankle = max(
        sides,
        key=lambda side: math.dist(side[1], side[2])
    )

    def pixel(point):
        return (point[0] * width, point[1] * height)

    shoulder_px = pixel(shoulder)
    hip_px = pixel(hip)
    knee_px = pixel(knee)
    ankle_px = pixel(ankle)

    knee_angle = calculate_angle(hip_px, knee_px, ankle_px)
    hip_angle = calculate_angle(shoulder_px, hip_px, knee_px)

    torso_angle = math.degrees(
        math.atan2(
            abs(shoulder_px[0] - hip_px[0]),
            abs(shoulder_px[1] - hip_px[1])
        )
    )

    return {
        "timestamp": round(timestamp, 3),
        "valid": True,
        "hip_y": hip[1],
        "knee_angle": knee_angle,
        "hip_angle": hip_angle,
        "torso_angle_from_vertical": round(torso_angle, 1)
    }


def detect_repetitions(frames, fps):
    """
    Detect candidate repetitions using relative hip movement.

    Thresholds below are engineering heuristics, not
    squat-form standards from the reference document.
    """
    valid = [f for f in frames if f.get("valid")]

    if len(valid) < 10:
        return []

    hip_values = [f["hip_y"] for f in valid]

    standing_level = min(hip_values)
    lowest_level = max(hip_values)
    movement_range = lowest_level - standing_level

    # Reject videos with insufficient detectable hip movement.
    if movement_range < 0.06:
        return []

    smoothed = []

    for i in range(len(valid)):
        window = hip_values[max(0, i - 3):min(len(valid), i + 4)]
        smoothed.append(median(window))

    start_threshold = standing_level + movement_range * 0.25
    bottom_threshold = standing_level + movement_range * 0.65

    repetitions = []
    active = False
    start_index = None
    bottom_index = None
    maximum_hip_y = -1

    for i, hip_y in enumerate(smoothed):
        if not active and hip_y >= start_threshold:
            active = True
            start_index = i
            bottom_index = i
            maximum_hip_y = hip_y

        elif active:
            if hip_y > maximum_hip_y:
                maximum_hip_y = hip_y
                bottom_index = i

            if hip_y <= start_threshold:
                if (
                    maximum_hip_y >= bottom_threshold
                    and bottom_index is not None
                ):
                    start = valid[start_index]
                    bottom = valid[bottom_index]
                    end = valid[i]

                    duration = end["timestamp"] - start["timestamp"]

                    if 0.5 <= duration <= 15:
                        repetitions.append({
                            "rep": len(repetitions) + 1,
                            "start_time": start["timestamp"],
                            "bottom_time": bottom["timestamp"],
                            "end_time": end["timestamp"],
                            "duration_seconds": round(duration, 2),
                            "bottom_knee_angle": bottom.get("knee_angle"),
                            "bottom_hip_angle": bottom.get("hip_angle"),
                            "bottom_torso_angle": bottom.get(
                                "torso_angle_from_vertical"
                            ),
                            "measurement_type": "estimated",
                            "assessment": "Cannot assess squat form yet"
                        })

                active = False
                start_index = None
                bottom_index = None
                maximum_hip_y = -1

    return repetitions