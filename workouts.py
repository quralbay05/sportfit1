WORKOUTS = {
    "strength": {"minutes": 12, "pose": "strength"},
    "cardio": {"minutes": 8, "pose": "cardio"},
    "core": {"minutes": 10, "pose": "core_routine"},
    "legs": {"minutes": 14, "pose": "legs"},
    "stretch": {"minutes": 9, "pose": "mobility"},
    "warmup": {"minutes": 5, "pose": "warmup_routine"},
    "interval": {"minutes": 16, "pose": "interval"},
    "posture": {"minutes": 11, "pose": "posture_routine"},
    "recovery": {"minutes": 8, "pose": "recovery"},
}

TODAY = ["strength", "cardio", "core"]

CHOREOGRAPHIES = {
    "strength": ("squat", "lunge", "reach"),
    "cardio": ("jack", "highknees", "jack"),
    "core_routine": ("core", "twist", "core"),
    "legs": ("lunge", "squat", "lunge"),
    "mobility": ("stretch", "sidebend", "reach"),
    "warmup_routine": ("warmup", "march", "jack"),
    "interval": ("jack", "highknees", "squat", "highknees"),
    "posture_routine": ("posture", "twist", "posture"),
    "recovery": ("recovery", "sidebend", "stretch"),
}

MOVE_DURATIONS = {
    "squat": 1.55, "lunge": 1.7, "reach": 1.25, "jack": 1.15,
    "highknees": 1.0, "core": 1.25, "twist": 1.35, "stretch": 1.8,
    "sidebend": 1.65, "warmup": 1.05, "march": 1.0, "posture": 1.3,
    "recovery": 2.0,
}
