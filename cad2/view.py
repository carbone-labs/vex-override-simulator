"""Sahada robotları izle: her robot sırayla ileri, geri, dönüş ve her eklemini tek tek oynatır (döngü).

  python view.py                              # Assembly 2 tek başına
  python view.py --robots assembly2 axon      # iki robot aynı sahada
  python view.py --no-pieces                  # saha parçaları olmadan

Pencerede: BOŞLUK duraklat | SAĞ OK kamerayı sıradaki robota | AŞAĞI OK baştan
            3 tuşu: çarpışma kutularını göster/gizle (MuJoCo geom grubu 3)
"""
import argparse
import math
import time

import mujoco
import mujoco.viewer

from vexsim.arena import Arena

OPEN = [(0.45, 0.0, 0.0), (-0.45, 0.9, math.pi), (0.45, -0.9, 0.0)]


def program(r):
    """(süre s, açıklama, komut) listesi: robotun kendi mekanizma adlarıyla."""
    mech = list(r.mechanisms)
    steps = [(1.0, "ileri", dict(left=1, right=1)), (0.6, "dur", {}), (1.0, "geri", dict(left=-1, right=-1)),
             (0.8, "sola don", dict(left=-1, right=1)), (0.8, "saga don", dict(left=1, right=-1)), (0.5, "dur", {})]
    for k in mech:
        lo, hi = r.mechanisms[k]["range"]
        if r.mechanisms[k].get("kind") == "pnomatik":
            steps += [(1.0, f"{k}: pnomatik AC", dict(goal={k: hi})), (1.0, f"{k}: pnomatik KAPAT", dict(goal={k: lo}))] * 2
            continue
        steps += [(1.4, f"{k} -> {hi:.2f}", dict(goal={k: hi})), (1.4, f"{k} -> {lo:.2f}", dict(goal={k: lo})),
                  (0.8, f"{k} -> 0", dict(goal={k: min(max(0.0, lo), hi)}))]
    return steps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--robots", nargs="+", default=["assembly2"])
    ap.add_argument("--no-pieces", action="store_true")
    ap.add_argument("--seconds", type=float, default=None, help="otomatik kapanma (test için)")
    a = ap.parse_args()
    arena = Arena(a.robots, pieces=not a.no_pieces, starts=OPEN[:len(a.robots)])
    state = dict(pause=False, restart=False, focus=0)

    def key(code):
        if code == 32:
            state["pause"] = not state["pause"]
        elif code == 262:
            state["focus"] = (state["focus"] + 1) % len(arena.robots)
        elif code == 264:
            state["restart"] = True

    progs = [program(r) for r in arena.robots]
    t0, step_i, step_t = time.time(), [0] * len(progs), [0.0] * len(progs)
    with mujoco.viewer.launch_passive(arena.model, arena.data, key_callback=key, show_left_ui=False, show_right_ui=False) as v:
        v.cam.distance, v.cam.azimuth, v.cam.elevation = 1.8, 135, -25
        nxt = time.perf_counter()
        while v.is_running() and (a.seconds is None or time.time() - t0 < a.seconds):
            if state["restart"]:
                with v.lock():
                    arena.reset(OPEN[:len(a.robots)])
                step_i, step_t, state["restart"] = [0] * len(progs), [0.0] * len(progs), False
            if not state["pause"]:
                with v.lock():
                    for i, (r, pr) in enumerate(zip(arena.robots, progs)):
                        dur, _, cmd = pr[step_i[i]]
                        if "goal" in cmd:
                            r.set_command(); r.set_target(**cmd["goal"])
                        else:
                            r.set_command(cmd.get("left", 0), cmd.get("right", 0))
                        step_t[i] += 0.02
                        if step_t[i] >= dur:
                            step_i[i], step_t[i] = (step_i[i] + 1) % len(pr), 0.0
                    arena.step(0.02)
                r = arena.robots[state["focus"]]
                v.cam.lookat[:] = [*r.pose()[0][:2], 0.25]
                txt = "\n".join(f"{x.name}: {pr[step_i[i]][1]}" for i, (x, pr) in enumerate(zip(arena.robots, progs)))
                v.set_texts((mujoco.mjtFontScale.mjFONTSCALE_150, mujoco.mjtGridPos.mjGRID_TOPLEFT, f"t={arena.t:.1f} s", txt))
            v.sync()
            nxt += 0.02
            time.sleep(max(0.0, nxt - time.perf_counter()))


if __name__ == "__main__":
    main()
