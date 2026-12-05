# -*- coding: utf-8 -*-
"""
正式版成对比较配对表生成器（统一 150 张图片池）
--------------------------------------------------
规则（与讨论稿一致）：
- 每位受试者完成 N 组（默认 15 组），每组两张不同图片；
- 从统一图片池 `images/` 中随机抽 2N 张，组内每张恰好出现一次；
- 无序配对不重复；A/B 左右位置随机；
- 固定随机种子，结果可复现；换受试者可用 `--participant` 派生不同种子。

用法：
    python make_pairs_study.py                      # 默认 15 组，种子 20261205
    python make_pairs_study.py --n 15 --seed 20261205
    python make_pairs_study.py --participant 007    # 按受试者编号派生种子
"""
from pathlib import Path
import csv
import argparse
import random

BASE = Path(__file__).resolve().parent
IMAGES = BASE.parent / "150-photos"
SCHEDULE = BASE / "pair_schedule.csv"
SEED = 20261205

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def collect_images():
    files = sorted(p for p in IMAGES.iterdir() if p.suffix.lower() in IMG_EXTS)
    if not files:
        raise SystemExit(f"images 目录为空：{IMAGES}")
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=15, help="配对组数（单人图片数=2n）")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--participant", type=str, default="",
                    help="受试者编号；提供后在基础种子上派生，便于多人不同抽样")
    args = ap.parse_args()

    files = collect_images()
    need = 2 * args.n
    if len(files) < need:
        raise SystemExit(f"图片只有 {len(files)} 张，需要 {need} 张（{args.n} 组）。")

    seed = args.seed
    if args.participant:
        seed = (args.seed + hash(args.participant.strip()) % 100000) & 0x7FFFFFFF
    rng = random.Random(seed)

    chosen = files[:]
    rng.shuffle(chosen)
    chosen = chosen[:need]

    rows = []
    used_pairs = set()
    i = 0
    while len(rows) < args.n and i + 1 < len(chosen):
        a, b = chosen[i], chosen[i + 1]
        i += 2
        pair = tuple(sorted([a.stem, b.stem]))
        if pair in used_pairs:
            continue
        used_pairs.add(pair)
        if rng.random() < 0.5:
            a, b = b, a
        rows.append({
            "trial": len(rows) + 1,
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

    all_ids = [r["image_A"] for r in rows] + [r["image_B"] for r in rows]
    print(f"种子：{seed}；组数：{len(rows)}；图片数：{len(all_ids)}；去重后：{len(set(all_ids))}")
    print(f"图片池总数：{len(files)}；配对表：{SCHEDULE}")


if __name__ == "__main__":
    main()
