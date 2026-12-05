# -*- coding: utf-8 -*-
"""离屏抓帧自测：渲染正式版第一组双栏页面，确认文字正立、场景图彩色正常。"""
from pathlib import Path
import csv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from psychopy import visual, core

BASE = Path(__file__).resolve().parent
IMAGES = BASE.parent / "150-photos"
SCHEDULE = BASE / "pair_schedule.csv"
OUT = BASE / "results" / "render_check_study.png"
OUT.parent.mkdir(exist_ok=True)
FONT = Path(r"C:\WINDOWS\Fonts\msyh.ttc")

with SCHEDULE.open(encoding="utf-8-sig") as f:
    trial = list(csv.DictReader(f))[0]

win = visual.Window(size=(1100, 720), fullscr=False,
                     color=(-0.82, -0.82, -0.82), units="pix")


def text_stim(text, pos, height=24, color="white"):
    font = ImageFont.truetype(str(FONT), height)
    dummy = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    bbox = d.multiline_textbbox((0, 0), text, font=font, align="center")
    pad = 8
    cw = max(2, int(bbox[2] - bbox[0] + pad * 2))
    ch = max(2, int(bbox[3] - bbox[1] + pad * 2))
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).multiline_text(
        (pad - bbox[0], pad - bbox[1]), text, font=font,
        fill=(255, 255, 255, 255), align="center")
    arr = np.asarray(canvas, dtype=np.float32) / 255.0
    arr = arr[::-1, :, :]
    return visual.ImageStim(win, image=arr, pos=pos, size=(cw, ch),
                            units="pix", interpolate=True)


def pic_stim(stem, pos, max_w=410, max_h=300):
    src = next(IMAGES.glob(f"{stem}.*"))
    with Image.open(src) as im:
        im = im.convert("RGB")
        im.thumbnail((max_w * 2, max_h * 2), Image.Resampling.LANCZOS)
        w, h = im.size
        pil = im.copy()
    scale = min(max_w / w, max_h / h, 1.0)
    return visual.ImageStim(win, image=pil, pos=pos,
                            size=(w * scale, h * scale), units="pix")

header = text_stim(f"第 1 / 15 组", (0, 325), 22)
la = text_stim("照片 A", (-250, 260), 22)
lb = text_stim("照片 B", (250, 260), 22)
qa = pic_stim(trial["image_A"], (-250, 85))
qb = pic_stim(trial["image_B"], (250, 85))
question = text_stim("哪一个社区环境更容易让您感到孤独？", (0, -145), 27)

for s in (header, la, lb, qa, qb, question):
    s.draw()
win.flip()
core.wait(0.3)
win.getMovieFrame()
win.saveMovieFrames(str(OUT))
win.close()
print("saved", OUT)
