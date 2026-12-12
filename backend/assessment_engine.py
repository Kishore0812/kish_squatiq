import json
from pathlib import Path


SKILL_PATH = Path(__file__).resolve().parent / "squat_skill.json"


def load_skill():
    with SKILL_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def assess_repetitions(repetitions):
    skill = load_skill()
    findings = []

    for rep in repetitions:
        for rule in skill["rules"]:
            measurement = None

            if rule["id"] == "BACK_ANGLE":
                measurement = {
                    "name": "Estimated torso angle from vertical",
                    "value": rep.get("bottom_torso_angle"),
                    "unit": "degrees"
                }

            finding = {
                "rep": rep["rep"],
                "rule_id": rule["id"],
                "rule_name": rule["name"],
                "source_pages": rule["source_pages"],
                "source_section": rule["source_section"],
                "timestamp": rep["bottom_time"],
                "result": "cannot_assess",
                "measurement": measurement,
                "explanation": "",
                "feedback": rule["feedback"],
                "uncertainty": ""
            }

            if rule["side_view_assessability"] == "not_reliable":
                finding["explanation"] = (
                    "This criterion cannot be reliably evaluated "
                    "from the available side-view landmarks."
                )
                finding["uncertainty"] = (
                    "An additional camera angle is required."
                )

            elif rule["id"] == "SQUAT_DEPTH":
                finding["explanation"] = (
                    "The bottom position was detected, but the "
                    "hip crease and top of the patella were not "
                    "measured directly."
                )
                finding["uncertainty"] = (
                    "MediaPipe hip and knee joint centers are "
                    "not equivalent to the anatomical landmarks "
                    "specified by the reference."
                )

            elif rule["id"] == "BAR_MIDFOOT":
                finding["explanation"] = (
                    "Reliable barbell and midfoot coordinates "
                    "are not available yet."
                )
                finding["uncertainty"] = (
                    "Barbell alignment cannot be inferred "
                    "from body landmarks alone."
                )

            elif rule["id"] == "BACK_ANGLE":
                finding["explanation"] = (
                    "A torso angle was estimated at the bottom "
                    "position, but this alone does not establish "
                    "whether the reference standard was met."
                )
                finding["uncertainty"] = (
                    "Camera perspective, landmark estimation "
                    "and movement throughout the repetition "
                    "affect interpretation."
                )

            else:
                finding["explanation"] = (
                    "The current measurements do not provide "
                    "sufficient evidence for a reliable "
                    "pass/fail assessment."
                )
                finding["uncertainty"] = (
                    "Additional measurements or visual "
                    "verification are required."
                )

            findings.append(finding)

    return findings