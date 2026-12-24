"""Oyun parçaları, bütün saha serbest (vex3d/model.py _pieces'in 2'ye 2 maç için uyarlanmışı)."""
import numpy as np

from vex3d.model import GOAL_NAMES, _halves, axis_quat, fmt


def tum_parcalar(cfg, lay, W, B):
    """Sahadaki parçalar (2'ye 2 maç): iki yarı sahada da serbest; yalnız duvar dibindeki bardaklar sabit (iki tarafta aynı)."""
    v, items = cfg.visual, lay["items"]
    cups = [i for i in items if i["kind"] == "cup"]
    movable = lambda p: max(abs(p[0]), abs(p[1])) < 1.6
    used, loose, seated = set(), [], {}
    for it in (i for i in items if i["kind"] == "pin"):
        p = np.array(it["pos"])
        goal = next((n for (x, y, _), n in zip(lay["goals"], GOAL_NAMES) if np.hypot(x - p[0], y - p[1]) < .02), None)
        cup = next((c for c in cups if np.hypot(*(np.array(c["pos"][:2]) - p[:2])) < .012), None)
        if goal:                        # maç başında goal üstünde duran pin
            W.append(f'<body pos="{fmt(p)}" quat="{fmt(axis_quat(it["axis"]))}">{_halves(it, v)}</body>')
            W.append(f'<geom type="cylinder" size=".038 .042" pos="{fmt([p[0], p[1], p[2] + .04])}" rgba="0 0 0 0" class="fix"/>')
            seated[goal] = list(it["halves"])
        elif cup:                       # cup içinde duran pin: ikisi tek cisim gibi davranır
            used.add(cup["id"])
            cp = np.array(cup["pos"])
            mv = movable(cp)
            (B if mv else W).append(
                f'<body name="stack{it["id"]}" pos="{fmt(cp + [0, 0, .001])}">' + ("<freejoint/>" if mv else "")
                + f'<geom type="cylinder" size=".04 .1245" pos="0 0 .0425" mass="{cfg.pin_mass + cfg.cup_mass}" '
                  f'rgba="0 0 0 0" class="{"obj" if mv else "fix"}"/>'
                + f'<body pos="0 0 {p[2] - cp[2]:.4f}" quat="{fmt(axis_quat(it["axis"]))}">{_halves(it, v)}</body>'
                + f'<body quat="{fmt(axis_quat(cup["axis"]))}">{_halves(cup, v)}</body></body>')
        else:
            loose.append(it)
    for c in cups:
        if c["id"] in used:
            continue
        p = np.array(c["pos"])
        mv = movable(p)
        (B if mv else W).append(
            f'<body name="cup{c["id"]}" pos="{fmt(p + [0, 0, .001])}">' + ("<freejoint/>" if mv else "")
            + f'<geom type="cylinder" size=".04 .0823" mass="{cfg.cup_mass}" rgba="0 0 0 0" class="{"obj" if mv else "fix"}"/>'
            + f'<body quat="{fmt(axis_quat(c["axis"]))}">{_halves(c, v)}</body></body>')
    pins = []
    for it in loose:
        name = "pin" + it["id"]
        pins.append(dict(name=name, halves=list(it["halves"]), pos=np.array(it["pos"], float), quat=axis_quat(it["axis"])))
        B.append(f'<body name="{name}" pos="{fmt(it["pos"])}" quat="{fmt(axis_quat(it["axis"]))}"><freejoint name="{name}"/><geom name="{name}" type="cylinder" '
                 f'size=".037 .075" mass="{cfg.pin_mass}" rgba="0 0 0 0" class="obj"/>{_halves(it, v)}</body>')
    return pins, seated
