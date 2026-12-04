# -*- coding: utf-8 -*-
"""
02_run_psychopy_demo.py

社区老年人场景孤独感知评价 Demo（中文基本信息版）

实验流程：
中文基本信息
-> 实验指导语
-> 15组A/B图片成对比较
-> 评价A图三个辅助感知维度
-> 评价B图三个辅助感知维度
-> 完成并保存CSV

本版修改：
1. 基本信息界面全部改为中文；
2. 保留社区居住年限；
3. 社区活动便利程度调整为五级；
4. 基本信息顺序固定；
5. CSV增加 community_residence_duration 字段；
6. 受访者编号由调查员填写，年龄进行整数检查；
7. 每完成一组立即保存数据。

注意：
本脚本是本地 PsychoPy Python 版 Demo。正式部署 Pavlovia 时需另行适配 PsychoJS。
"""

from pathlib import Path
from datetime import datetime
import csv
import re

try:
    from psychopy import visual, core, event, gui
except Exception as exc:
    raise SystemExit(
        "当前Python环境无法导入PsychoPy。\n"
        "请使用PsychoPy Standalone自带的Coder打开本脚本。\n"
        "原始错误：" + repr(exc)
    )

BASE = Path(__file__).resolve().parent
IMAGES = BASE / "images"
SCHEDULE = BASE / "pair_schedule.csv"
RESULTS = BASE / "results"
RESULTS.mkdir(exist_ok=True)

# ------------------------------
# 1. 检查配对表与图片编号
# ------------------------------
if not SCHEDULE.exists():
    raise SystemExit("找不到 pair_schedule.csv。请确认本脚本放在 Demo_Project 文件夹内。")

with SCHEDULE.open("r", newline="", encoding="utf-8-sig") as f:
    trials = list(csv.DictReader(f))

if len(trials) != 15:
    raise SystemExit(f"配对表应为15组，目前读取到{len(trials)}组。")

all_ids = []
for row in trials:
    all_ids.extend([row["image_A"], row["image_B"]])

if len(all_ids) != 30 or len(set(all_ids)) != 30:
    raise SystemExit("配对表检查失败：本次Demo要求30张图片各出现一次。")

missing_images = [
    image_id for image_id in sorted(set(all_ids))
    if not (IMAGES / f"{image_id}.jpg").exists()
]
if missing_images:
    raise SystemExit("以下实验图片文件缺失：" + "、".join(missing_images))

# ------------------------------
# 2. 中文基本信息
# ------------------------------
# 说明：
# participant_id由调查员填写，每位受访者必须使用唯一编号。
# 居住年限分组设置为互不重叠的四档。
info = {
    "受访者编号": "",
    "年龄（周岁）": "",
    "性别": ["男", "女"],
    "是否独自居住": ["是", "否"],
    "社区活动便利程度": [
        "非常方便",
        "比较方便",
        "一般",
        "不太方便",
        "非常不方便"
    ],
    "在本社区居住年限": [
        "不足1年",
        "1—5年",
        "6—10年",
        "10年以上"
    ],
}

dlg = gui.DlgFromDict(
    dictionary=info,
    title="社区环境照片评价｜基本信息",
    sortKeys=False
)

if not dlg.OK:
    core.quit()

participant_id = str(info["受访者编号"]).strip()
age_raw = str(info["年龄（周岁）"]).strip()

if not participant_id:
    raise SystemExit("受访者编号不能为空。请重新运行程序，并由调查员填写唯一编号。")

if not age_raw.isdigit():
    raise SystemExit("年龄请填写整数，例如：68。请重新运行程序。")

age = int(age_raw)
if age < 1 or age > 120:
    raise SystemExit("请检查年龄填写是否正确（需为1—120之间的整数）。")

gender = str(info["性别"])
living_alone = str(info["是否独自居住"])
activity_convenience = str(info["社区活动便利程度"])
community_residence_duration = str(info["在本社区居住年限"])

