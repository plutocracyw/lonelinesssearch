# -*- coding: utf-8 -*-
"""
社区场景孤独感知评价 · 正式版（150 张图片池）

在 demo 基础上适配：
1. 图片来自统一图片池 `images/`（EXP001–EXP150），配对表 `pair_schedule.csv`；
2. 基本信息按讨论稿定稿为 4 项：年龄、性别、是否独居、活动方便程度（方便/一般/不太方便）；
3. 组数从配对表读取（默认 15 组、30 张），表内图片不重复、无序配对不重复；
4. 每组先 A/B 二选一“哪个环境更易感到孤独”，再分别对 A、B 各评三维度五级；
5. 每完成 5 组休息一次，结果逐组写入 CSV；诊断日志记录每一步。

渲染说明（沿用 demo 修复版）：
- 不使用 pyglet TextStim；文字由 Pillow 绘制成透明图片后用 ImageStim 显示；
- 文字数组垂直翻转并归一化到 0~1；场景图直接传 PIL Image 对象，避免 uint8 被当成 -1~1 纹理。
"""

from pathlib import Path
from datetime import datetime
import csv
import re
import traceback
import gc
import os
import sys
import argparse

from psychopy import visual, core, event, gui
from PIL import Image, ImageDraw, ImageFont, ImageColor
import numpy as np

# 仅用于端到端冒烟测试：--auto 跳过基本信息弹窗、自动作答，不影响人工模式
AUTO = "--auto" in sys.argv

BASE = Path(__file__).resolve().parent
IMAGES = BASE.parent / "150-photos"
SCHEDULE = BASE / "pair_schedule.csv"
RESULTS = BASE / "results"
RESULTS.mkdir(exist_ok=True)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
DEBUG_PATH = RESULTS / f"diagnostic_PIL_{stamp}.txt"


def log(message):
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {message}"
    print(line, flush=True)
    with DEBUG_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


log("正式版程序启动。")
log(f"项目目录：{BASE}")
log(f"图片目录：{IMAGES}")
log(f"配对表：{SCHEDULE}")

# --------------------------------------------------
# 1. 查找中文字体
# --------------------------------------------------
def find_chinese_font():
    windows_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    fonts_dir = windows_dir / "Fonts"

    candidates = [
        fonts_dir / "msyh.ttc",
        fonts_dir / "msyh.ttf",
        fonts_dir / "simhei.ttf",
        fonts_dir / "simsun.ttc",
        fonts_dir / "Deng.ttf",
        fonts_dir / "Dengb.ttf",
    ]

    for p in candidates:
        if p.exists():
            try:
                ImageFont.truetype(str(p), 24)
                return p
            except Exception:
                pass

    if fonts_dir.exists():
        for pattern in ["*msyh*", "*simhei*", "*simsun*", "*Deng*"]:
            for p in fonts_dir.glob(pattern):
                if p.is_file():
                    try:
                        ImageFont.truetype(str(p), 24)
                        return p
                    except Exception:
                        continue

    raise FileNotFoundError(
        "没有找到可用的中文字体。请检查 C:\\Windows\\Fonts 中是否存在 "
        "微软雅黑（msyh.ttc）、黑体（simhei.ttf）或宋体（simsun.ttc）。"
    )


FONT_PATH = find_chinese_font()
log(f"已找到中文字体：{FONT_PATH}")


def load_font(size):
    return ImageFont.truetype(str(FONT_PATH), max(10, int(size)))


# --------------------------------------------------
# 2. 读取并检查配对表、图片
# --------------------------------------------------
def resolve_image_path(image_id):
    raw = str(image_id).strip()
    candidate = Path(raw)

    if candidate.suffix:
        direct = IMAGES / raw
        if direct.exists():
            return direct
        stem = candidate.stem
    else:
        stem = raw

    for ext in (".jpg", ".jpeg", ".png", ".webp",
                ".JPG", ".JPEG", ".PNG", ".WEBP"):
        p = IMAGES / f"{stem}{ext}"
        if p.exists():
            return p

    if IMAGES.exists():
        for p in IMAGES.iterdir():
            if p.is_file() and p.stem == stem:
                return p
    return None


