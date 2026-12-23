"""16:9 tanıtım videosunun simülasyon bölümü: solda Türkçe anlatım yazıları, sağda denemeler.

  python tanitim.py --jobs 8 --out runs/tanitim_sim.mp4      |  --preview 2 9 16 25 33
"""
import argparse
import multiprocessing as mp
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw

import video as V

W, H, PW = 1920, 1080, 720
RED = (226, 45, 72)
STAGES = [("runs/v3_bastan", 10, 3.5), ("runs/v3_bastan", 30, 3.5), ("runs/v3_bastan", 40, 3.5), ("runs/v6_garanti", 30, 1.5)]
# (bölüm, bölüm içi başlangıç sn, başlık satırları, alt satırlar)
CAP = [(0, 0, ["Otonomu robot", "kendi öğrensin."], ["Robotun CAD'i 3D fizik", "simülasyonuna girer."]),
       (1, 0, ["Her turda", "24 deneme."], ["Net görünen robot en iyisi,", "saydamlar diğer denemeler."]),
       (2, 0, ["{n} deneme sonra", "24 robottan {a}'si", "AWP aldı."], ["Bu model sıfırdan,", "yalnızca deneyerek öğrendi."]),
       (3, 0, ["Yeni hedef:", "2 pin + 2 toggle."], ["Elle yazılmış rotayla başladı,", "deneyerek hızlandı."]),
       (3, 6.2, ["200 başlangıç,", "200 başarı."], ["Her birinde 70 puan ve AWP.", "Simülasyon sonucu."])]


class Panel(V.Text):
    def __init__(self, gens, seg):
        super().__init__(1200, H)
        self.u, self.t, self.gens = 1.0, 0.0, gens
        st = [next(a for a, _, i, _ in seg if i == k) for k in range(len(gens))] + [seg[-1][1]]
        at = [st[c[0]] + c[1] for c in CAP] + [st[-1]]
        g = gens[2]
        fill = dict(n=V.num(g["attempt"]), a=sum(r["info"]["awp"] for r in g["runs"]))
        self.caps = [(at[i], at[i + 1], [s.format(**fill) for s in c[2]], c[3]) for i, c in enumerate(CAP)]

    def draw(self, im, title, sub, score, timer, fade=1.0):
        out = Image.new("RGB", (W, H), (17, 18, 21))
        out.paste(im, (PW, 0))
        d = ImageDraw.Draw(out, "RGBA")
        for x in range(90):                       # panel sahaya yumuşak geçsin
            d.line([(PW + x, 0), (PW + x, H)], fill=(17, 18, 21, int(255 * (1 - x / 90) ** 2)))
        for k in range(200):
            d.line([(PW, k), (W, k)], fill=(17, 18, 21, int(150 * (1 - k / 200))))
        d.text((80, 76), "Synapse", font=self.font(44), fill=(255, 255, 255, 255))
        a, b, big, small = next((c for c in self.caps if self.t < c[1]), self.caps[-1])
        f = V.ease((self.t - a) / .45) * (1 if b == self.caps[-1][1] else 1 - V.ease((self.t - b + .3) / .3))
        al, y = int(255 * f), 350 + 26 * (1 - V.ease((self.t - a) / .45))
        size = 78
        while max(d.textlength(s, font=self.font(size)) for s in big) > PW - 110:
            size -= 2
        for s in big:
            d.text((80, y), s, font=self.font(size), fill=(255, 255, 255, al))
            y += size * 1.16
        d.rectangle([80, y + 22, 80 + int(90 * f), y + 29], fill=(*RED, al))
        y += 62
        for s in small:
            d.text((80, y), s, font=self.font(38, "Regular"), fill=(206, 208, 212, al))
            y += 52
        last = self.t >= self.caps[3][0]
        d.text((PW + 110, 66), "2 pin + 2 toggle" if last else title, font=self.font(46), fill=(255, 255, 255, int(255 * fade)))
        d.text((PW + 110, 124), sub + ("   1,5× hız" if last and "robot" in sub else ""), font=self.font(30, "Regular"), fill=(255, 255, 255, int(170 * fade)))
        d.text((W - 70, 66), f"{score} puan", font=self.font(46), fill=(255, 255, 255, int(255 * fade)), anchor="ra")
        d.text((W - 70, 124), timer, font=self.font(30, "Regular"), fill=(255, 255, 255, int(170 * fade)), anchor="ra")
        return out