# 文件名中仅保留安全字符，CSV中仍保存原始受访者编号
safe_participant_id = re.sub(r"[^\w\-]", "_", participant_id)
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
out_path = RESULTS / f"{safe_participant_id}_{stamp}.csv"

# ------------------------------
# 3. 数据文件：每组一行
# ------------------------------
# CSV列名保留英文，方便后续SPSS/Python分析。
fields = [
    "participant_id",
    "age",
    "gender",
    "living_alone",
    "activity_convenience",
    "community_residence_duration",
    "trial",
    "image_A",
    "image_B",
    "choice_more_lonely",
    "A_vitality_coldness",
    "A_social_friendliness",
    "A_atmosphere_warmth",
    "B_vitality_coldness",
    "B_social_friendliness",
    "B_atmosphere_warmth",
    "timestamp"
]

data_f = out_path.open("w", newline="", encoding="utf-8-sig")
writer = csv.DictWriter(data_f, fieldnames=fields)
writer.writeheader()
data_f.flush()

# ------------------------------
# 4. 实验显示窗口
# ------------------------------
win = visual.Window(
    size=(1100, 720),
    fullscr=False,
    color=(-0.82, -0.82, -0.82),
    units="pix",
    allowGUI=True
)
mouse = event.Mouse(win=win)

def check_escape():
    """按ESC可中止实验；已经完成的试次仍会保存在CSV中。"""
    if "escape" in event.getKeys(keyList=["escape"]):
        raise KeyboardInterrupt

def text_stim(text, pos, height=24, color="white", wrap=1000):
    return visual.TextStim(
        win,
        text=text,
        pos=pos,
        height=height,
        color=color,
        font="Microsoft YaHei",
        wrapWidth=wrap,
        alignText="center",
        units="pix"
    )

def button(label, value, pos, width=180, height=82, font_size=20):
    rect = visual.Rect(
        win,
        width=width,
        height=height,
        pos=pos,
        fillColor="#F5F5F5",
        lineColor="#222222",
        lineWidth=2,
        units="pix"
    )
    label_stim = visual.TextStim(
        win,
        text=label,
        pos=pos,
        height=font_size,
        color="#222222",
        font="Microsoft YaHei",
        wrapWidth=width - 12,
        alignText="center",
        units="pix"
    )
    return {"rect": rect, "text": label_stim, "value": value}

def wait_for_choice(buttons, draw_callback):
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
                    core.wait(0.12)
                    return b["value"]

            while mouse.getPressed()[0]:
                core.wait(0.01)

def show_message(message, button_label="继续"):
    msg = text_stim(message, (0, 65), height=27, wrap=980)
    btn = button(button_label, "continue", (0, -230), width=250, height=78)

    def draw():
        msg.draw()

    wait_for_choice([btn], draw)

def get_image_stim(image_id, pos, max_w=410, max_h=300):
    path = IMAGES / f"{image_id}.jpg"
    if not path.exists():
        raise FileNotFoundError(f"找不到实验图片：{path}")

    from PIL import Image
    with Image.open(path) as im:
        w, h = im.size

    scale = min(max_w / w, max_h / h)
    size = (w * scale, h * scale)

    return visual.ImageStim(
        win,
        image=str(path),
        pos=pos,
        size=size,
        units="pix"
    )

# ------------------------------
# 5. A/B成对比较
# ------------------------------
def run_pair(trial):
    img_a = get_image_stim(trial["image_A"], (-250, 85))
    img_b = get_image_stim(trial["image_B"], (250, 85))

    header = text_stim(f"第 {trial['trial']} / 15 组", (0, 325), height=22)
    label_a = text_stim("照片 A", (-250, 260), height=22)
    label_b = text_stim("照片 B", (250, 260), height=22)

    question = text_stim(
        "哪一个社区环境更容易让您感到孤独？",
        (0, -145),
        height=27
    )
    hint = text_stim(
        "请想象自己身处这个环境时可能产生的感受，而不是判断照片中的人是否孤独。",
        (0, -190),
        height=17,
        color="#DDDDDD",
        wrap=1020
    )

    buttons = [
        button("选择照片 A", "A", (-155, -275), width=240, height=72, font_size=22),
        button("选择照片 B", "B", (155, -275), width=240, height=72, font_size=22),
    ]

    def draw():
        header.draw()
        label_a.draw()
        label_b.draw()
        img_a.draw()
        img_b.draw()
        question.draw()
        hint.draw()

    return wait_for_choice(buttons, draw)

