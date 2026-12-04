# -*- coding: utf-8 -*-
"""离线校验 PsychoPy Demo 资产：配对表、图片存在性、ID 去重、主脚本文案齐全。"""
from pathlib import Path
import csv, sys

BASE = Path(__file__).resolve().parent
IMAGES = BASE / "images"
SCHEDULE = BASE / "pair_schedule.csv"
MAIN = BASE / "02_run_psychopy_demo.py"

errors = []

# 1. 读取配对表
if not SCHEDULE.exists():
    sys.exit(f"找不到配对表：{SCHEDULE}")
with SCHEDULE.open(encoding="utf-8-sig") as f:
    trials = list(csv.DictReader(f))

if len(trials) != 15:
    errors.append(f"配对表组数 = {len(trials)}，应为 15")

ids, files, pairs = [], [], set()
for t in trials:
    a, b = t["image_A"].strip(), t["image_B"].strip()
    ids += [a, b]
    files += [t.get("file_A", "").strip(), t.get("file_B", "").strip()]
    pairs.add(tuple(sorted([a, b])))

# 2. 去重与配对不重复
if len(set(ids)) != 30:
    errors.append(f"图片 ID 去重后 = {len(set(ids))}，应为 30")
if len(pairs) != len(trials):
    errors.append("存在重复的无序配对")

# 3. 图片文件存在（优先用 file_A/file_B，否则按 stem 猜扩展名）
exts = (".jpg", ".jpeg", ".png", ".webp")
def resolve(stem, fname):
    if fname and (IMAGES / fname).exists():
        return IMAGES / fname
    for ext in exts:
        p = IMAGES / f"{stem}{ext}"
        if p.exists():
            return p
    return None

for t in trials:
    for stem, fname in ((t["image_A"], t.get("file_A", "")),
                        (t["image_B"], t.get("file_B", ""))):
        if resolve(stem.strip(), fname.strip()) is None:
            errors.append(f"图片缺失：{stem}")

# 4. 主脚本关键文案检查
code = MAIN.read_text(encoding="utf-8")
for kw in ["哪一个环境更容易让您感到孤独", "非常有活力", "非常冷清",
           "非常友好", "非常不友好", "非常友善", "非常冷漠"]:
    if kw not in code:
        errors.append(f"主脚本缺少文案：{kw}")

if errors:
    print("校验未通过：")
    for e in errors:
        print(" -", e)
    sys.exit(1)

print("校验通过：15 组配对、30 张图片均存在且无重复，配对不重复，主脚本文案齐全。")
