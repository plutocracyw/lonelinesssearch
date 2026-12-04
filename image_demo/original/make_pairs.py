# -*- coding: utf-8 -*-
"""
成对比较配对表生成器
--------------------
规则（与讨论稿 / PsychoPy demo 说明一致）：
- 每位受试者完成 N 组（demo 默认 15 组）；
- 每组两张不同图片；
- 本 demo 用 30 张图，每张恰好出现一次；
- 无序配对不重复；
- A/B 左右位置随机；
- 固定随机种子，结果可复现。

用法：
    python make_pairs.py                # 读取 images/ 目录，生成 pair_schedule.csv
    python make_pairs.py --n 15         # 指定组数（图片数 = 2*n）
"""
from pathlib import Path
import csv
import argparse
import random

BASE = Path(__file__).resolve().parent
IMAGES = BASE / "images"
SCHEDULE = BASE / "pair_schedule.csv"
SEED = 20261204

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def collect_images():
    files = sorted(p for p in IMAGES.iterdir() if p.suffix.lower() in IMG_EXTS)
    if not files:
        raise SystemExit(f"images 目录为空：{IMAGES}")
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=15, help="配对组数（图片数=2n）")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()

    files = collect_images()
    need = 2 * args.n
    if len(files) < need:
        raise SystemExit(f"图片只有 {len(files)} 张，需要 {need} 张（{args.n} 组）。")

    rng = random.Random(args.seed)
    chosen = files[:need]
    rng.shuffle(chosen)

    rows = []
    used_pairs = set()
    for i in range(args.n):
        a = chosen[2 * i]
        b = chosen[2 * i + 1]
        # 无序去重：同一对不再出现
        pair = tuple(sorted([a.stem, b.stem]))
        if pair in used_pairs:
            continue
        used_pairs.add(pair)
        # A/B 位置随机
        if rng.random() < 0.5:
            a, b = b, a
        rows.append({
            "trial": i + 1,
            "image_A": a.stem,
            "image_B": b.stem,
            "file_A": a.name,
            "file_B": b.name,
        })

    with SCHEDULE.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f, fieldnames=["trial", "image_A", "image_B", "file_A", "file_B"]
        )
        writer.writeheader()
        writer.writerows(rows)

    # 自检
    all_ids = [r["image_A"] for r in rows] + [r["image_B"] for r in rows]
    print(f"组数：{len(rows)}；图片数：{len(all_ids)}；去重后：{len(set(all_ids))}")
    print(f"配对表已生成：{SCHEDULE}")


if __name__ == "__main__":
    main()