# ------------------------------
# 6. 三个辅助感知维度
# ------------------------------
# 1代表左侧积极描述，5代表右侧消极描述。
DIMENSIONS = [
    (
        "活力感—冷清感",
        ["非常有活力", "比较有活力", "一般", "比较冷清", "非常冷清"],
        "vitality_coldness"
    ),
    (
        "社交友好性—社交不友好性",
        ["非常友好", "比较友好", "一般", "不太友好", "非常不友好"],
        "social_friendliness"
    ),
    (
        "氛围友善感—冷漠感",
        ["非常友善", "比较友善", "一般", "比较冷漠", "非常冷漠"],
        "atmosphere_warmth"
    ),
]

def rate_image(image_id, side, trial_no):
    image = get_image_stim(image_id, (0, 135), max_w=400, max_h=270)
    values = {}
    x_positions = [-440, -220, 0, 220, 440]

    for dim_name, labels, key in DIMENSIONS:
        title = text_stim(
            f"第 {trial_no} / 15 组｜现在评价照片 {side}",
            (0, 325),
            height=21
        )
        question = text_stim(
            f"请评价这张照片所呈现环境的：{dim_name}",
            (0, -65),
            height=26
        )
        hint = text_stim(
            "请从以下五个选项中选择一项。1为左侧描述，5为右侧描述。",
            (0, -112),
            height=17,
            color="#DDDDDD",
            wrap=1040
        )

        buttons = [
            button(
                f"{i + 1}\n{labels[i]}",
                i + 1,
                (x_positions[i], -235),
                width=190,
                height=92,
                font_size=16
            )
            for i in range(5)
        ]

        def draw():
            image.draw()
            title.draw()
            question.draw()
            hint.draw()

        values[key] = wait_for_choice(buttons, draw)

    return values

# ------------------------------
# 7. 正式运行
# ------------------------------
try:
    show_message(
        "欢迎参加社区环境照片评价！\n\n"
        "接下来，您会看到两张社区环境照片。\n"
        "请先选择哪一个环境更容易让您感到孤独；随后分别评价两张照片的三个方面。\n\n"
        "没有标准答案，请按照自己的真实感受选择。\n"
        "如果您不方便操作，调查员可以协助点击，但不会替您作答。"
    )

    for idx, trial in enumerate(trials, start=1):
        # 先完成A/B孤独感成对比较
        choice = run_pair(trial)

        # 紧接着评价A图，再评价B图
        a_values = rate_image(trial["image_A"], "A", idx)
        b_values = rate_image(trial["image_B"], "B", idx)

        record = {
            "participant_id": participant_id,
            "age": age,
            "gender": gender,
            "living_alone": living_alone,
            "activity_convenience": activity_convenience,
            "community_residence_duration": community_residence_duration,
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

        if idx in (5, 10):
            show_message(
                f"您已经完成 {idx} 组。\n\n"
                "可以稍作休息，准备好后点击继续。",
                button_label="继续"
            )

    show_message(
        "感谢您的参与！\n\n"
        "本次评价已经完成，数据已保存。\n"
        "请告诉调查员，过程中是否有看不清、难理解或操作不方便的地方。",
        button_label="结束"
    )

except KeyboardInterrupt:
    print("实验被ESC中止。已经完成的试次仍保存在CSV中。")

finally:
    data_f.close()
    win.close()
    core.quit()
