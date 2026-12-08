# -*- coding: utf-8 -*-
"""
demo：无真实数据时生成合成数据，把 01~05 全流程跑通验证（仅验证链路，禁止用于汇报结论）。
产出：
    Data/pairs.csv                合成配对明细（格式与真实问卷导出一致）
    Data/features_synthetic.csv   合成分割特征（列结构对齐真实 features.csv）

合成口径：先抽一张连续的“隐式孤独倾向” latent，再让各像素占比围绕 latent 生成
（高孤独 → 高建筑/道路/车辆，低绿化/人群/设施/座椅/水体），配对按 latent 差做
陡 logistic 抽样。仅用于打通链路与出演示图表，信号方向是人为设定的，不代表真实结论。
真实数据到位后，直接用真实文件替换/覆盖对应路径，无需改脚本。
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from pathlib import Path
from common import DATA_DIR, RATIO_COLS, QUALITY_COL, ENTROPY_COL, log, write_csv

rng = np.random.default_rng(20261108)
N = 40
PAIRS = 480
PAIR_STEEPNESS = 2.5   # 配对选择概率的陡度，越大两类越可分
TIE_RATE = 0.05

# 1) 隐式孤独真值（仅供生成配对，不对模型公开）；连续分布，越高越孤独
latent = rng.uniform(-1.0, 1.0, N)
noise = lambda scale: rng.normal(0, scale, N)
clip = lambda x, lo=0.0, hi=1.0: np.clip(x, lo, hi)

# 2) 各视觉占比围绕 latent 生成；方向：正系数抬高孤独，负系数缓解孤独
raw = {
    "GVI":      clip(0.40 - 0.35 * latent + noise(0.08), 0.02),  # 绿化：缓解
    "SVI":      clip(0.20 + 0.05 * latent + noise(0.06), 0.02),  # 天空：弱正向
    "BVI":      clip(0.35 + 0.35 * latent + noise(0.08), 0.02),  # 建筑：抬高
    "ROAD":     clip(0.30 + 0.20 * latent + noise(0.08), 0.02),  # 道路：抬高
    "WATER":    clip(0.10 - 0.10 * latent + noise(0.05), 0.0),  # 水体：缓解
    "SEAT":     clip(0.15 - 0.15 * latent + noise(0.06), 0.01),  # 座椅：缓解
    "PERSON":   clip(0.30 - 0.30 * latent + noise(0.08), 0.01),  # 人群：缓解
    "VEHICLE":  clip(0.15 + 0.15 * latent + noise(0.06), 0.01),  # 车辆：弱抬高
    "FACILITY": clip(0.25 - 0.25 * latent + noise(0.07), 0.01),  # 街道设施：缓解
    "NATURE_OTHER": clip(0.10 + noise(0.05), 0.0),
}
other = rng.uniform(0.0, 0.03, N)
mat = np.column_stack([raw[c] for c in RATIO_COLS] + [other])
mat = mat / mat.sum(axis=1, keepdims=True)
feat = pd.DataFrame({c: mat[:, k].round(6) for k, c in enumerate(RATIO_COLS + [QUALITY_COL])})

# 视觉熵
p = feat[RATIO_COLS].to_numpy()
ent = -(p * np.log(p + 1e-12)).sum(axis=1) / np.log(len(RATIO_COLS))
feat[ENTROPY_COL] = ent.round(6)
feat.insert(0, "photo_id", [f"DEMO_{i:03d}" for i in range(N)])
feat.insert(1, "file", feat["photo_id"] + ".jpg")
feat["width"], feat["height"], feat["model"] = 800, 600, "synthetic-demo"

# 3) 按成对比较抽样：win 概率 logistic(latent 差)，少量平票
def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))

rows = []
ids = feat["photo_id"].tolist()
for _ in range(PAIRS):
    a, b = rng.choice(N, 2, replace=False)
    delta = latent[a] - latent[b]
    u = rng.random()
    if u < TIE_RATE:
        winner = "tie"
    elif rng.random() < sigmoid(PAIR_STEEPNESS * delta):
        winner = "a"
    else:
        winner = "b"
    rows.append({"photo_a": ids[a], "photo_b": ids[b],
                 "winner": winner, "subject_id": int(rng.integers(1, 21))})
pairs = pd.DataFrame(rows)

write_csv(feat, DATA_DIR / "features_synthetic.csv")
write_csv(pairs, DATA_DIR / "pairs.csv")
log(f"合成数据完成：{N} 张样例、{PAIRS} 条配对。")
log("直接依次运行 01 -> 02 -> 03 -> 04 -> 05 即可（02 会自动回退本合成特征表）。")
