# -*- coding: utf-8 -*-
"""
社区场景照片 -> 语义分割 -> 视觉环境特征提取（大创 Demo）

开源依赖：
  模型   nvidia/segformer-b0-finetuned-ade-512-512  (SegFormer-B0 / ADE20K 150 类, Apache-2.0 相关许可见模型卡)
  框架   HuggingFace transformers (https://github.com/huggingface/transformers)
  原论文 SegFormer, NeurIPS 2021 (https://github.com/NVlabs/SegFormer)

产出（默认写到 ../Outputs）：
  features.csv            每张照片的环境感知指标（主键 photo_id，可直接与问卷表 join）
  class_ratio_long.csv    每张照片 150 类像素占比明细（长表）
  overlays/*_overlay.png  原图 + 类别着色叠加图（汇报展示用）
  overlays/*_mask.png     纯类别着色图
  overlays/legend.png     颜色图例

用法：
  python run_segmentation.py
  python run_segmentation.py --input ..\\Data\\photos --out ..\\Outputs
  python run_segmentation.py --model nvidia/segformer-b1-finetuned-ade-512-512
  python run_segmentation.py --no-overlay
"""

import argparse
import csv
import math
import os
import sys
import time
import warnings
from pathlib import Path

# 国内默认走镜像；如需直连，运行前设置 HF_ENDPOINT=https://huggingface.co
if not os.environ.get("HF_ENDPOINT"):
    os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
# 镜像不提供 xet 加速协议，关掉以免出现无谓告警 / 下载回退
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
# transformers 4.57 载入旧版 SegFormer processor 时会提示两个废弃参数，与结果无关
warnings.filterwarnings(
    "ignore", message="The following named arguments are not valid", category=UserWarning
)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 用错解释器时给出可操作的提示，而不是抛一串 traceback
import importlib.util
_missing = [m for m in ("numpy", "torch", "PIL", "transformers")
            if importlib.util.find_spec(m) is None]
if _missing:
    print("=" * 68)
    print(f"依赖缺失：{', '.join(_missing)}")
    print(f"当前解释器：{sys.executable}")
    print("这个脚本需要 torch / transformers / pillow / numpy。请改用以下任一方式：")
    print("  1) 先双击 第一次运行_装环境.bat 装依赖，再双击 运行分割.bat（推荐，零命令）")
    print("  2) .\\.venv\\Scripts\\python.exe Codes\\run_segmentation.py")
    print("  3) 给当前解释器补装：先 pip install torch --index-url https://download.pytorch.org/whl/cpu，")
    print("     再 pip install -r Codes\\requirements.txt（详见 README_给王.md 第 2 节）")
    print("=" * 68)
    raise SystemExit(2)

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw, ImageFont

DEFAULT_MODEL = "nvidia/segformer-b0-finetuned-ade-512-512"
MAX_SIDE = 1024          # CPU 推理前先把长边压到 1024，占比统计不受影响
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}

# ---------------------------------------------------------------------------
# ADE20K 150 类 -> 研究用大类（"类别合并规则"，论文方法部分可直接引用）
# 说明：用类别名称而非数字 id 映射，换模型/换数据集时只需改这里。
# ---------------------------------------------------------------------------
GROUPS = {
    "greenery": ["tree", "grass", "plant", "flower", "palm", "field"],
    "sky": ["sky"],
    "built": ["wall", "building", "house", "skyscraper", "hovel", "tower",
              "windowpane", "door", "screen door", "fence", "railing", "column",
              "bridge", "ceiling", "canopy", "awning", "booth", "grandstand", "pier"],
    "ground": ["road", "sidewalk", "path", "stairs", "stairway", "step", "runway",
               "dirt track", "floor", "earth", "sand", "land", "rock", "escalator"],
    "water": ["water", "sea", "river", "lake", "waterfall", "swimming pool", "fountain"],
    "seating": ["bench", "seat", "chair", "stool", "armchair", "sofa",
                "swivel chair", "ottoman"],
    "person": ["person", "animal", "apparel"],
    "vehicle": ["car", "bus", "truck", "van", "boat", "ship", "airplane",
                "minibike", "bicycle", "tank"],
    "facility": ["streetlight", "traffic light", "signboard", "pole", "bannister",
                 "ashcan", "clock", "flag", "sculpture", "plaything", "light",
                 "lamp", "poster", "bulletin board", "trade name", "tent"],
    "nature_other": ["mountain", "hill"],
}

