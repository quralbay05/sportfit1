import math
import flet as ft
import flet.canvas as cv

from workouts import CHOREOGRAPHIES, MOVE_DURATIONS

SKIN = "#e2a17c"
GREEN = "#5ba77a"
LIME = "#c8ff51"
PANTS = "#5558b6"
LIGHT = (-0.43, 0.66, -0.58)


def _add(a, b): return tuple(x + y for x, y in zip(a, b))
def _sub(a, b): return tuple(x - y for x, y in zip(a, b))
def _mul(v, s): return tuple(x * s for x in v)
def _dot(a, b): return sum(x * y for x, y in zip(a, b))
def _cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _norm(v):
    length = math.sqrt(_dot(v, v)) or 1
    return _mul(v, 1 / length)


def _shade(color, amount):
    rgb = [int(color[i:i+2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * amount))) for c in rgb)


def body_point(local, hip_y, lean, roll=0.0, yaw=0.0):
    x, y, z = local
    x, z = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw)
    x, y = x * math.cos(roll) - y * math.sin(roll), x * math.sin(roll) + y * math.cos(roll)
    return (x, hip_y + y * math.cos(lean) - z * math.sin(lean), y * math.sin(lean) + z * math.cos(lean))


def compute_pose(pose, elapsed, started):
    """Возвращает параметры позы для текущего момента анимации."""
    p = dict(hip=151.0, lean=0.0, roll=0.0, yaw=0.0, arm_l=14.0, arm_r=14.0,
             elbow=13.0, arm_depth=-0.05, spread=2.0, knee_l=3.0, knee_r=3.0,
             hipb_l=0.0, hipb_r=0.0, shift=0.0)
    if not started:
        return p

    sequence = CHOREOGRAPHIES.get(pose, ("squat",))
    total = sum(MOVE_DURATIONS[m] for m in sequence)
    position = elapsed % total
    move = sequence[0]
    duration = MOVE_DURATIONS[move]
    for candidate in sequence:
        duration = MOVE_DURATIONS[candidate]
        if position < duration:
            move = candidate
            break
        position -= duration
    phase = position * math.tau / duration
    m = 0.5 - 0.5 * math.cos(phase)
    s = math.sin(phase)
    ld, rd = max(0, s) * m, max(0, -s) * m

    if move == "squat":
        p.update(hip=p["hip"] - 25*m, lean=-0.19*m, arm_l=14+55*m, arm_r=14+55*m,
                 knee_l=66*m, knee_r=66*m, hipb_l=10*m, hipb_r=10*m)
    elif move == "jack":
        p.update(hip=p["hip"] + 5*m, arm_l=14+144*m, arm_r=14+144*m, spread=29*m, knee_l=7*m, knee_r=7*m)
    elif move == "reach":
        p.update(arm_l=14+145*m, arm_r=14+145*m, lean=-0.035*m)
    elif move == "lunge":
        lead = 0.5 + 0.5 * s
        p.update(shift=(lead - 0.5) * 10 * m, lean=-0.08*m, arm_l=14+29*m, arm_r=14+29*m,
                 knee_l=53*lead*m, knee_r=53*(1-lead)*m, hipb_l=22*lead*m, hipb_r=22*(1-lead)*m,
                 spread=19*m)
    elif move == "stretch":
        p.update(arm_l=14+88*m, arm_r=14+68*m, roll=0.12*s*m, arm_depth=-0.18)
    elif move == "sidebend":
        p.update(arm_l=14+30*m, arm_r=14+30*m, roll=0.2*s*m)
    elif move == "core":
        p.update(hip=p["hip"] + 4*m, lean=-0.09*m, arm_l=14+45*m, arm_r=14+45*m, elbow=13+24*m,
                 knee_l=38*ld, knee_r=38*rd, hipb_l=52*ld, hipb_r=52*rd)
    elif move == "twist":
        p.update(yaw=0.2*s*m, arm_l=14+45*m, arm_r=14+25*m, arm_depth=-0.15)
    elif move == "warmup":
        l, r = 0.5 + 0.5*s, 0.5 - 0.5*s
        p.update(arm_l=14+92*l*m, arm_r=14+92*r*m, knee_l=24*l*m, knee_r=24*r*m,
                 hipb_l=34*l*m, hipb_r=34*r*m, hip=p["hip"] + 3*m)
    elif move == "march":
        l, r = 0.5 + 0.5*s, 0.5 - 0.5*s
        p.update(arm_l=14+28*r*m, arm_r=14+28*l*m, knee_l=12*l*m, knee_r=12*r*m,
                 hipb_l=32*l*m, hipb_r=32*r*m, hip=p["hip"] + 2*m)
    elif move == "highknees":
        p.update(arm_l=14+38*m, arm_r=14+38*m, elbow=24, knee_l=40*ld, knee_r=40*rd,
                 hipb_l=60*ld, hipb_r=60*rd)
    elif move == "posture":
        p.update(arm_l=14+72*m, arm_r=14+72*m, arm_depth=0.28*m, elbow=13+18*m, roll=0.035*s*m)
    elif move == "recovery":
        p.update(arm_l=14+14*m, arm_r=14+14*m, roll=0.07*s*m)
    return p


def _project(point, cx, floor):
    scale = 500 / max(200, 500 + point[2])
    return cx + point[0] * scale, floor - point[1] * scale