if not SCHEDULE.exists():
    raise FileNotFoundError(f"找不到配对表：{SCHEDULE}")
if not IMAGES.exists():
    raise FileNotFoundError(f"找不到图片文件夹：{IMAGES}")

with SCHEDULE.open("r", newline="", encoding="utf-8-sig") as f:
    trials = list(csv.DictReader(f))

total_trials = len(trials)
log(f"已读取配对表，共 {total_trials} 组。")
if total_trials == 0:
    raise ValueError("配对表为空，请先运行 make_pairs_study.py 生成。")

required_columns = {"trial", "image_A", "image_B"}
actual_columns = set(trials[0].keys()) if trials else set()
if not required_columns.issubset(actual_columns):
    raise ValueError(
        "配对表缺少必要列。需要 trial、image_A、image_B；"
        f"实际列名为：{sorted(actual_columns)}"
    )

all_ids = []
used_pairs = set()
for row in trials:
    a = str(row["image_A"]).strip()
    b = str(row["image_B"]).strip()
    all_ids.extend([a, b])
    pair = tuple(sorted([a, b]))
    if pair in used_pairs:
        raise ValueError(f"存在重复的无序配对：{a} vs {b}")
    used_pairs.add(pair)

if len(all_ids) != len(set(all_ids)):
    raise ValueError("配对表中存在重复图片；每名受试者看到的图片应各不相同。")

image_paths = {}
missing = []
for image_id in sorted(set(all_ids)):
    p = resolve_image_path(image_id)
    if p is None:
        missing.append(image_id)
    else:
        image_paths[image_id] = p

if missing:
    raise FileNotFoundError("以下图片编号找不到对应文件：\n" + "\n".join(missing))

log(f"图片检查通过：{len(image_paths)} 张图片均已找到。")
log("图片格式：" + ", ".join(sorted({p.suffix.lower() for p in image_paths.values()})))

# --------------------------------------------------
# 3. 中文基本信息（讨论稿定稿 4 项；受访者编号仅用于结果文件命名）
# --------------------------------------------------
info = {
    "受访者编号": "",
    "年龄（周岁）": "",
    "性别": ["男", "女"],
    "是否独自居住": ["是", "否"],
    "社区活动便利程度": ["方便", "一般", "不太方便"],
}

if AUTO:
    participant_id = "AUTO_TEST"
    age = 70
    gender = "男"
    living_alone = "否"
    activity_convenience = "一般"
    log("自动测试模式：跳过基本信息弹窗，使用默认测试信息。")
else:
    log("准备显示中文基本信息窗口。")
    dlg = gui.DlgFromDict(
        dictionary=info,
        title="社区环境照片评价｜基本信息",
        sortKeys=False,
    )

    if not dlg.OK:
        log("用户取消基本信息填写，程序正常结束。")
        raise SystemExit

    participant_id = str(info["受访者编号"]).strip()
    age_raw = str(info["年龄（周岁）"]).strip()

    if not participant_id:
        raise ValueError("受访者编号不能为空。")
    if not age_raw.isdigit():
        raise ValueError("年龄请填写整数，例如：68。")

    age = int(age_raw)
    if age < 1 or age > 120:
        raise ValueError("请检查年龄填写是否正确（需为 1—120 之间的整数）。")

    gender = str(info["性别"])
    living_alone = str(info["是否独自居住"])
    activity_convenience = str(info["社区活动便利程度"])

safe_id = re.sub(r"[^\w\-]", "_", participant_id)
out_path = RESULTS / f"{safe_id}_{stamp}.csv"

fields = [
    "participant_id", "age", "gender", "living_alone",
    "activity_convenience",
    "trial", "image_A", "image_B", "choice_more_lonely",
    "A_vitality_coldness", "A_social_friendliness", "A_atmosphere_warmth",
    "B_vitality_coldness", "B_social_friendliness", "B_atmosphere_warmth",
    "timestamp",
]

