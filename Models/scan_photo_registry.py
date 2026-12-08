# -*- coding: utf-8 -*-
"""
只读扫描本地调研照片，生成 photo_registry.csv（社区归属 + 建议规范命名），
不复制、不改名、不删除任何原图。真实分割时可据此把照片归档进交接包 Data/photos。

输出 Data/photo_registry.csv:
    community, community_seq, photo_id, original_relpath, original_file, suggested_name
用法：
    python scan_photo_registry.py                 # 只生成登记表
    python scan_photo_registry.py --copy          # 额外复制到交接包 Data/photos（规范名）
"""
from __future__ import annotations
import argparse
import re
import shutil
from pathlib import Path
import pandas as pd
from common import DATA_DIR, log, write_csv

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
BAD = re.compile(r'[<>:"/\\|?*]')


def safe(name: str) -> str:
    return BAD.sub("_", name).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        Path(__file__).resolve().parent.parent / "调研照片" / "调研照片"))
    ap.add_argument("--copy", action="store_true")
    args = ap.parse_args()
    root = Path(args.root)
    if not root.exists():
        log(f"照片目录不存在: {root}")
        return 1

    rows, counters = [], {}
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        community = safe(folder.name)
        imgs = sorted(p for p in folder.iterdir()
                      if p.is_file() and p.suffix.lower() in IMG_EXTS)
        for i, p in enumerate(imgs, 1):
            counters[community] = counters.get(community, 0) + 1
            seq = counters[community]
            suggested = f"{community}_{seq:03d}{p.suffix.lower()}"
            rows.append({
                "community": community,
                "community_seq": seq,
                "photo_id": f"{community}_{seq:03d}",
                "original_relpath": str(p.relative_to(root)),
                "original_file": p.name,
                "suggested_name": suggested,
            })
    df = pd.DataFrame(rows)
    write_csv(df, DATA_DIR / "photo_registry.csv")
    log(f"共登记 {len(df)} 张，{df.community.nunique()} 个社区。")
    log("photo_id 即建议主键；分割脚本以文件名去扩展名作为 photo_id，二者需一致。")

    if args.copy:
        target = Path(__file__).resolve().parent.parent / "语义分割" / "Data" / "photos"
        target.mkdir(parents=True, exist_ok=True)
        for r in rows:
            src = root / r["original_relpath"]
            dst = target / r["suggested_name"]
            if not dst.exists():
                shutil.copy2(src, dst)
        log(f"已复制规范命名照片到 {target}（先删其中 sample_*.jpg）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