def setup(gens, seg, ss):
    stage, text, raw = V.Stage(1200, H, ss), Panel(gens, seg), None
    raw = stage.draw
    stage.draw = lambda q, tg, gh, cam, al: raw(q, tg, gh, ([cam[0][0], cam[0][1], .12], cam[1] - .75, cam[2], cam[3]), al)
    return stage, text


def part(job):
    gens, seg, total, ss, fps, k0, k1, path = job
    import imageio_ffmpeg
    stage, text = setup(gens, seg, ss)
    wr = imageio_ffmpeg.write_frames(path, (W, H), fps=fps, codec="libx264", macro_block_size=2, quality=None,
                                     output_params=["-crf", "16", "-preset", "medium", "-threads", "4"])
    wr.send(None)
    for k in range(k0, k1):
        text.t = k / fps
        wr.send(np.asarray(V.frame(stage, text, gens, seg, total, k / fps).convert("RGB")).tobytes())
    wr.close()


def rec(job):
    from policy import Policy
    run, p, speed, robots = job
    pol = Policy(f"{run}/stages/stage_{p:03d}.zip")
    runs = sorted(V.record(pol, robots, 4242), key=lambda r: r["key"], reverse=True)
    print(run, p, runs[0]["info"]["points"], "AWP", sum(r["info"]["awp"] for r in runs), "/", robots, "70p", sum(r["info"]["points"] == 70 for r in runs), flush=True)
    return dict(runs=runs, attempt=pol.model.num_timesteps // 150, alpha=.20, speed=speed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--ss", type=int, default=1)
    ap.add_argument("--preview", type=float, nargs="+")
    ap.add_argument("--out", default="runs/tanitim_sim.mp4")
    a = ap.parse_args()
    with mp.get_context("spawn").Pool(4) as pool:
        gens = pool.map(rec, [(*s, 24) for s in STAGES], chunksize=1)
    seg, total = V.timeline(gens)
    print("süre", round(total, 2), [round(c, 1) for c, *_ in seg], flush=True)
    if a.preview:
        stage, text = setup(gens, seg, a.ss)
        sheet = Image.new("RGB", (960 * 2, 540 * ((len(a.preview) + 1) // 2)))
        for k, t in enumerate(a.preview):
            text.t = t
            sheet.paste(V.frame(stage, text, gens, seg, total, t).resize((960, 540)), (960 * (k % 2), 540 * (k // 2)))
        sheet.save("runs/tanitim_onizleme.png")
        return
    import imageio_ffmpeg
    cut = np.linspace(0, int(total * a.fps), a.jobs + 1).astype(int)
    parts = [f"{a.out}.{k}.mp4" for k in range(a.jobs)]
    ps = [mp.get_context("spawn").Process(target=part, args=((gens, seg, total, a.ss, a.fps, int(cut[k]), int(cut[k + 1]), parts[k]),)) for k in range(a.jobs)]
    [p.start() for p in ps]
    [p.join() for p in ps]
    assert not any(p.exitcode for p in ps), "bir parça çizilemedi"
    with open(a.out + ".txt", "w") as f:
        f.writelines(f"file '{os.path.basename(p)}'\n" for p in parts)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "concat", "-i", a.out + ".txt", "-c", "copy", a.out], check=True)
    for p in parts + [a.out + ".txt"]:
        os.remove(p)
    print("yazıldı", a.out, flush=True)


if __name__ == "__main__":
    main()
