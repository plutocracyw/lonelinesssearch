# -*- coding: utf-8 -*-
"""
04 回归主模型：申报书目标——SVR(RBF) 预测连续孤独分，配 6 个基线对照。
评估：小样本(n<40)用留一法 LOOCV，否则 5 折；指标 R²/RMSE/MAE；输出 OOF 预测。

输出：
    Outputs/model_metrics.csv       各回归模型对比
    Outputs/predictions_oof.csv     每样本 OOF 预测（主模型 SVR）
    Outputs/best_svr.joblib         全量拟合的最佳 SVR（真实数据到位后用于预测新图）
用法：python 04_regression_main.py [--drop-bad]
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import (KFold, LeaveOneOut, cross_val_predict,
                                     cross_validate, GridSearchCV)
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression, RidgeCV, LassoCV
from sklearn.neighbors import KNeighborsRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.svm import SVR
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
import joblib
try:
    from xgboost import XGBRegressor
    _HAS_XGB = True
except Exception:
    XGBRegressor = None
    _HAS_XGB = False
from common import (DEFAULT_DATASET, SCORE_COL, FIG_DIR,
                    log, read_csv_safe, write_csv, make_plot)

DROP_COLS = {"photo_id", SCORE_COL, "games", "flag_bad_other", "community",
             "bt_mu", "ts_mu"}


def regressors() -> dict:
    models = {
        "Baseline_Mean": Pipeline([("sc", StandardScaler()),
                                   ("m", DummyRegressor(strategy="mean"))]),
        "Linear": Pipeline([("sc", StandardScaler()), ("m", LinearRegression())]),
        "Ridge": Pipeline([("sc", StandardScaler()),
                          ("m", RidgeCV(alphas=[0.1, 1.0, 10.0, 100.0]))]),
        "Lasso": Pipeline([("sc", StandardScaler()),
                           ("m", LassoCV(alphas=np.logspace(-3, 1, 30),
                                         max_iter=5000, random_state=0))]),
        "KNN": Pipeline([("sc", StandardScaler()),
                         ("m", KNeighborsRegressor(n_neighbors=5))]),
        "RF": Pipeline([("sc", StandardScaler()),
                        ("m", RandomForestRegressor(n_estimators=300, random_state=0))]),
    }
    if _HAS_XGB:
        models["XGBoost"] = Pipeline([("sc", StandardScaler()), ("m", XGBRegressor(
            n_estimators=300, max_depth=3, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
            objective="reg:squarederror", n_jobs=1, random_state=0))])
    return models


def metrics(y_true, y_pred):
    return {"R2": round(r2_score(y_true, y_pred), 4),
            "RMSE": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4),
            "MAE": round(float(mean_absolute_error(y_true, y_pred)), 4)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DEFAULT_DATASET))
    ap.add_argument("--drop-bad", action="store_true")
    args = ap.parse_args()

    df = read_csv_safe(Path(args.data))
    if df.empty:
        log("缺少 dataset.csv，先跑 01、02。")
        return 1
    if args.drop_bad and "flag_bad_other" in df:
        df = df[df.flag_bad_other == 0].copy()

    feature_cols = [c for c in df.columns if c not in DROP_COLS
                    and pd.api.types.is_numeric_dtype(df[c]) and c != SCORE_COL]
    X = df[feature_cols].to_numpy()
    y = df[SCORE_COL].to_numpy()
    log(f"建模 n={len(df)}，特征 {len(feature_cols)} 个：{feature_cols}")
    if len(df) < 40:
        cv = LeaveOneOut()
        log("小样本，采用 LOOCV 留一验证（结果波动大，仅作流程/趋势参考）。")
    else:
        cv = KFold(5, shuffle=True, random_state=0)

    rows = []
    oof_store = {}
    for name, model in regressors().items():
        pred = cross_val_predict(model, X, y, cv=cv)
        m = metrics(y, pred)
        rows.append({"model": name, **m})
        oof_store[name] = pred
        log(f"{name:14s} R2={m['R2']:+.4f} RMSE={m['RMSE']:.3f} MAE={m['MAE']:.3f}")

    # SVR(RBF) 网格调参（主模型，申报书指定 SVM 路线）
    svr_pipe = Pipeline([("sc", StandardScaler()),
                         ("m", SVR(kernel="rbf"))])
    grid = GridSearchCV(svr_pipe,
                         {"m__C": [0.1, 1.0, 10.0, 100.0],
                          "m__gamma": ["scale", 0.01, 0.1]},
                         cv=cv, scoring="neg_root_mean_squared_error")
    grid.fit(X, y)
    best = grid.best_estimator_
    svr_pred = cross_val_predict(best, X, y, cv=cv)
    m = metrics(y, svr_pred)
    rows.append({"model": "SVR_RBF(best)", **m,
                 "best_params": str(grid.best_params_)})
    oof_store["SVR_RBF(best)"] = svr_pred
    log(f"{'SVR_RBF(best)':14s} R2={m['R2']:+.4f} RMSE={m['RMSE']:.3f} MAE={m['MAE']:.3f} "
        f"参数 {grid.best_params_}")

    res = pd.DataFrame(rows).sort_values("R2", ascending=False)
    write_csv(res, DEFAULT_DATASET.parent / "model_metrics.csv")

    # 主模型 OOF 预测明细
    oof = pd.DataFrame({"photo_id": df["photo_id"], "y_true": y,
                        "svr_oof_pred": np.round(svr_pred, 4)})
    write_csv(oof, DEFAULT_DATASET.parent / "predictions_oof.csv")

    # 演示图表：观测-预测散点 + 各回归模型指标对比（英文标签）
    try:
        plt = make_plot()
        svr_row = res[res["model"] == "SVR_RBF(best)"].iloc[0]
        # 1) 观测 vs OOF 预测
        fig, ax = plt.subplots(figsize=(6, 6))
        ax.scatter(y, svr_pred, alpha=0.7, color="#2e6fb7", edgecolor="white")
        lim = [min(y.min(), svr_pred.min()), max(y.max(), svr_pred.max())]
        ax.plot(lim, lim, "--", color="#888", lw=1)
        ax.set_xlabel("Observed loneliness score")
        ax.set_ylabel("OOF predicted score")
        ax.set_title(f"SVR observed vs predicted\nR2={svr_row['R2']:.2f}  RMSE={svr_row['RMSE']:.2f}  MAE={svr_row['MAE']:.2f}")
        fig.tight_layout()
        fig.savefig(FIG_DIR / "regression_obs_vs_pred.png", dpi=140)
        plt.close(fig)

        # 2) 各模型 R2 / RMSE 对比
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
        axes[0].barh(res["model"], res["R2"], color="#2e6fb7", alpha=0.88)
        axes[0].set_title("R2 (higher is better)")
        axes[0].axvline(0, color="#333", lw=0.8)
        axes[1].barh(res["model"], res["RMSE"], color="#c0392b", alpha=0.88)
        axes[1].set_title("RMSE (lower is better)")
        for ax in axes:
            ax.tick_params(axis="y", labelsize=8)
        fig.tight_layout()
        fig.savefig(FIG_DIR / "regression_metrics.png", dpi=140)
        plt.close(fig)
        log("已出图 Outputs/figures/regression_obs_vs_pred.png、regression_metrics.png")
    except Exception as e:
        log(f"跳过图形输出（{type(e).__name__}），CSV 结果不受影响。")

    # 全量拟合落盘，供新照片预测
    best.fit(X, y)
    joblib.dump({"model": best, "features": feature_cols},
                DEFAULT_DATASET.parent / "best_svr.joblib")
    log("主模型 SVR 已全量拟合并保存 Outputs/best_svr.joblib。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