# 大类色板（RGB），叠加图与图例共用
COLORS = {
    "greenery":     (34, 160, 70),
    "sky":          (90, 170, 240),
    "built":        (205, 105, 80),
    "ground":       (150, 145, 140),
    "water":        (45, 115, 210),
    "seating":      (240, 180, 40),
    "person":       (225, 60, 140),
    "vehicle":      (110, 70, 190),
    "facility":     (250, 225, 90),
    "nature_other": (110, 175, 120),
    "other":        (60, 60, 60),
}

CN_NAME = {
    "greenery": "绿化植被", "sky": "天空", "built": "建筑与硬质界面",
    "ground": "道路与步行空间", "water": "水体", "seating": "座椅休憩设施",
    "person": "人", "vehicle": "车辆", "facility": "街道设施",
    "nature_other": "其他自然要素", "other": "未归类/疑似误判",
}

FEATURE_FIELDS = ["GVI", "SVI", "BVI", "ROAD", "WATER", "SEAT", "PERSON",
                  "VEHICLE", "FACILITY", "NATURE_OTHER", "OTHER", "ENTROPY"]


def build_label_maps(id2label):
    """返回 class_id -> group 的映射，以及每类的规范化名称。"""
    name2group = {}
    for group, names in GROUPS.items():
        for name in names:
            name2group[name] = group
    labels = {}
    cid2group = {}
    for k, v in id2label.items():
        cid = int(k)
        name = str(v).strip()
        labels[cid] = name
        cid2group[cid] = name2group.get(name, "other")
    return labels, cid2group


def load_model_and_processor(model_id):
    from transformers import AutoModelForSemanticSegmentation

    print(f"[1/3] 载入模型 {model_id} （首次运行需下载权重，约 15 MB）...")
    model = AutoModelForSemanticSegmentation.from_pretrained(model_id)
    model.eval()

    processor = None
    try:  # 优先用 slow processor，避免 transformers 新版 fast processor 依赖 torchvision
        from transformers import SegformerImageProcessor
        processor = SegformerImageProcessor.from_pretrained(model_id)
    except Exception:
        try:
            from transformers import AutoImageProcessor
            processor = AutoImageProcessor.from_pretrained(model_id, use_fast=False)
        except Exception as e:
            print(f"      processor 不可用，改用内置手工预处理（{type(e).__name__}）")

    id2label = {int(k): v for k, v in model.config.id2label.items()}
    return model, processor, id2label


def manual_preprocess(img):
    """无 processor 时的兜底：与 SegFormer 官方 ADE20K 预处理一致。"""
    arr = np.asarray(img.resize((512, 512), Image.BICUBIC), dtype=np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    arr = (arr - mean) / std
    return torch.from_numpy(arr.transpose(2, 0, 1).copy()).unsqueeze(0)


@torch.inference_mode()
def segment(model, processor, img):
    h, w = img.height, img.width
    if processor is None:
        logits = model(pixel_values=manual_preprocess(img)).logits
        up = F.interpolate(logits, size=(h, w), mode="bilinear", align_corners=False)
        seg = up.argmax(dim=1)[0].cpu().numpy()
    else:
        inputs = processor(images=img, return_tensors="pt")
        outputs = model(**inputs)
        seg = processor.post_process_semantic_segmentation(
            outputs, target_sizes=[(h, w)]
        )[0].cpu().numpy()
    return np.asarray(seg, dtype=np.int32)


def shrink(img):
    """保持比例缩小长边，降低 CPU 耗时；像素占比不受缩放影响。"""
    if max(img.size) <= MAX_SIDE:
        return img
    scale = MAX_SIDE / max(img.size)
    return img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)


