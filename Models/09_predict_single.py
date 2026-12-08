# -*- coding: utf-8 -*-
"""
09 单图 / 批量预测闭环：加载 04 保存的主模型出孤独分，并用 XGBoost TreeExplainer
给出每张图的局部 SHAP 贡献（哪些要素把它推高 / 拉低）。

输入特征表 CSV：需含 photo_id 与建模特征列（列名同 dataset.csv）；缺列补 0 并告警，
多余列忽略。未给 --input 时回退训练集回代演示，仅验证管线可跑通，不代表真实预测。

输出：
    Outputs/predictions.csv               每样本 SVR/XGB 预测分 + 各特征 SHAP 值 + 推/拉 Top
    Outputs/figures/shap_single_<id>.png  每样本局部 SHAP 条形图（红=推高孤独，绿=缓解）

用法：
    python 09_predict_single.py --input Data/features_predict.csv
    python 09_predict_single.py                 # 回代训练集演示

TODO（演示阶段未实现，详见 README「待补缺口」）：
    - 在线单图分割提特征：当前输入是特征表，缺「原图 → 分割 → 13 项占比」的单图推理；
    - 前端上传预测页：缺站点上传入口与 SHAP 图回显。
"""
from __future__ import annotations
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd
import joblib
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

from common import (DEFAULT_DATASET, OUT_DIR, FIG_DIR, SCORE_COL, ID_COL,
                    log, read_csv_safe, write_csv, make_plot)

DROP_COLS = {ID_COL, SCORE_COL, "games", "flag_bad_other", "community",
             "bt_mu", "ts_mu"}

try:
    import shap
    from xgboost import XGBRegressor
    _HAS_SHAP = True
except Exception:
    shap = None
    XGBRegressor = None
    _HAS_SHAP = False


def derive_feature_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in DROP_COLS
            and pd.api.types.is_numeric_dtype(df[c])]


