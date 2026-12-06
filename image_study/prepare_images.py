# -*- coding: utf-8 -*-
"""
正式版图片预处理
================
读取解压后的原图平铺目录，完成：
1. 按内容哈希去重（剔除逐字节相同的副本）；
2. 统一规范编号 EXP001 … EXP###（按原文件名排序）；
3. 压缩到统一显示尺寸（长边 <= MAX_SIDE，JPEG 质量 JPG_QUALITY），转存为 jpg；
4. 生成溯源清单 manifest_study.csv（编号、原文件名、哈希、原始/压缩分辨率、体积）。

用法：
    python prepare_images.py --source "../_zip_extract/150-pictures" --out "../150-photos"
    python prepare_images.py --dry-run            # 只统计，不写压缩图
"""
from pathlib import Path
from hashlib import sha256
from PIL import Image
import csv
import argparse
import collections

BASE = Path(__file__).resolve().parent
DEFAULT_SOURCE = BASE.parent / "_zip_extract" / "150-pictures"
DEFAULT_OUT = BASE.parent / "150-photos"
MANIFEST = BASE / "manifest_study.csv"

MAX_SIDE = 1000          # 压缩后长边像素
JPG_QUALITY = 85         # JPEG 质量
IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def sha256_file(p: Path) -> str:
    return sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="原图目录")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="压缩图输出目录")
    ap.add_argument("--dry-run", action="store_true", help="只统计，不写压缩图")
    args = ap.parse_args()

    if not args.source.is_dir():
        raise SystemExit(f"找不到原图目录：{args.source}")

    files = sorted(p for p in args.source.iterdir()
                   if p.is_file() and p.suffix.lower() in IMG_EXTS)

    # 按内容哈希去重，保留排序后首次出现的一张
    seen = {}
    unique = []
    dup = []
    for src in files:
        h = sha256_file(src)
        if h in seen:
            dup.append((src.name, seen[h]))
        else:
            seen[h] = src.name
            unique.append(src)

    rows = []
    orig_total = 0
    final_total = 0
    counter = 0

    if not args.dry_run:
        args.out.mkdir(parents=True, exist_ok=True)

    for src in unique:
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
            final_path = args.out / final_name

            if not args.dry_run:
                im.save(final_path, "JPEG", quality=JPG_QUALITY, optimize=True)
                final_kb = round(final_path.stat().st_size / 1024, 1)
                final_total += final_path.stat().st_size
            else:
                final_kb = ""

        rows.append({
            "set": "zip",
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

    print(f"原始文件：{len(files)}；去重后：{len(unique)}；剔除副本：{len(dup)}")
    print(f"原图总体积：{round(orig_total/1024/1024, 1)} MB")
    if not args.dry_run:
        print(f"压缩后总体积：{round(final_total/1024/1024, 1)} MB")
        print(f"输出目录：{args.out}")
        print(f"清单已写出：{MANIFEST}")
    for name, kept in dup:
        print(f"  副本剔除：{name}  ← 保留 {kept}")

    portrait = sum(1 for r in rows if r["orig_height"] > r["orig_width"])
    print(f"竖图：{portrait} 张；横图：{len(rows) - portrait} 张")


if __name__ == "__main__":
    main()
