# -*- coding: utf-8 -*-
"""离线校验正式版资产：图片池、清单、配对表、主脚本文案与基本信息字段。"""
from pathlib import Path
import csv
import sys

BASE = Path(__file__).resolve().parent
IMAGES = BASE.parent / "150-photos"
SCHEDULE = BASE / "pair_schedule.csv"
MANIFEST = BASE / "manifest_study.csv"
MAIN = BASE / "02_run_psychopy_study.py"

errors = []

# 1. 图片池
pool = sorted(p for p in IMAGES.iterdir() if p.suffix.lower() in
              {".jpg", ".jpeg", ".png", ".webp"})
if len(pool) != 150:
    errors.append(f"图片池数量 = {len(pool)}，应为 150")

# 2. 清单
if not MANIFEST.exists():
    errors.append(f"找不到清单：{MANIFEST}")
else:
    with MANIFEST.open(encoding="utf-8-sig") as f:
        manifest = list(csv.DictReader(f))
    if len(manifest) != 150:
        errors.append(f"清单行数 = {len(manifest)}，应为 150")
    ids = [r["image_id"] for r in manifest]
    expected = [f"EXP{i:03d}" for i in range(1, 151)]
    if ids != expected:
        errors.append("清单编号不是 EXP001–EXP150 连续序列")

# 3. 配对表
if not SCHEDULE.exists():
    errors.append(f"找不到配对表：{SCHEDULE}")
else:
    with SCHEDULE.open(encoding="utf-8-sig") as f:
        trials = list(csv.DictReader(f))

    if len(trials) != 15:
        errors.append(f"配对表组数 = {len(trials)}，应为 15")

    ids, pairs = [], set()
    for t in trials:
        a, b = t["image_A"].strip(), t["image_B"].strip()
        ids += [a, b]
        pairs.add(tuple(sorted([a, b])))

    if len(set(ids)) != len(ids):
        errors.append("配对表存在重复图片")
    if len(pairs) != len(trials):
        errors.append("存在重复的无序配对")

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

# 4. 主脚本关键文案与字段
code = MAIN.read_text(encoding="utf-8")
for kw in ["哪一个社区环境更容易让您感到孤独", "非常有活力", "非常冷清",
           "非常友好", "非常不友好", "非常友善", "非常冷漠"]:
    if kw not in code:
        errors.append(f"主脚本缺少文案：{kw}")

# 基本信息应为讨论稿 4 项（不含居住年限）
for kw in ["年龄（周岁）", "是否独自居住", "社区活动便利程度",
           "方便", "一般", "不太方便"]:
    if kw not in code:
        errors.append(f"主脚本缺少基本信息项：{kw}")
if "在本社区居住年限" in code:
    errors.append("主脚本仍保留已废弃的“居住年限”字段")

if errors:
    print("校验未通过：")
    for e in errors:
        print(" -", e)
    sys.exit(1)

print("校验通过：图片池 150 张、清单连续、15 组配对不重复且图片齐全，"
      "主脚本文案与 4 项基本信息字段正确。")
