# -*- coding: utf-8 -*-
"""
正式版图片预处理
================
读取 `paring images/30-1 … 30-5` 下的 150 张原图，完成：
1. 统一规范编号 EXP001 … EXP150（按套、按文件名排序）；
2. 压缩到统一显示尺寸（长边 <= MAX_SIDE，JPEG 质量 JPG_QUALITY），降低纹理内存与加载耗时；
3. 生成溯源清单 manifest_study.csv（编号、来源套、原文件名、原路径、原图哈希、原始/压缩分辨率、体积）。

不覆盖原图；原图保留在 `paring images/`。

用法：
    python prepare_images.py            # 压缩并写出清单
    python prepare_images.py --dry-run  # 只统计，不写压缩图
"""
from pathlib import Path
from hashlib import sha256
from PIL import Image
import csv
import argparse
import collections

BASE = Path(__file__).resolve().parent
SOURCE = BASE.parent / "paring images"
OUT_IMAGES = BASE.parent / "150-photos"
MANIFEST = BASE / "manifest_study.csv"

MAX_SIDE = 1000          # 压缩后长边像素
JPG_QUALITY = 85         # JPEG 质量
IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".JPG", ".JPEG"}


def sha256_file(p: Path) -> str:
    return sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只统计，不写压缩图")
    args = ap.parse_args()

    sets = sorted(d for d in SOURCE.iterdir() if d.is_dir())
    if not sets:
        raise SystemExit(f"找不到图片套目录：{SOURCE}")

    rows = []
    orig_total = 0
    final_total = 0
    counter = 0

    for set_dir in sets:
        files = sorted(
            p for p in set_dir.iterdir()
            if p.is_file() and p.suffix.lower() in IMG_EXTS
        )
        for src in files:
            counter += 1
            image_id = f"EXP{counter:03d}"
            h = sha256_file(src)
            orig_kb = round(src.stat().st_size / 1024, 1)
            orig_total += src.stat().st_size

            with Image.open(src) as im:
                im = im.convert("RGB")
                ow, oh = im.size
                im.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
                fw, fh = im.size
                final_name = f"{image_id}.jpg"
                final_path = OUT_IMAGES / final_name

                if not args.dry_run:
                    OUT_IMAGES.mkdir(parents=True, exist_ok=True)
                    im.save(final_path, "JPEG", quality=JPG_QUALITY, optimize=True)
                    final_kb = round(final_path.stat().st_size / 1024, 1)
                    final_total += final_path.stat().st_size
                else:
                    final_kb = ""

            rows.append({
                "set": set_dir.name,
                "image_id": image_id,
                "original_filename": src.name,
                "original_path": str(src.relative_to(BASE.parent)),
                "sha256": h,
                "orig_width": ow,
                "orig_height": oh,
                "final_filename": final_name,
                "final_width": fw,
                "final_height": fh,
                "orig_size_kb": orig_kb,
                "final_size_kb": final_kb,
            })

    if not args.dry_run:
        with MANIFEST.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    # 汇总
    print(f"套数：{len(sets)}；图片总数：{len(rows)}")
    print(f"原图总体积：{round(orig_total/1024/1024, 1)} MB")
    if not args.dry_run:
        print(f"压缩后总体积：{round(final_total/1024/1024, 1)} MB")
        print(f"清单已写出：{MANIFEST}")

    # 每套数量核对
    per_set = collections.Counter(r["set"] for r in rows)
    for k, v in sorted(per_set.items()):
        print(f"  {k}: {v} 张")

    # 竖图/横图统计
    portrait = sum(1 for r in rows if r["orig_height"] > r["orig_width"])
    print(f"原图竖图：{portrait} 张；横图：{len(rows) - portrait} 张")


if __name__ == "__main__":
    main()
