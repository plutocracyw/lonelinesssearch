# -*- coding: utf-8 -*-
"""
社区场景孤独感知评价 Demo：中文基本信息 + 诊断日志版

本版保留：
- 中文基本信息六项
- 15组A/B配对
- 每组先成对比较，再分别评价A图、B图的三个辅助维度
- 每组完成后立即写入CSV

本版新增：
- results中生成运行诊断日志
- 记录每个关键执行步骤
- 捕获并保存完整异常堆栈，避免 core.quit() 遮蔽错误
- 自动识别 JPG / JPEG / PNG / WEBP 图片扩展名
"""

from pathlib import Path
from datetime import datetime
import csv
import re
import traceback

from psychopy import visual, core, event, gui

BASE = Path(__file__).resolve().parent
IMAGES = BASE / "images"
SCHEDULE = BASE / "pair_schedule.csv"
RESULTS = BASE / "results"
RESULTS.mkdir(exist_ok=True)

# 先建立诊断日志，尽量记录程序从启动开始的状态
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
DEBUG_PATH = RESULTS / f"diagnostic_{stamp}.txt"

def log(message):
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {message}"
    print(line, flush=True)
    with DEBUG_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")

log("程序启动。")
log(f"项目目录：{BASE}")
log(f"图片目录：{IMAGES}")
log(f"配对表：{SCHEDULE}")

def resolve_image_path(image_id):
    """根据图片编号查找支持的图片格式。"""
    raw = str(image_id).strip()
    candidate = Path(raw)

    if candidate.suffix:
        direct = IMAGES / raw
        if direct.exists():
            return direct
        # 若CSV里带扩展名但大小写或扩展名不一致，继续按stem搜索
        stem = candidate.stem
    else:
        stem = raw

    for ext in (".jpg", ".jpeg", ".png", ".webp", ".JPG", ".JPEG", ".PNG", ".WEBP"):
        path = IMAGES / f"{stem}{ext}"
        if path.exists():
            return path

    # 最后按文件stem进行一次不区分扩展名的搜索
    for path in IMAGES.iterdir():
        if path.is_file() and path.stem == stem:
            return path

    return None

# ------------------------------
# 1. 检查配对表和图片
# ------------------------------
if not SCHEDULE.exists():
    raise SystemExit(f"找不到配对表：{SCHEDULE}")

with SCHEDULE.open("r", newline="", encoding="utf-8-sig") as f:
    trials = list(csv.DictReader(f))

log(f"已读取配对表，共{len(trials)}组。")

if len(trials) != 15:
    raise SystemExit(f"配对表应为15组，目前读取到{len(trials)}组。")

required_columns = {"trial", "image_A", "image_B"}
actual_columns = set(trials[0].keys()) if trials else set()
if not required_columns.issubset(actual_columns):
    raise SystemExit(
        "配对表缺少必要列。需要 trial、image_A、image_B；"
        f"实际列名为：{sorted(actual_columns)}"
    )

all_ids = []
for row in trials:
    all_ids.extend([row["image_A"], row["image_B"]])

if len(all_ids) != 30 or len(set(all_ids)) != 30:
    raise SystemExit("配对表检查失败：本次Demo要求30张图片各出现一次。")

image_paths = {}
missing = []
for image_id in sorted(set(all_ids)):
    path = resolve_image_path(image_id)
    if path is None:
        missing.append(str(image_id))
    else:
        image_paths[str(image_id)] = path

if missing:
    raise SystemExit("以下图片编号在 images 文件夹中找不到对应文件：\n" + "\n".join(missing))

log(f"图片检查通过：30张图片均已找到。")
log("图片格式统计：" + ", ".join(sorted({p.suffix.lower() for p in image_paths.values()})))

# ------------------------------
# 2. 中文基本信息
# ------------------------------
info = {
    "受访者编号": "",
    "年龄（周岁）": "",
    "性别": ["男", "女"],
    "是否独自居住": ["是", "否"],
    "社区活动便利程度": [
        "非常方便", "比较方便", "一般", "不太方便", "非常不方便"
    ],
    "在本社区居住年限": [
        "不足1年", "1—5年", "6—10年", "10年以上"
    ],
}

log("准备显示中文基本信息窗口。")
dlg = gui.DlgFromDict(
    dictionary=info,
    title="社区环境照片评价｜基本信息",
    sortKeys=False
)

if not dlg.OK:
    log("用户取消基本信息填写，程序正常结束。")
    raise SystemExit

participant_id = str(info["受访者编号"]).strip()
age_raw = str(info["年龄（周岁）"]).strip()

