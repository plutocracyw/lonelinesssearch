# -*- coding: utf-8 -*-
"""
02 合并 X(分割特征) 与 y(BT 孤独分)，完成质控与特征工程，产出建模宽表。

用法：
    python 02_build_dataset.py
    python 02_build_dataset.py --features Data/features_synthetic.csv
    python 02_build_dataset.py --scores Outputs/loneliness_scores.csv --features ../语义分割/Outputs/features.csv
输出：Outputs/dataset.csv, Outputs/data_report.txt
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from common import (DEFAULT_FEATURES, DEFAULT_SCORES, DEFAULT_DATASET,
                    DEFAULT_REGISTRY, ID_COL, SCORE_COL, QUALITY_COL,
                    add_derived_features, select_model_features,
                    log, read_csv_safe, write_csv, DATA_DIR)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default=None, help="真实 features.csv 路径")
    ap.add_argument("--scores", default=str(DEFAULT_SCORES))
    ap.add_argument("--out", default=str(DEFAULT_DATASET))
    args = ap.parse_args()

    # 特征表定位：命令行 > 交接包真实路径 > 合成 demo
    feat_path = Path(args.features) if args.features else None
    if feat_path is None:
        if DEFAULT_FEATURES.exists():
            feat_path = DEFAULT_FEATURES
        elif (DATA_DIR / "features_synthetic.csv").exists():
            feat_path = DATA_DIR / "features_synthetic.csv"
            log("未找到真实 features.csv，回退使用合成 demo 特征（仅验证流程）。")
    if feat_path is None or not feat_path.exists():
        log("缺少分割特征表。请先在交接包运行语义分割生成 features.csv，或先跑 demo。")
        return 1
    feat = read_csv_safe(feat_path)
    scores = read_csv_safe(Path(args.scores))
    if scores.empty:
        log("缺少孤独分表，先运行 01_pairing_to_score.py。")
        return 1
    if SCORE_COL not in scores.columns:
        log(f"分数表缺少 {SCORE_COL} 列，请检查 01 输出。")
        return 1

    report: list[str] = []
    report.append(f"特征表: {feat_path}（{len(feat)} 行）")
    report.append(f"分数表: {args.scores}（{len(scores)} 行）")

    df = scores.merge(feat, on=ID_COL, how="inner", validate="one_to_one")
    report.append(f"内连接后建模样本 n = {len(df)}")
    if len(df) < len(scores):
        miss = set(scores[ID_COL]) - set(df[ID_COL])
        report.append(f"警告: {len(miss)} 张图有分数但缺特征: {sorted(miss)[:10]}")

    # 可选社区映射表（registry.csv: photo_id,community）
    reg = read_csv_safe(DEFAULT_REGISTRY)
    if not reg.empty and "community" in reg.columns:
        df = df.merge(reg[[ID_COL, "community"]], on=ID_COL, how="left")
        report.append(f"已并入 community 列，覆盖 {df['community'].notna().sum()} 行")

    # 质控：OTHER 过高（室内照/误判）标记，默认不删除只打标，阈值可配
    if QUALITY_COL in df.columns:
        bad = df[df[QUALITY_COL] > 0.30]
        report.append(f"OTHER>0.30 的可疑样本 {len(bad)} 张（已加 flag_bad_other，建议人工复核后剔除）")
        df["flag_bad_other"] = (df[QUALITY_COL] > 0.30).astype(int)
    else:
        df["flag_bad_other"] = 0

    # 派生 + 建模特征选择
    df = add_derived_features(df)
    feats = select_model_features(df, report)

    # 目标描述
    report.append("\n孤独分 score0_10 描述:")
    report.append(df[SCORE_COL].describe().round(4).to_string())

    out_cols = [ID_COL, SCORE_COL, "games", "flag_bad_other"]
    if "community" in df.columns:
        out_cols.append("community")
    out_cols += feats
    out_cols = [c for c in out_cols if c in df.columns]
    ds = df[out_cols].copy()

    # 关键相关（与孤独分）
    corr = ds[feats].apply(lambda s: s.corr(ds[SCORE_COL]))
    report.append("\n各特征与孤独分 Pearson r（供机制层参考）:")
    report.append(corr.sort_values(key=lambda s: s.abs(), ascending=False).round(3).to_string())

    write_csv(ds, Path(args.out))
    (Path(args.out).parent / "data_report.txt").write_text(
        "\n".join(report), encoding="utf-8")
    log("数据报告已写出 Outputs/data_report.txt")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
