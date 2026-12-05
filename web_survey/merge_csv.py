# -*- coding: utf-8 -*-
"""
汇总回收的多份问卷 CSV。

用法：
    python merge_csv.py                      # 合并本目录 results/ 下所有 CSV
    python merge_csv.py --src 某文件夹        # 指定存放各份 CSV 的文件夹
    python merge_csv.py --out 总表.csv       # 指定输出文件

输入：每名受访者一份 CSV（网页问卷结束页导出，字段与 PsychoPy 版一致）。
输出：合并后的总表 CSV（UTF-8 BOM，Excel 可直接打开）；同一受访者同一试次重复时保留先出现的一条。
"""

import argparse
import csv
from pathlib import Path

FIELDS = [
    "participant_id", "age", "gender", "living_alone",
    "activity_convenience",
    "trial", "image_A", "image_B", "choice_more_lonely",
    "A_vitality_coldness", "A_social_friendliness", "A_atmosphere_warmth",
    "B_vitality_coldness", "B_social_friendliness", "B_atmosphere_warmth",
    "timestamp",
]


def main():
    ap = argparse.ArgumentParser(description="合并多份问卷 CSV 为总表")
    ap.add_argument("--src", type=Path, default=None, help="存放各份 CSV 的文件夹，默认为本脚本目录 results/")
    ap.add_argument("--out", type=Path, default=None, help="输出总表路径，默认为 results/merged_results.csv")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    src = args.src or here / "results"
    out = args.out or here / "results" / "merged_results.csv"

    if not src.exists():
        raise SystemExit(f"文件夹不存在：{src}")

    csv_files = sorted(p for p in src.glob("*.csv") if p.name != out.name)
    if not csv_files:
        raise SystemExit(f"在 {src} 下没有找到 CSV 文件。")

    seen = set()
    rows = []
    skipped = []

    for f in csv_files:
        with f.open("r", newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                key = (row.get("participant_id", "").strip(), row.get("trial", "").strip())
                if key in seen:
                    skipped.append((f.name, key))
                    continue
                seen.add(key)
                rows.append({k: row.get(k, "") for k in FIELDS})

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"已合并 {len(csv_files)} 份 CSV，共 {len(rows)} 条记录 -> {out}")
    if skipped:
        print(f"跳过重复记录 {len(skipped)} 条（同受访者同试次）。")


if __name__ == "__main__":
    main()
