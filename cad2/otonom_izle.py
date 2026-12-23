"""İki robotlu 15 s otonomu canlı izle: 3B saha (MuJoCo) + iki robotun VEXcode C++ kodu, çalışan satır vurgulu.

  python otonom_izle.py A                 # Senaryo A: Assembly 2 sağda, AXON solda
  python otonom_izle.py B                 # Senaryo B: Assembly 2 solda, AXON sağda
  python otonom_izle.py A --adim          # her yeni kod satırında durur (İleri / BOŞLUK ile devam)
  python otonom_izle.py A --hiz 0.5       # yarı hız
  python otonom_izle.py A --video a.mp4   # pencere açmadan video kaydı (saha + kod)
  python otonom_izle.py --test 20         # iki senaryoyu başlangıç hatasıyla (±1 cm, ±1°) 20'şer kez dene

Kod pencereleri : otonom/<senaryo>/<robot>_main.cpp dosyalarının kendisi (simülasyon bu dosyaları satır satır yürütür).
3B pencere      : fareyle döndür/yakınlaştır. Kod penceresinde BOŞLUK = başlat/duraklat, SAĞ OK = bir satır ilerle.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vexsim.senaryo import SCENARIOS, build  # noqa: E402

CAM = dict(lookat=(-0.75, -0.40, 0.0), distance=3.6, azimuth=0.0, elevation=-60.0)   # kırmızı sürücü kutusundan bakış


def status_lines(M, R):
    h, g = M.awp_counts()
    tg = " ".join(f"{n}:{'KIRMIZI' if M.toggles[n] == 1 else 'nötr'}" for n in ("left", "bottom"))
    s = f"t = {M.t:5.2f} / {M.seconds:.0f} s   |   toggle {tg}   |   yarım {h}/6, goal {g}/2   |   puan {M.points()}"
    if M.result:
        s += "   |   " + ("AWP KAZANILDI" if M.result["awp"] else "AWP YOK: " + "; ".join(M.result["neden"]))
    return s


# ============================================================================ canlı
def live(key, speed, step_mode, auto=False, close_after=None):
    import tkinter as tk
    import mujoco
    import mujoco.viewer

    sc = SCENARIOS[key]
    M, R = build(key, visual=True)
    st = dict(run=auto, step=step_mode, one=False, wall=None, lines=[None] * len(R.progs), restart=False, t_open=time.perf_counter())

    root = tk.Tk()
    root.title(f"{sc['ad']} - VEXcode C++ (canlı)")
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{sw // 2}x{sh - 80}+{sw // 2}+0")          # ekranın sağ yarısı; 3B pencere solda
    root.lift()
    root.attributes("-topmost", True)
    root.after(1500, lambda: root.attributes("-topmost", False))
    top = tk.Frame(root)
    top.pack(fill="x")
    tk.Label(top, text=sc["ad"], font=("Segoe UI", 13, "bold")).pack(side="left", padx=8)
    b_run = tk.Button(top, text="▶ Başlat", width=10)
    b_run.pack(side="left", padx=4)
    b_one = tk.Button(top, text="İleri (1 satır)", width=12)
    b_one.pack(side="left", padx=4)
    b_reset = tk.Button(top, text="Baştan", width=8)
    b_reset.pack(side="left", padx=4)
    v_step = tk.BooleanVar(value=step_mode)
    tk.Checkbutton(top, text="Her satırda dur", variable=v_step).pack(side="left", padx=8)
    tk.Label(top, text="Hız").pack(side="left")
    v_speed = tk.DoubleVar(value=speed)
    tk.Scale(top, from_=0.1, to=2.0, resolution=0.1, orient="horizontal", variable=v_speed, length=140).pack(side="left")
    lbl_stat = tk.Label(root, text="", font=("Consolas", 11, "bold"), anchor="w", fg="#003366")
    lbl_stat.pack(fill="x", padx=8)

    body = tk.Frame(root)
    body.pack(fill="both", expand=True)
    texts, heads, stats = [], [], []
    for i, rinfo in enumerate(sc["robotlar"]):
        f = tk.Frame(body, bd=1, relief="sunken")
        f.grid(row=0, column=i, sticky="nsew", padx=3)
        body.columnconfigure(i, weight=1)
        head = tk.Label(f, text=f"r{i}: {rinfo['robot'].upper()} ({rinfo['taraf']}) - {rinfo['gorev']}", font=("Segoe UI", 11, "bold"),
                        fg="#b00020" if i == 0 else "#0b5394", anchor="w")
        head.pack(fill="x")
        s = tk.Label(f, text="", font=("Consolas", 10), anchor="w", fg="#444")
        s.pack(fill="x")
        t = tk.Text(f, font=("Consolas", 10), wrap="none", width=70)
        ys = tk.Scrollbar(f, command=t.yview)
        t.configure(yscrollcommand=ys.set)
        ys.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        src = R.progs[i].source.splitlines()
        for n, line in enumerate(src, 1):
            t.insert("end", f"{n:3d}  {line}\n")
        t.tag_configure("cur", background="#ffe066")
        t.tag_configure("done", foreground="#888")
        t.configure(state="disabled")
        texts.append(t)
        heads.append(head)
        stats.append(s)
    body.rowconfigure(0, weight=1)
    ev = tk.Listbox(root, height=9, font=("Consolas", 10))
    ev.pack(fill="x", padx=6, pady=4)

    def toggle_run(*_):
        st["run"] = not st["run"]
        st["wall"] = None
        b_run.configure(text="❚❚ Duraklat" if st["run"] else "▶ Devam")

    def one(*_):
        st["one"], st["run"] = True, True
        st["wall"] = None

    def reset(*_):
        st["restart"] = True
        root.quit()

    b_run.configure(command=toggle_run)
    b_one.configure(command=one)
    b_reset.configure(command=reset)
    root.bind("<space>", toggle_run)
    root.bind("<Right>", one)

    v = mujoco.viewer.launch_passive(M.model, M.data, show_left_ui=False, show_right_ui=False)
    v.cam.lookat[:], v.cam.distance, v.cam.azimuth, v.cam.elevation = CAM["lookat"], CAM["distance"], CAM["azimuth"], CAM["elevation"]
    n_ev = [0]

    def paint():
        for i, p in enumerate(R.progs):
            t = texts[i]
            t.configure(state="normal")
            t.tag_remove("cur", "1.0", "end")
            if p.current_line:
                t.tag_add("cur", f"{p.current_line}.0", f"{p.current_line + 1}.0")
                t.see(f"{max(1, p.current_line - 8)}.0")
                t.see(f"{p.current_line + 8}.0")
            t.configure(state="disabled")
            r = M.robots[i]
            pos, yaw = r.pose()
            stats[i].configure(text=f"{'BİTTİ' if p.done else 'çalışıyor'}  |  {p.status[:58]}  |  ({pos[0]:+.2f}, {pos[1]:+.2f}) m")
        lbl_stat.configure(text=status_lines(M, R))
        while n_ev[0] < len(M.events):
            t_, txt = M.events[n_ev[0]]
            ev.insert("end", f"{t_:6.2f} s  {txt}")
            ev.see("end")
            n_ev[0] += 1
        v.set_texts((mujoco.mjtFontScale.mjFONTSCALE_150, mujoco.mjtGridPos.mjGRID_TOPLEFT,
                     f"t = {M.t:.2f} s", "  |  ".join(f"{M.robots[i].name}: satır {p.current_line or '-'}" for i, p in enumerate(R.progs))))

    def loop():
        if not v.is_running() or (close_after and time.perf_counter() - st["t_open"] > close_after):
            root.quit()
            return
        if st["run"] and not R.over:
            now = time.perf_counter()
            if st["wall"] is None:
                st["wall"] = (now, M.t)
            w0, t0 = st["wall"]
            target = t0 + (now - w0) * v_speed.get()
            with v.lock():
                k = 0
                while M.t < target - 1e-9 and not R.over and k < 60:
                    R.tick()
                    k += 1
                    lines = [p.current_line for p in R.progs]
                    if lines != st["lines"]:
                        st["lines"] = lines
                        if v_step.get() or st["one"]:
                            st["run"], st["one"] = False, False
                            b_run.configure(text="▶ Devam")
                            break
            if R.over:
                st["run"] = False
                b_run.configure(text="BİTTİ")
            v.sync()
        paint()
        root.after(15, loop)

    paint()
    root.after(50, loop)
    root.mainloop()
    v.close()
    root.destroy()
    if st["restart"]:
        return live(key, v_speed.get(), v_step.get(), auto=False)
    return M.result


# ============================================================================ video
def video(key, path, fps=30):
    import imageio_ffmpeg
    import mujoco
    from PIL import Image, ImageDraw, ImageFont

    M, R = build(key, visual=True)
    W, H = 960, 720
    ren = mujoco.Renderer(M.model, H, W)
    cam = mujoco.MjvCamera()
    cam.lookat[:], cam.distance, cam.azimuth, cam.elevation = CAM["lookat"], CAM["distance"], CAM["azimuth"], CAM["elevation"]
    font = _font(15)
    small = _font(13)
    big = _font(19)
    srcs = [p.source.splitlines() for p in R.progs]
    writer = imageio_ffmpeg.write_frames(path, (W * 2, H), fps=fps, quality=7, macro_block_size=8)
    writer.send(None)
    step = 1.0 / fps
    tail = 2.0
    while M.t < M.seconds + tail - 1e-9:
        target = M.t + step
        while M.t < target - 1e-9:
            R.tick()
        ren.update_scene(M.data, cam)
        img = Image.new("RGB", (W * 2, H), (250, 250, 247))
        img.paste(Image.fromarray(ren.render()), (0, 0))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 34], fill=(0, 0, 0))
        d.text((10, 7), status_lines(M, R)[:118], font=small, fill=(255, 255, 255))
        for i, p in enumerate(R.progs):
            x0, rows = W + i * (W // 2), 40
            col = (176, 0, 32) if i == 0 else (11, 83, 148)
            d.text((x0 + 8, 6), f"r{i} {M.robots[i].name.upper()}", font=big, fill=col)
            d.text((x0 + 8, 30), (p.status or "")[:52], font=small, fill=(60, 60, 60))
            cur = p.current_line or (len(srcs[i]) if p.done else 1)
            first = max(1, min(cur - rows // 2, len(srcs[i]) - rows + 1))
            for k in range(rows):
                n = first + k
                if n > len(srcs[i]):
                    break
                y = 52 + k * 16.5
                if n == p.current_line:
                    d.rectangle([x0 + 2, y - 1, x0 + W // 2 - 4, y + 15], fill=(255, 224, 102))
                d.text((x0 + 6, y), f"{n:3d} {srcs[i][n - 1][:54]}", font=font, fill=(20, 20, 20) if n == p.current_line else (70, 70, 70))
            d.line([x0, 0, x0, H], fill=(180, 180, 180), width=2)
        writer.send(np.asarray(img).tobytes())
    writer.close()
    ren.close()
    return M.result


def _font(size):
    from PIL import ImageFont
    for f in ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


# ============================================================================ test
def test(n, seed=0):
    rng = np.random.default_rng(seed)
    out = {}
    for key in SCENARIOS:
        rows = []
        for k in range(n + 1):
            jit = None if k == 0 else (0.01, math.radians(1))
            M, R = build(key, visual=False, jitter=jit, rng=rng)
            res = R.run()
            rows.append(res)
            print(f"{key} {'nominal' if k == 0 else f'#{k:02d}'}: AWP {'EVET' if res['awp'] else 'hayır'}  puan {res['puan']}  "
                  f"{'; '.join(res['neden'])}  r-r temas {res['robot_robot_temas_s']} s", flush=True)
        ok = [r["awp"] for r in rows[1:]]
        out[key] = dict(nominal=rows[0], awp_orani=float(np.mean(ok)) if ok else None, deneme=n,
                        hatalar=[r["neden"] for r in rows[1:] if not r["awp"]])
        print(f"== {key}: nominal AWP {rows[0]['awp']}, başlangıç hatasıyla AWP oranı {out[key]['awp_orani']:.0%} ({n} deneme)")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("senaryo", nargs="?", choices=list(SCENARIOS), default="A")
    ap.add_argument("--hiz", type=float, default=1.0)
    ap.add_argument("--adim", action="store_true")
    ap.add_argument("--video")
    ap.add_argument("--test", type=int)
    ap.add_argument("--oto", action="store_true", help="pencere açılınca hemen başlat")
    ap.add_argument("--kapat", type=float, help="bu kadar saniye sonra pencereyi kapat (deneme için)")
    a = ap.parse_args()
    if a.test is not None:
        res = test(a.test)
        json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "otonom", "test_sonuclari.json"), "w", encoding="utf8"),
                  ensure_ascii=False, indent=1, default=str)
    elif a.video:
        print(video(a.senaryo, a.video))
    else:
        print(live(a.senaryo, a.hiz, a.adim, auto=a.oto, close_after=a.kapat))


if __name__ == "__main__":
    main()