if not participant_id:
    raise SystemExit("受访者编号不能为空。请由调查员填写唯一编号。")

if not age_raw.isdigit():
    raise SystemExit("年龄请填写整数，例如：68。")

age = int(age_raw)
if age < 1 or age > 120:
    raise SystemExit("请检查年龄填写是否正确（需为1—120之间的整数）。")

gender = str(info["性别"])
living_alone = str(info["是否独自居住"])
activity_convenience = str(info["社区活动便利程度"])
community_residence_duration = str(info["在本社区居住年限"])

safe_participant_id = re.sub(r"[^\w\-]", "_", participant_id)
out_path = RESULTS / f"{safe_participant_id}_{stamp}.csv"

# ------------------------------
# 3. 创建数据文件
# ------------------------------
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
    "timestamp",
]

data_f = out_path.open("w", newline="", encoding="utf-8-sig")
writer = csv.DictWriter(data_f, fieldnames=fields)
writer.writeheader()
data_f.flush()
log(f"CSV已创建：{out_path}")

win = None

def check_escape():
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
        units="pix",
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
        units="pix",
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
        units="pix",
    )
    return {"rect": rect, "text": label_stim, "value": value}

def wait_for_choice(buttons, draw_callback, stage_name="等待选择"):
    log(f"进入交互环节：{stage_name}")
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
                    core.wait(0.12)
                    log(f"完成选择：{stage_name}，结果={b['value']}")
                    return b["value"]

            while mouse.getPressed()[0]:
                core.wait(0.01)

def show_message(message, button_label="继续"):
    log("准备显示实验指导/提示页面。")
    msg = text_stim(message, (0, 65), height=27, wrap=980)
    btn = button(button_label, "continue", (0, -230), width=250, height=78)

    def draw():
        msg.draw()

    return wait_for_choice([btn], draw, "指导语/提示页面")

def get_image_stim(image_id, pos, max_w=410, max_h=300):
    path = image_paths[str(image_id)]
    log(f"加载图片：{image_id} -> {path.name}")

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
        units="pix",
    )

def run_pair(trial, trial_no):
    log(f"开始第{trial_no}/15组配对：{trial['image_A']} vs {trial['image_B']}")
    img_a = get_image_stim(trial["image_A"], (-250, 85))
    img_b = get_image_stim(trial["image_B"], (250, 85))

    header = text_stim(f"第 {trial_no} / 15 组", (0, 325), height=22)
    label_a = text_stim("照片 A", (-250, 260), height=22)
    label_b = text_stim("照片 B", (250, 260), height=22)
    question = text_stim("哪一个社区环境更容易让您感到孤独？", (0, -145), height=27)
    hint = text_stim(
        "请想象自己身处这个环境时可能产生的感受，而不是判断照片中的人是否孤独。",
        (0, -190), height=17, color="#DDDDDD", wrap=1020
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

    return wait_for_choice(buttons, draw, f"第{trial_no}组孤独感成对比较")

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
        title = text_stim(
            f"第 {trial_no} / 15 组｜现在评价照片 {side}",
            (0, 325), height=21
        )
        question = text_stim(
            f"请评价这张照片所呈现环境的：{dim_name}",
            (0, -65), height=26
        )
        hint = text_stim(
            "请从以下五个选项中选择一项。1为左侧描述，5为右侧描述。",
            (0, -112), height=17, color="#DDDDDD", wrap=1040
        )

        buttons = [
            button(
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

    log(f"完成第{trial_no}组照片{side}辅助维度评价。")
    return values

# ------------------------------
# 4. 运行实验并记录诊断信息
# ------------------------------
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

    # 先单独显示一个简单的测试画面，便于定位文字/字体/绘制问题
    test_text = text_stim("实验窗口测试成功\n\n如果您能看到这段文字，请点击继续。", (0, 50), height=30)
    test_button = button("继续", "continue", (0, -180), width=250, height=80)

    def draw_test():
        test_text.draw()

    wait_for_choice([test_button], draw_test, "显示窗口测试")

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
        log(f"第{idx}组数据已写入CSV。")

        if idx in (5, 10):
            show_message(
                f"您已经完成 {idx} 组。\n\n可以稍作休息，准备好后点击继续。",
                button_label="继续",
            )

    show_message(
        "感谢您的参与！\n\n本次评价已经完成，数据已保存。\n"
        "请告诉调查员，过程中是否有看不清、难理解或操作不方便的地方。",
        button_label="结束",
    )
    log("15组实验全部完成。")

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
    # 不调用 core.quit()，避免遮蔽真正的异常。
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

log(f"程序结束。诊断日志位置：{DEBUG_PATH}")