class Rig:
    """Рисует 3D-фигуру как набор закрашенных полигонов для ft.canvas.Canvas."""

    def __init__(self):
        self.faces = []

    def _face(self, verts, color):
        normal = _norm(_cross(_sub(verts[1], verts[0]), _sub(verts[2], verts[0])))
        brightness = 0.56 + 0.56 * abs(_dot(normal, LIGHT))
        self.faces.append((sum(v[2] for v in verts) / len(verts), _shade(color, brightness), verts))

    def _ellipsoid(self, center, radii, color, transform=None, stacks=4, sides=7):
        rings = []
        for row in range(stacks + 1):
            lat = -math.pi / 2 + math.pi * row / stacks
            ring = []
            for col in range(sides):
                lon = math.tau * col / sides
                off = (radii[0]*math.cos(lat)*math.cos(lon), radii[1]*math.sin(lat), radii[2]*math.cos(lat)*math.sin(lon))
                pt = _add(center, off)
                ring.append(transform(pt) if transform else pt)
            rings.append(ring)
        for row in range(stacks):
            for col in range(sides):
                nc = (col + 1) % sides
                self._face((rings[row][col], rings[row][nc], rings[row+1][nc], rings[row+1][col]), color)

    def _capsule(self, start, end, radius, color, sides=6):
        axis = _norm(_sub(end, start))
        ref = (0, 0, 1) if abs(axis[2]) < 0.9 else (0, 1, 0)
        across = _norm(_cross(axis, ref))
        depth = _norm(_cross(axis, across))
        length = math.dist(start, end)
        mid = _mul(_add(start, end), 0.5)
        rings = []
        for row in range(6):
            ang = -math.pi / 2 + math.pi * row / 5
            center = _add(mid, _mul(axis, length * 0.5 * math.sin(ang)))
            rr = radius * math.cos(ang)
            ring = []
            for col in range(sides):
                a = math.tau * col / sides
                ring.append(_add(center, _add(_mul(across, rr*math.cos(a)), _mul(depth, rr*math.sin(a)))))
            rings.append(ring)
        for row in range(5):
            for col in range(sides):
                nc = (col + 1) % sides
                self._face((rings[row][col], rings[row][nc], rings[row+1][nc], rings[row+1][col]), color)

    def _torso(self, hip, lean, roll, yaw):
        profile = ((8, 23, 16), (20, 26, 18), (48, 29, 19), (76, 35, 22), (96, 38, 22), (109, 31, 19))
        rings = []
        for y, rx, rz in profile:
            ring = []
            for col in range(12):
                a = math.tau * col / 12
                ring.append(body_point((rx*math.cos(a), y, rz*math.sin(a)), hip, lean, roll, yaw))
            rings.append(ring)
        for row in range(len(rings) - 1):
            for col in range(12):
                nc = (col + 1) % 12
                self._face((rings[row][col], rings[row][nc], rings[row+1][nc], rings[row+1][col]), GREEN)

    def _build(self, p):
        hip = p["hip"]
        tf = lambda q: body_point(q, hip, p["lean"], p["roll"], p["yaw"])
        self._torso(hip, p["lean"], p["roll"], p["yaw"])
        self._ellipsoid((0, hip + 2, 0), (28, 20, 20), PANTS)
        self._ellipsoid((0, 117, 0), (11, 16, 11), "#c98266", transform=tf)
        self._ellipsoid((0, 164, 0), (21, 26, 18), SKIN, transform=tf)
        self._ellipsoid((0, 178, 1), (21, 13, 18), "#242823", transform=tf)

        for side in (-1, 1):
            shoulder = tf((side * 31, 96, 0))
            arm = p["arm_l"] if side < 0 else p["arm_r"]
            a = math.radians(arm)
            upper = (side * math.sin(a), -math.cos(a), p["arm_depth"])
            elbow = _add(shoulder, _mul(upper, 43))
            fa = math.radians(arm - p["elbow"])
            lower = (side * math.sin(fa), -math.cos(fa), p["arm_depth"] * 0.7)
            wrist = _add(elbow, _mul(lower, 39))
            self._capsule(shoulder, elbow, 10.5, SKIN)
            self._capsule(elbow, wrist, 8.5, SKIN)
            self._ellipsoid(wrist, (7, 9, 6), SKIN, stacks=3, sides=5)

        for side in (-1, 1):
            hb = p["hipb_l"] if side < 0 else p["hipb_r"]
            kb = p["knee_l"] if side < 0 else p["knee_r"]
            hp = (side * 13 + p["shift"], hip, 0)
            ang = math.radians(p["spread"])
            hf = math.radians(hb)
            knee = (hp[0] + side*math.sin(ang)*62, hp[1] - math.cos(hf)*62, -math.sin(hf)*45)
            shin = math.radians(hb - kb)
            ankle = (knee[0] + side*math.sin(ang*0.35)*57, knee[1] - math.cos(shin)*59, knee[2] - math.sin(shin)*37)
            self._capsule(hp, knee, 13, SKIN)
            self._capsule(knee, ankle, 9.5, SKIN)
            self._ellipsoid((ankle[0] + side*5, ankle[1] - 2, ankle[2] - 8), (18, 8, 13), LIME, stacks=3, sides=6)

    def render(self, pose, elapsed, started, width, height):
        """Возвращает список cv.Path для текущего кадра."""
        self.faces = []
        p = compute_pose(pose, elapsed, started)
        self._build(p)
        cx = width / 2
        floor = height - 40
        shapes = []
        for _, color, verts in sorted(self.faces, key=lambda f: f[0], reverse=True):
            pts = [_project(v, cx, floor) for v in verts]
            elements = [cv.Path.MoveTo(*pts[0])]
            elements += [cv.Path.LineTo(*q) for q in pts[1:]]
            elements.append(cv.Path.Close())
            shapes.append(cv.Path(elements=elements,
                                  paint=ft.Paint(style=ft.PaintingStyle.FILL, color=color)))
        return shapes