def safe_filename(photo_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(photo_id)) or "scene"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="", help="待预测特征表 CSV；缺省回退训练集回代演示")
    ap.add_argument("--model", default=str(OUT_DIR / "best_svr.joblib"))
    ap.add_argument("--train", default=str(DEFAULT_DATASET))
    ap.add_argument("--top", type=int, default=8, help="图中标注的 Top 特征数")
    ap.add_argument("--plots", type=int, default=10, help="最多出几张单图 SHAP 图")
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    train = read_csv_safe(Path(args.train))
    if train.empty:
        log("缺少训练集 dataset.csv，先跑 01、02、04。")
        return 1

    # 1) 加载主模型（SVR pipeline，已含标准化）；joblib 缺失时现场拟合默认 SVR 兜底
    model_path = Path(args.model)
    if model_path.exists():
        bundle = joblib.load(model_path)
        model = bundle["model"]
        feature_cols = list(bundle["features"])
        log(f"已加载主模型 {model_path.name}（特征 {len(feature_cols)} 个）。")
    else:
        feature_cols = derive_feature_cols(train)
        model = Pipeline([("sc", StandardScaler()),
                          ("m", SVR(kernel="rbf", C=10.0, gamma=0.01))])
        model.fit(train[feature_cols].to_numpy(float),
                  train[SCORE_COL].to_numpy(float))
        log(f"未找到 {model_path.name}，已用训练集现场拟合默认 SVR 兜底。")

    X_train = train[feature_cols].to_numpy(float)
    y_train = train[SCORE_COL].to_numpy(float)

    # 2) 读待预测表；缺省回退训练集回代演示
    if args.input:
        pred_df = read_csv_safe(Path(args.input))
        if pred_df.empty:
            log(f"待预测表为空或不存在：{args.input}")
            return 1
        log(f"读取待预测样本 {len(pred_df)} 行。")
    else:
        pred_df = train.copy()
        log("未给 --input，回退训练集回代演示（仅验证管线，非真实预测）。")

    # 3) 特征对齐：缺列补 0，多余列忽略
    missing = [c for c in feature_cols if c not in pred_df.columns]
    for c in missing:
        pred_df[c] = 0.0
        log(f"  缺列 {c}，已补 0。")
    extra = [c for c in pred_df.columns if c not in feature_cols
             and c not in DROP_COLS and pd.api.types.is_numeric_dtype(pred_df[c])]
    if extra:
        log(f"  忽略多余列：{extra}")
    X_pred = pred_df[feature_cols].to_numpy(float)

    # 4) 主模型出分（裁剪到 0–10 仅作展示，另存原始预测）
    svr_raw = np.asarray(model.predict(X_pred), dtype=float)
    svr_show = np.clip(svr_raw, 0, 10)

    # 5) XGBoost 复训 + 局部 SHAP（TreeExplainer）；缺失则降级为只出分
    xgb_pred = np.full(len(pred_df), np.nan)
    shap_mat = np.full((len(pred_df), len(feature_cols)), np.nan)
    if _HAS_SHAP:
        try:
            xgb = XGBRegressor(n_estimators=300, max_depth=3, learning_rate=0.05,
                               subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
                               objective="reg:squarederror", n_jobs=1, random_state=0)
            xgb.fit(X_train, y_train)
            xgb_pred = np.asarray(xgb.predict(X_pred), dtype=float)
            explainer = shap.TreeExplainer(xgb)
            shap_mat = np.asarray(explainer.shap_values(X_pred), dtype=float)
            log("局部 SHAP 已计算（XGBoost TreeExplainer）。")
        except Exception as e:
            log(f"SHAP 计算跳过（{type(e).__name__}: {e}），仅输出模型分。")
            shap_mat = np.full((len(pred_df), len(feature_cols)), np.nan)
    else:
        log("未安装 shap/xgboost，跳过局部解释。")

    # 6) 汇总结果表
    out = pd.DataFrame({ID_COL: pred_df[ID_COL] if ID_COL in pred_df.columns
                        else [f"scene_{i+1}" for i in range(len(pred_df))],
                        "svr_pred": np.round(svr_raw, 3),
                        "svr_pred_0_10": np.round(svr_show, 3),
                        "xgb_pred": np.round(xgb_pred, 3)})
    for j, c in enumerate(feature_cols):
        out[f"shap_{c}"] = np.round(shap_mat[:, j], 4)

    def top_side(row_idx: int, positive: bool) -> str:
        vals = shap_mat[row_idx]
        if not np.isfinite(vals).any():
            return ""
        order = np.argsort(vals)
        idx = order[::-1] if positive else order
        idx = [i for i in idx if np.isfinite(vals[i])]
        picked = [feature_cols[i] for i in idx[:3]]
        return ", ".join(picked)

    out["top_raise"] = [top_side(i, True) for i in range(len(pred_df))]
    out["top_relieve"] = [top_side(i, False) for i in range(len(pred_df))]
    write_csv(out, OUT_DIR / "predictions.csv")

    for i, row in out.iterrows():
        log(f"  {row[ID_COL]}: SVR={row['svr_pred_0_10']:.2f}/10"
            + (f"  XGB={row['xgb_pred']:.2f}" if np.isfinite(row['xgb_pred']) else "")
            + f"  推高[{row['top_raise']}] 缓解[{row['top_relieve']}]")

    # 7) 单图局部 SHAP 条形图（限前 --plots 张）
    if not args.no_plot and _HAS_SHAP and np.isfinite(shap_mat).any():
        plt = make_plot()
        n_plot = min(args.plots, len(pred_df))
        for i in range(n_plot):
            vals = shap_mat[i]
            if not np.isfinite(vals).any():
                continue
            order = np.argsort(np.abs(vals))[::-1][:args.top]
            feats = [feature_cols[j] for j in order]
            svals = vals[order]
            colors = ["#c0392b" if v > 0 else "#27ae60" for v in svals]

            fig, ax = plt.subplots(figsize=(7.5, 0.6 * len(feats) + 1.6))
            ypos = np.arange(len(feats))
            ax.barh(ypos, svals, color=colors, alpha=0.88)
            ax.set_yticks(ypos)
            ax.set_yticklabels(feats)
            ax.axvline(0, color="#333", lw=0.8)
            ax.set_xlabel("SHAP contribution (positive -> raise loneliness)")
            ax.set_title(f"{out.iloc[i][ID_COL]}  predicted={svr_show[i]:.2f}/10")
            fig.tight_layout()
            fname = f"shap_single_{safe_filename(out.iloc[i][ID_COL])}.png"
            fig.savefig(FIG_DIR / fname, dpi=140)
            plt.close(fig)
        log(f"已出 {n_plot} 张单图 SHAP 图（Outputs/figures/）。")

    log("口径：SHAP 为该样本相对基线的推/拉贡献，正=推高孤独、负=缓解；小样本合成数据仅演示形态。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
