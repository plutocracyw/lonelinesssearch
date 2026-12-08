# -*- coding: utf-8 -*-
"""
从本地 891 张登记照片中按社区抽取小样，规范命名后复制进分割包 Data/photos。
只复制、不改原图；旧的公开样例 sample_*.jpg 移入备份子目录避免混入。
用法: python prepare_sample_photos.py [--n-per-community 1]
"""
from __future__ import annotations
import argparse, shutil
from pathlib import Path
import pandas as pd
from common import DATA_DIR, log

ROOT = Path(r"D:\git\乱七八糟\大创\调研照片\调研照片")
SEG_PHOTOS = Path(r"D:\git\乱七八糟\大创\语义分割\Data\photos")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-per-community", type=int, default=1)
    ap.add_argument("--all", action="store_true", help="复制全部照片（全量分割用）")
    args = ap.parse_args()

    reg = pd.read_csv(DATA_DIR / "photo_registry.csv", encoding="utf-8-sig")
    if args.all:
        picked = reg
    else:
        picked = (reg.groupby("community", group_keys=False)
                  .head(args.n_per_community))

    SEG_PHOTOS.mkdir(parents=True, exist_ok=True)
    backup = SEG_PHOTOS / "_original_sample"
    backup.mkdir(exist_ok=True)
    # 挪走旧公开样例
    for f in SEG_PHOTOS.glob("sample_*.jpg"):
        shutil.move(str(f), str(backup / f.name))

    n = 0
    for _, r in picked.iterrows():
        src = ROOT / r["original_relpath"]
        if not src.exists():
            continue
        dst = SEG_PHOTOS / r["suggested_name"]
        shutil.copy2(src, dst)
        n += 1
    log(f"已抽取 {n} 张小样到 {SEG_PHOTOS}（每社区 {args.n_per_community} 张）。")
    log("注意：这些小样用于跑通分割链路；正式建模前需按全部目标照片重新跑分割。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