def make_visuals(img, seg, cid2group, out_dir, photo_id, overlay=True):
    group_ids = list(GROUPS.keys())
    palette = np.zeros((256, 3), dtype=np.uint8)
    lut = np.zeros(256, dtype=np.uint8)  # 0..n 组内编号，255 留给 other
    for i, g in enumerate(group_ids):
        palette[i] = COLORS[g]
    for cid, g in cid2group.items():
        lut[cid] = group_ids.index(g) if g in group_ids else 255
    palette[255] = COLORS["other"]

    idx = lut[np.clip(seg, 0, 255)]
    mask_rgb = palette[idx]
    mask_path = out_dir / f"{photo_id}_mask.png"
    Image.fromarray(mask_rgb).save(mask_path)

    if overlay:
        base = np.asarray(img, dtype=np.float32)
        blend = (base * 0.55 + mask_rgb.astype(np.float32) * 0.45).clip(0, 255).astype(np.uint8)
        Image.fromarray(blend).save(out_dir / f"{photo_id}_overlay.png")
    return mask_path


def _cn_font(size):
    """Windows 中文字体；找不到就返回 None，图例自动退化为纯英文。"""
    for path in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf",
                 r"C:\Windows\Fonts\simsun.ttc"):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return None


def write_legend(out_dir):
    rows = list(GROUPS.keys()) + ["other"]
    w, h, pad, box = 460, 30 * len(rows) + 20, 12, 20
    font = _cn_font(14)
    canvas = Image.new("RGB", (w, h), (250, 250, 250))
    d = ImageDraw.Draw(canvas)
    for i, g in enumerate(rows):
        y = 10 + i * 30
        d.rectangle([pad, y + 4, pad + box, y + 4 + box], fill=COLORS[g],
                    outline=(180, 180, 180))
        label = f"{g}  {CN_NAME[g]}" if font else g
        d.text((pad + box + 12, y + 7), label, fill=(30, 30, 30), font=font)
    canvas.save(out_dir / "legend.png")


