# -*- coding: utf-8 -*-
"""
分层配平成对比较配对表生成器（7 个维度独立均衡曝光）
------------------------------------------------------
目标：图片池（`150-photos/` 内全部 jpg）在每个维度（孤独感 + 6 个积极维度）下被问到的次数尽量一致，
默认每张每维度曝光 27 次（落在 25–30 区间），保证孤独感维度也覆盖到每一张图。

规则：
- 每个维度单独建配对池；贪心选取当前曝光次数最少的两张图配对，避免同一无序对重复；
- 左右 A/B 位置随机；固定种子可复现；
- 全部组按每 40 组一位受访者切分，写出 participant 与 trial 字段。

用法：
    python make_pairs_balanced.py                     # 每张每维度 27 次曝光
    python make_pairs_balanced.py --target 25
    python make_pairs_balanced.py --seed 20261206
"""
from pathlib import Path
import csv
import argparse
import math
import random
from collections import Counter

BASE = Path(__file__).resolve().parent
IMAGES = BASE.parent / "150-photos"
OUT = BASE / "pair_schedule_balanced.csv"
SEED = 20261206
IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

# 与网页问卷 web_survey/index.html 的 DIMENSIONS 保持一致
DIMENSIONS = [
    ("loneliness", "孤独感"),
    ("safety", "感知安全感"),
    ("friendliness", "氛围友善感"),
    ("richness", "视觉丰富感"),
    ("vitality", "场景活力感"),
    ("comfort", "停留舒适感"),
    ("sociability", "感知社交友好性"),
]

TRIALS_PER_PERSON = 40


def collect_images():
    files = sorted(p for p in IMAGES.iterdir() if p.suffix.lower() in IMG_EXTS)
    if not files:
        raise SystemExit(f"图片目录为空：{IMAGES}")
    return files


def build_dimension(photos, target, rng):
    """在单个维度内做最少曝光贪心配平，返回 (rows, count)。"""
    count = {p.stem: 0 for p in photos}
    name = {p.stem: p.name for p in photos}
    used_pairs = set()
    rows = []

    while True:
        pool = [p for p in photos if count[p.stem] < target]
        if len(pool) < 2:
            break
        # 曝光少的优先；候选前 20 张内随机搭配，避免同对反复出现
        pool.sort(key=lambda p: (count[p.stem], rng.random()))
        cand = pool[:20]
        rng.shuffle(cand)
        found = None
        for i in range(len(cand)):
            for j in range(i + 1, len(cand)):
                key = tuple(sorted((cand[i].stem, cand[j].stem)))
                if key not in used_pairs:
                    found = (cand[i], cand[j])
                    break
            if found:
                break
        if not found:
            break

        a, b = found
        used_pairs.add(tuple(sorted((a.stem, b.stem))))
        count[a.stem] += 1
        count[b.stem] += 1
        if rng.random() < 0.5:
            a, b = b, a
        rows.append({
            "image_A": a.stem, "image_B": b.stem,
            "file_A": name[a.stem], "file_B": name[b.stem],
        })
    return rows, count


def pack_into_segments(rows, trials_per, rng):
    """把配平好的组装入各受访者段：段内图片不重复，同维度尽量分散。"""
    n = math.ceil(len(rows) / trials_per)
    segs = [{"rows": [], "used": set(), "dims": Counter()} for _ in range(n)]
    rng.shuffle(rows)
    for r in rows:
        a, b = r["image_A"], r["image_B"]
        cand = [s for s in segs if len(s["rows"]) < trials_per
                and a not in s["used"] and b not in s["used"]]
        if not cand:  # 兜底：仅剩存在图片冲突的未满段
            cand = [s for s in segs if len(s["rows"]) < trials_per]
        cand.sort(key=lambda s: (s["dims"][r["dimension"]], len(s["used"])))
        s = cand[0]
        s["rows"].append(r)
        s["used"].update((a, b))
        s["dims"][r["dimension"]] += 1
    out = []
    for pi, s in enumerate(segs, 1):
        rng.shuffle(s["rows"])
        for ti, r in enumerate(s["rows"], 1):
            r["participant"] = f"P{pi:03d}"
            r["trial"] = ti
            out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=27,
                    help="每张图在每个维度的目标曝光次数（25–30）")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()

    photos = collect_images()
    rng = random.Random(args.seed)

    all_rows = []
    summary = []
    for dim_key, dim_label in DIMENSIONS:
        rows, count = build_dimension(photos, args.target, rng)
        exposures = list(count.values())
        summary.append({
            "dimension": dim_key,
            "label": dim_label,
            "pairs": len(rows),
            "min": min(exposures),
            "max": max(exposures),
            "mean": sum(exposures) / len(exposures),
        })
        for r in rows:
            r["dimension"] = dim_key
            r["dimension_label"] = dim_label
            all_rows.append(r)

    # 装箱到各受访者段：段内 80 张图互不重复，同维度在段内尽量分散
    packed = pack_into_segments(all_rows, TRIALS_PER_PERSON, rng)
    total = len(packed)
    people = math.ceil(total / TRIALS_PER_PERSON)

    fields = ["participant", "trial", "dimension", "dimension_label",
              "image_A", "image_B"]
    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(packed)

    print(f"图片池：{len(photos)} 张；目标曝光/图/维度：{args.target}")
    for s in summary:
        print(f"  {s['label']:<8} 组数 {s['pairs']:>5}；每图曝光 min={s['min']} "
              f"max={s['max']} mean={s['mean']:.2f}")
    print(f"总组数：{total}；按每人 {TRIALS_PER_PERSON} 组估算需受访者：{people} 人")
    print(f"配对表：{OUT}")


if __name__ == "__main__":
    main()
