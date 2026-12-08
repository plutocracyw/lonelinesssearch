# -*- coding: utf-8 -*-
"""
06 仅对客观特征 X 做质控与特征选择（不需要 y，供分割结果先验检查）。
读真实 features.csv + 可选 photo_registry.csv，输出 X 矩阵与质控报告。
输出 Outputs/X_features_qc.csv, Outputs/x_qc_report.txt
"""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
from common import (DEFAULT_FEATURES, DEFAULT_REGISTRY, ID_COL, QUALITY_COL,
                    RATIO_COLS, add_derived_features, select_model_features,
                    log, read_csv_safe, write_csv, OUT_DIR)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default=str(DEFAULT_FEATURES))
    ap.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    args = ap.parse_args()

    feat = read_csv_safe(Path(args.features))
    if feat.empty:
        log("未找到真实 features.csv，先运行语义分割。")
        return 1
    reg = read_csv_safe(Path(args.registry))
    if not reg.empty and "community" in reg.columns:
        feat = feat.merge(reg[[ID_COL, "community"]], on=ID_COL, how="left")

    df = add_derived_features(feat)
    report: list[str] = [f"样本 n = {len(df)}"]
    if "community" in df:
        report.append("社区分布: " + df["community"].value_counts().to_dict().__repr__())

    # 零方差/常零原始比例列
    zero_var = [c for c in RATIO_COLS if c in df.columns and df[c].nunique(dropna=True) <= 1]
    report.append("零方差/常零比例列: " + (", ".join(zero_var) if zero_var else "无"))

    feats = select_model_features(df, report)

    if QUALITY_COL in df.columns:
        report.append("\nOTHER(质控哨兵)描述:")
        report.append(df[QUALITY_COL].describe().round(4).to_string())
        report.append("OTHER>0.30 的可疑样本: "
                     + ", ".join(df.loc[df[QUALITY_COL] > 0.30, ID_COL].tolist()))

    report.append("\n入选特征均值:")
    report.append(df[feats].mean().round(4).to_string())

    cols = [ID_COL] + (["community"] if "community" in df.columns else []) + feats
    write_csv(df[cols], OUT_DIR / "X_features_qc.csv")
    (OUT_DIR / "x_qc_report.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))
    log("X 侧质控完成；待真实配对 y 到位后由 02 合并、03~05 建模。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