def main():
    parser = argparse.ArgumentParser(description="社区场景照片语义分割与特征提取")
    here = Path(__file__).resolve().parent
    parser.add_argument("--input", default=str(here.parent / "Data" / "photos"))
    parser.add_argument("--out", default=str(here.parent / "Outputs"))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--no-overlay", action="store_true")
    args = parser.parse_args()

    in_dir, out_dir = Path(args.input), Path(args.out)
    overlay_dir = out_dir / "overlays"
    out_dir.mkdir(parents=True, exist_ok=True)
    if not args.no_overlay:
        overlay_dir.mkdir(parents=True, exist_ok=True)

    photos = sorted(p for p in in_dir.iterdir()
                    if p.is_file() and p.suffix.lower() in IMG_EXTS)
    if not photos:
        print(f"没有找到照片：{in_dir}\n请把社区照片放进该目录后重跑。")
        return 1

    torch.set_num_threads(min(8, os.cpu_count() or 4))
    model, processor, id2label = load_model_and_processor(args.model)
    labels, cid2group = build_label_maps(id2label)
    n_classes = len(id2label)
    print(f"[2/3] 共 {len(photos)} 张照片，{n_classes} 个语义类别，CPU 推理中...")

    feature_rows, long_rows = [], []
    for i, p in enumerate(photos, 1):
        photo_id = p.stem
        try:
            with Image.open(p) as im:
                img = shrink(im.convert("RGB"))
                seg = segment(model, processor, img)
        except Exception as e:
            print(f"  ! 跳过 {p.name}: {type(e).__name__}: {e}")
            continue

        counts = np.bincount(seg.ravel(), minlength=n_classes).astype(np.float64)
        total = counts.sum()
        ratios = counts / total

        group_ratio = {g: 0.0 for g in GROUPS}
        group_ratio["other"] = 0.0
        for cid, r in enumerate(ratios):
            if r > 0:
                group_ratio[cid2group.get(cid, "other")] += float(r)

        pvals = np.array([v for v in group_ratio.values() if v > 0])
        entropy = float(-(pvals * np.log(pvals)).sum() / math.log(len(group_ratio)))

        row = {
            "photo_id": photo_id,
            "file": p.name,
            "width": img.width,
            "height": img.height,
            "model": args.model,
            "GVI": round(group_ratio["greenery"], 6),           # 绿视率
            "SVI": round(group_ratio["sky"], 6),                # 天空可视指数
            "BVI": round(group_ratio["built"], 6),              # 建筑/硬质界面占比
            "ROAD": round(group_ratio["ground"], 6),            # 道路与步行空间占比
            "WATER": round(group_ratio["water"], 6),            # 蓝视率
            "SEAT": round(group_ratio["seating"], 6),           # 座椅休憩设施占比
            "PERSON": round(group_ratio["person"], 6),
            "VEHICLE": round(group_ratio["vehicle"], 6),
            "FACILITY": round(group_ratio["facility"], 6),
            "NATURE_OTHER": round(group_ratio["nature_other"], 6),
            "OTHER": round(group_ratio["other"], 6),            # 偏高=>疑似室内照/误判
            "ENTROPY": round(entropy, 6),                       # 视觉复杂度(0~1)
        }
        feature_rows.append(row)

        for cid, r in enumerate(ratios):
            if r > 0:
                long_rows.append({
                    "photo_id": photo_id,
                    "class_id": cid,
                    "class_name": labels.get(cid, ""),
                    "group": cid2group.get(cid, "other"),
                    "pixel_count": int(counts[cid]),
                    "ratio": round(float(r), 8),
                })

        if not args.no_overlay:
            make_visuals(img, seg, cid2group, overlay_dir, photo_id, overlay=True)
            if i == 1:
                write_legend(overlay_dir)

        print(f"  [{i}/{len(photos)}] {p.name}: GVI={row['GVI']:.3f} "
              f"SVI={row['SVI']:.3f} BVI={row['BVI']:.3f} "
              f"SEAT={row['SEAT']:.3f} OTHER={row['OTHER']:.3f}")

    # utf-8-sig：Excel 直接双击打开不乱码
    # 若结果文件正在 Excel / 编辑器里打开，Windows 会锁文件，此时改写带时间戳的副本
    def dump(path, rows, fields):
        def _write(target):
            with open(target, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                w.writerows(rows)
        try:
            _write(path)
            return path
        except PermissionError:
            alt = path.with_name(f"{path.stem}_{time.strftime('%Y%m%d_%H%M%S')}.csv")
            _write(alt)
            print(f"  [!] {path.name} 被别的程序占用（多半在 Excel/编辑器里开着），"
                  f"已改写到 {alt.name}")
            print(f"      关掉那个文件后重跑，就能正常写回 {path.name}。")
            return alt

    feat_path = dump(out_dir / "features.csv", feature_rows,
                     ["photo_id", "file", "width", "height", "model"] + FEATURE_FIELDS)
    dump(out_dir / "class_ratio_long.csv", long_rows,
         ["photo_id", "class_id", "class_name", "group", "pixel_count", "ratio"])

    print(f"[3/3] 完成，共 {len(feature_rows)} 张 -> {out_dir}")
    print(f"  {feat_path.name}      环境感知指标（与问卷表按 photo_id 合并）")
    print("  class_ratio_long.csv  150 类逐类像素占比明细")
    if not args.no_overlay:
        print("  overlays/             着色图 + 图例（汇报展示用）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