data_f = out_path.open("w", newline="", encoding="utf-8-sig")
writer = csv.DictWriter(data_f, fieldnames=fields)
writer.writeheader()
data_f.flush()
log(f"CSV已创建：{out_path}")

win = None

# --------------------------------------------------
# 4. PIL 文字绘制：完全替代 visual.TextStim
# --------------------------------------------------
def wrap_by_pixel_width(text, font, max_width):
    output_lines = []
    for paragraph in str(text).split("\n"):
        if paragraph == "":
            output_lines.append("")
            continue

        current = ""
        for char in paragraph:
            test = current + char
            bbox = font.getbbox(test)
            width = bbox[2] - bbox[0]
            if current and width > max_width:
                output_lines.append(current)
                current = char
            else:
                current = test
        output_lines.append(current)
    return "\n".join(output_lines)


def pil_text_stim(text, pos, height=24, color="white", wrap=1000):
    font = load_font(height)
    wrapped = wrap_by_pixel_width(text, font, wrap)

    spacing = max(4, int(height * 0.25))
    dummy = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    bbox = d.multiline_textbbox(
        (0, 0), wrapped, font=font, spacing=spacing, align="center"
    )

    pad = 8
    img_w = max(2, int(round(bbox[2] - bbox[0] + pad * 2)))
    img_h = max(2, int(round(bbox[3] - bbox[1] + pad * 2)))

    canvas = Image.new("RGBA", (int(img_w), int(img_h)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    try:
        rgb = ImageColor.getrgb(color)
    except Exception:
        rgb = (255, 255, 255)

    draw.multiline_text(
        (int(round(pad - bbox[0])), int(round(pad - bbox[1]))),
        wrapped,
        font=font,
        fill=(*rgb, 255),
        spacing=spacing,
        align="center",
    )

    arr = np.asarray(canvas, dtype=np.float32) / 255.0
    arr = arr[::-1, :, :]
    stim = visual.ImageStim(
        win,
        image=arr,
        pos=pos,
        size=(img_w, img_h),
        units="pix",
        interpolate=True,
        flipVert=False,
    )
    return stim


def make_button(label, value, pos, width=180, height=82, font_size=20):
    rect = visual.Rect(
        win,
        width=width,
        height=height,
        pos=pos,
        fillColor="#F5F5F5",
        lineColor="#222222",
        lineWidth=2,
        units="pix",
    )
    label_img = pil_text_stim(
        label,
        pos,
        height=font_size,
        color="#222222",
        wrap=width - 18,
    )
    return {"rect": rect, "text": label_img, "value": value}


def check_escape():
    if "escape" in event.getKeys(keyList=["escape"]):
        raise KeyboardInterrupt


def wait_for_choice(buttons, draw_callback, stage_name):
    log(f"进入交互环节：{stage_name}")

    if AUTO:
        core.wait(0.05)
        vals = [b["value"] for b in buttons]
        if "continue" in vals:
            log(f"自动选择：{stage_name}，结果=continue")
            return "continue"
        if "A" in vals and "B" in vals:
            log(f"自动选择：{stage_name}，结果=A")
            return "A"
        ints = [v for v in vals if isinstance(v, int)]
        if ints:
            pick = 3 if 3 in ints else ints[0]
            log(f"自动选择：{stage_name}，结果={pick}")
            return pick
        log(f"自动选择：{stage_name}，结果={vals[0]}")
        return vals[0]

    mouse = event.Mouse(win=win)
    mouse.clickReset()

    while True:
        check_escape()
        draw_callback()

        for b in buttons:
            b["rect"].draw()
            b["text"].draw()

        win.flip()

        if mouse.getPressed()[0]:
            pos = mouse.getPos()
            for b in buttons:
                if b["rect"].contains(pos):
                    while mouse.getPressed()[0]:
                        core.wait(0.01)
                    core.wait(0.15)
                    log(f"完成选择：{stage_name}，结果={b['value']}")
                    return b["value"]

            while mouse.getPressed()[0]:
                core.wait(0.01)


def show_message(message, button_label="继续"):
    log("准备显示提示页面。")
    msg = pil_text_stim(message, (0, 55), height=27, color="white", wrap=980)
    btn = make_button(button_label, "continue", (0, -230), 250, 78, 22)

    def draw():
        msg.draw()

    result = wait_for_choice([btn], draw, "指导语/提示页面")
    del msg, btn
    gc.collect()
    return result


# --------------------------------------------------
# 5. 图片读取：先缩小再传给显卡
# --------------------------------------------------
def get_image_stim(image_id, pos, max_w=410, max_h=300):
    path = image_paths[str(image_id).strip()]
    log(f"加载图片：{image_id} -> {path.name}")

    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((max_w * 2, max_h * 2), Image.Resampling.LANCZOS)
        w, h = im.size
        pil_im = im.copy()

    scale = min(max_w / w, max_h / h, 1.0)
    display_size = (w * scale, h * scale)

    return visual.ImageStim(
        win,
        image=pil_im,
        pos=pos,
        size=display_size,
        units="pix",
        interpolate=True,
    )


# --------------------------------------------------
# 6. 成对比较
# --------------------------------------------------
def run_pair(trial, trial_no):
    log(f"开始第{trial_no}/{total_trials}组配对：{trial['image_A']} vs {trial['image_B']}")

    img_a = get_image_stim(trial["image_A"], (-250, 85))
    img_b = get_image_stim(trial["image_B"], (250, 85))

    header = pil_text_stim(f"第 {trial_no} / {total_trials} 组", (0, 325), 22, "white")
    label_a = pil_text_stim("照片 A", (-250, 260), 22, "white")
    label_b = pil_text_stim("照片 B", (250, 260), 22, "white")
    question = pil_text_stim(
        "哪一个社区环境更容易让您感到孤独？",
        (0, -145), 27, "white",
    )
    hint = pil_text_stim(
        "请想象自己身处这个环境时可能产生的感受，而不是判断照片中的人是否孤独。",
        (0, -190), 17, "#DDDDDD", 1020,
    )

    buttons = [
        make_button("选择照片 A", "A", (-155, -275), 240, 72, 22),
        make_button("选择照片 B", "B", (155, -275), 240, 72, 22),
    ]

    def draw():
        header.draw()
        label_a.draw()
        label_b.draw()
        img_a.draw()
        img_b.draw()
        question.draw()
        hint.draw()

    choice = wait_for_choice(buttons, draw, f"第{trial_no}组孤独感成对比较")

    del img_a, img_b, header, label_a, label_b, question, hint, buttons
    gc.collect()
    return choice


# --------------------------------------------------
# 7. 三个辅助维度评价
# --------------------------------------------------
DIMENSIONS = [
    (
        "活力感—冷清感",
        ["非常有活力", "比较有活力", "一般", "比较冷清", "非常冷清"],
        "vitality_coldness",
    ),
    (
        "社交友好性—社交不友好性",
        ["非常友好", "比较友好", "一般", "不太友好", "非常不友好"],
        "social_friendliness",
    ),
    (
        "氛围友善感—冷漠感",
        ["非常友善", "比较友善", "一般", "比较冷漠", "非常冷漠"],
        "atmosphere_warmth",
    ),
]


def rate_image(image_id, side, trial_no):
    log(f"开始第{trial_no}组照片{side}辅助维度评价。")
    image = get_image_stim(image_id, (0, 135), max_w=400, max_h=270)
    values = {}
    x_positions = [-440, -220, 0, 220, 440]

    for dim_name, labels, key in DIMENSIONS:
        title = pil_text_stim(
            f"第 {trial_no} / {total_trials} 组｜现在评价照片 {side}",
            (0, 325), 21, "white",
        )
        question = pil_text_stim(
            f"请评价这张照片所呈现环境的：{dim_name}",
            (0, -65), 26, "white",
        )
        hint = pil_text_stim(
            "请从以下五个选项中选择一项。1为左侧描述，5为右侧描述。",
            (0, -112), 17, "#DDDDDD", 1040,
        )

        buttons = [
            make_button(
                f"{i + 1}\n{labels[i]}",
                i + 1,
                (x_positions[i], -235),
                width=190,
                height=92,
                font_size=16,
            )
            for i in range(5)
        ]

        def draw():
            image.draw()
            title.draw()
            question.draw()
            hint.draw()

        values[key] = wait_for_choice(
            buttons, draw, f"第{trial_no}组照片{side}：{dim_name}"
        )

        del title, question, hint, buttons
        gc.collect()

    del image
    gc.collect()
    log(f"完成第{trial_no}组照片{side}辅助维度评价。")
    return values


# --------------------------------------------------
# 8. 主实验
# --------------------------------------------------
try:
    log("准备创建PsychoPy显示窗口。")
    win = visual.Window(
        size=(1100, 720),
        fullscr=False,
        color=(-0.82, -0.82, -0.82),
        units="pix",
        allowGUI=True,
    )
    log("PsychoPy显示窗口创建成功。")

    test_text = pil_text_stim(
        "实验窗口测试成功\n\n如果您能看到这段文字，请点击继续。",
        (0, 50),
        height=30,
        color="white",
        wrap=950,
    )
    test_btn = make_button("继续", "continue", (0, -180), 250, 80, 24)

    def draw_test():
        test_text.draw()

    wait_for_choice([test_btn], draw_test, "PIL文字显示测试")
    del test_text, test_btn
    gc.collect()
    log("PIL文字显示测试通过。")

    show_message(
        "欢迎参加社区环境照片评价！\n\n"
        "接下来，您会看到两张社区环境照片。\n"
        "请先选择哪一个环境更容易让您感到孤独；随后分别评价两张照片的三个方面。\n\n"
        "没有标准答案，请按照自己的真实感受选择。\n"
        "如果您不方便操作，调查员可以协助点击，但不会替您作答。"
    )

    for idx, trial in enumerate(trials, start=1):
        choice = run_pair(trial, idx)
        a_values = rate_image(trial["image_A"], "A", idx)
        b_values = rate_image(trial["image_B"], "B", idx)

        record = {
            "participant_id": participant_id,
            "age": age,
            "gender": gender,
            "living_alone": living_alone,
            "activity_convenience": activity_convenience,
            "trial": trial["trial"],
            "image_A": trial["image_A"],
            "image_B": trial["image_B"],
            "choice_more_lonely": choice,
            "A_vitality_coldness": a_values["vitality_coldness"],
            "A_social_friendliness": a_values["social_friendliness"],
            "A_atmosphere_warmth": a_values["atmosphere_warmth"],
            "B_vitality_coldness": b_values["vitality_coldness"],
            "B_social_friendliness": b_values["social_friendliness"],
            "B_atmosphere_warmth": b_values["atmosphere_warmth"],
            "timestamp": datetime.now().isoformat(timespec="seconds"),
        }

        writer.writerow(record)
        data_f.flush()
        log(f"第{idx}组数据已写入CSV。")

        del a_values, b_values, record
        gc.collect()

        if idx % 5 == 0 and idx != total_trials:
            show_message(
                f"您已经完成 {idx} 组。\n\n可以稍作休息，准备好后点击继续。",
                "继续",
            )

    show_message(
        "感谢您的参与！\n\n本次评价已经完成，数据已保存。\n"
        "请告诉调查员，过程中是否有看不清、难理解或操作不方便的地方。",
        "结束",
    )
    log(f"{total_trials}组实验全部完成。")

except KeyboardInterrupt:
    log("用户按ESC中止实验；已完成试次数据已保留。")

except Exception:
    error_text = traceback.format_exc()
    log("发生异常，完整错误如下：")
    with DEBUG_PATH.open("a", encoding="utf-8") as f:
        f.write("\n========== FULL TRACEBACK ==========\n")
        f.write(error_text)
        f.write("\n====================================\n")
    print(error_text, flush=True)
    raise

finally:
    try:
        if data_f and not data_f.closed:
            data_f.close()
            log("CSV文件已关闭。")
    except Exception:
        pass

    try:
        if win is not None:
            win.close()
            log("PsychoPy显示窗口已关闭。")
    except Exception:
        pass

    gc.collect()

log(f"程序结束。诊断日志位置：{DEBUG_PATH}")
