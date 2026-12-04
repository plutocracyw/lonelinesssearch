# -*- coding: utf-8 -*-
"""验证：归一化 float 文字(RGBA, 翻转) + PIL Image 场景图。"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from psychopy import visual, core

BASE = Path(__file__).resolve().parent
FONT = Path(r"C:\WINDOWS\Fonts\msyh.ttc")
OUT = BASE / "results" / "render_check3.png"
OUT.parent.mkdir(exist_ok=True)

win = visual.Window(size=(900, 700), fullscr=False, color=(-0.82, -0.82, -0.82), units="pix")

font = ImageFont.truetype(str(FONT), 28)
canvas = Image.new("RGBA", (560, 60), (0, 0, 0, 0))
d = ImageDraw.Draw(canvas)
d.text((10, 12), "归一化文字：照片 A  哪一个环境更孤独？", font=font, fill=(255, 255, 255, 255))
# 数组路径：垂直翻转 + 归一化到 0~1
arr = np.asarray(canvas, dtype=np.float32) / 255.0
arr = arr[::-1, :, :]
txt = visual.ImageStim(win, image=arr, pos=(0, 240), size=(560, 60), units="pix")

img_path = sorted((BASE / "images").glob("IMG003.*"))[0]
with Image.open(img_path) as im:
    im = im.convert("RGB")
    im.thumbnail((420, 300), Image.Resampling.LANCZOS)
    pic = visual.ImageStim(win, image=im, pos=(0, -20), size=im.size, units="pix")

txt.draw(); pic.draw()
win.flip()
core.wait(0.3)
win.getMovieFrame(); win.saveMovieFrames(str(OUT))
win.close()
print("saved", OUT)
