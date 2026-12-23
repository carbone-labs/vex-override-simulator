"""Ekransız kare çizimi (test görselleri için)."""
import mujoco
import numpy as np
from PIL import Image, ImageDraw


class Shot:
    _active = None

    def __init__(self, arena, w=640, h=480):
        # eski çizici yenisinden SONRA silinirse ortak GL bağlamını kapatıyor (Windows): önce eskisini kapat
        if Shot._active is not None:
            Shot._active.close()
        self.a, self.r = arena, mujoco.Renderer(arena.model, h, w)
        Shot._active = self.r
        self.opt = mujoco.MjvOption()

    def __call__(self, lookat, dist=1.0, az=135, el=-25, label="", boxes=False):
        cam = mujoco.MjvCamera()
        cam.lookat[:], cam.distance, cam.azimuth, cam.elevation = lookat, dist, az, el
        self.opt.geomgroup[3] = int(boxes)
        self.r.update_scene(self.a.data, cam, self.opt)
        im = Image.fromarray(self.r.render())
        if label:
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 8 * len(label) + 10, 22], fill=(0, 0, 0))
            d.text((5, 5), label, fill=(255, 255, 255))
        return im


def grid(ims, cols):
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    out = Image.new("RGB", (w * cols, h * rows), "white")
    for i, im in enumerate(ims):
        out.paste(im, ((i % cols) * w, (i // cols) * h))
    return out
