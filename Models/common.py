# -*- coding: utf-8 -*-
"""
公共工具：路径、口径常量、IO、质控与派生特征。
所有建模脚本共用；不依赖 torch / shap / statsmodels，缺了会自动降级。
"""
from __future__ import annotations
from pathlib import Path
import sys, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# ----------------------------------------------------------------------------
# 路径：脚本位于 D:\git\乱七八糟\大创\Models
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "Data"
OUT_DIR = BASE_DIR / "Outputs"
FIG_DIR = OUT_DIR / "figures"
DATA_DIR.mkdir(exist_ok=True)
OUT_DIR.mkdir(exist_ok=True)
FIG_DIR.mkdir(exist_ok=True)

# 分割交接包产出的真实特征表（相对 Models 的上级目录）
DEFAULT_FEATURES = (
    BASE_DIR.parent / "语义分割" / "Outputs" / "features.csv"
)
# 配对比较原始记录 / 模型产物
DEFAULT_PAIRS = DATA_DIR / "pairs.csv"
DEFAULT_SCORES = OUT_DIR / "loneliness_scores.csv"
DEFAULT_DATASET = OUT_DIR / "dataset.csv"
DEFAULT_REGISTRY = DATA_DIR / "photo_registry.csv"   # 可选：photo_id,community,...

# 分割原始比例列（来自字段字典；OTHER 是质控哨兵，不进模型）
RATIO_COLS = ["GVI", "SVI", "BVI", "ROAD", "WATER", "SEAT",
              "PERSON", "VEHICLE", "FACILITY", "NATURE_OTHER"]
QUALITY_COL = "OTHER"
ENTROPY_COL = "ENTROPY"
ID_COL = "photo_id"
SCORE_COL = "score0_10"          # 0~10，越高越孤独
MU_COL = "bt_mu"

# 二分类标签列（03 脚本生成）
CLS_LABEL = "label_high_lonely"   # 1=高孤独, 0=低孤独


def log(msg: str) -> None:
    print(f"[模型] {msg}", flush=True)


def read_csv_safe(path: Path) -> pd.DataFrame:
    """utf-8-sig 读取，兼容 Excel 导出。"""
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8-sig")


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    log(f"写出 {path.relative_to(BASE_DIR)}（{len(df)} 行）")


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """由像素占比构造申报书提到的派生视觉指标（口径写在论文方法里）。"""
    df = df.copy()
    eps = 1e-9
    for c in RATIO_COLS + [QUALITY_COL]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    # 开敞度：天空占比（代理）
    df["OPEN_SKY"] = df.get("SVI", 0.0)
    # 建筑界面围合度：建筑 / (建筑+天空)，越高越封闭
    df["ENCLOSURE"] = df.get("BVI", 0.0) / (df.get("BVI", 0.0) + df.get("SVI", 0.0) + eps)
    # 人群/车辆活跃度（原技术路线“人群密度”的占比代理；目标检测计数另接 PP-YOLOE 后替换）
    df["ACTIVITY"] = df.get("PERSON", 0.0) + df.get("VEHICLE", 0.0)
    # 街道家具与休憩设施
    df["FURNITURE"] = df.get("SEAT", 0.0) + df.get("FACILITY", 0.0)
    return df


def select_model_features(df: pd.DataFrame, report: list[str]) -> list[str]:
    """选建模列：原始比例 + 派生；剔除零方差、常零列、近共线重复列。"""
    derived = ["OPEN_SKY", "ENCLOSURE", "ACTIVITY", "FURNITURE", ENTROPY_COL]
    pool = [c for c in RATIO_COLS + derived if c in df.columns]
    kept: list[str] = []
    dropped: list[str] = []
    for c in pool:
        s = pd.to_numeric(df[c], errors="coerce")
        nunique = s.nunique(dropna=True)
        if nunique <= 1:
            dropped.append(f"{c}(零方差/常零, 方差={s.var(ddof=0):.2e})")
            continue
        # 与已保留列 |Pearson r|>0.95 视为重复共线，保留先出现者
        collinear = False
        for k in kept:
            r = np.corrcoef(s.fillna(0), pd.to_numeric(df[k], errors="coerce").fillna(0))[0, 1]
            if np.isfinite(r) and abs(r) > 0.95:
                collinear = True
                dropped.append(f"{c}(与{k}高度相关 r={r:.2f})")
                break
        if not collinear:
            kept.append(c)
    report.append(f"建模特征（{len(kept)}）: {kept}")
    if dropped:
        report.append("剔除特征: " + "；".join(dropped))
    return kept


def make_plot():
    """返回 matplotlib pyplot（Agg 后端、无窗口）；图表统一输出到 FIG_DIR。

    图内标签用英文，规避不同机器上中文字体缺失导致的方块乱码。
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "figure.dpi": 120})
    return plt


def require_real_data() -> None:
    log("未检测到真实输入文件。请先：")
    log("  1) 跑通语义分割得到 features.csv；")
    log("  2) 准备配对明细 Data/pairs.csv（列: photo_a,photo_b,winner[a/b/tie],subject_id?）；")
    log("  3) 先用 python demo_make_synthetic.py 生成合成数据走通全流程。")
