# -*- coding: utf-8 -*-
"""
05 机制解释：哪些场景要素抬高 / 缓解孤独（对标论文 Fig.7/Fig.9 相关 + 正则化筛选）。
方法：Pearson/Spearman 相关 + Ridge/Lasso 收缩系数 + 随机森林重要性；三法共振记为稳健因子。
注意符号：本项目 y=孤独分（越高越孤独），系数为正 = 抬高孤独感；负 = 缓解（疗愈）。

输出：
    Outputs/mechanism_corr.csv         相关系数与显著性
    Outputs/mechanism_coefficients.csv 系数/重要性/稳健命中次数
    Outputs/robust_factors.csv         robust_hits>=2 的稳健因子
    Outputs/mechanism_coef.png         标准化系数对比图（英文标签，避免中文字体问题）
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import RidgeCV, LassoCV
from sklearn.ensemble import RandomForestRegressor
try:
    import shap
    from xgboost import XGBRegressor
    _HAS_SHAP = True
except Exception:
    shap = None
    XGBRegressor = None
    _HAS_SHAP = False
from common import DEFAULT_DATASET, SCORE_COL, FIG_DIR, log, read_csv_safe, write_csv

DROP_COLS = {"photo_id", SCORE_COL, "games", "flag_bad_other", "community",
             "bt_mu", "ts_mu"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DEFAULT_DATASET))
    args = ap.parse_args()
    df = read_csv_safe(Path(args.data))
    if df.empty:
        log("缺少 dataset.csv。")
        return 1

    feats = [c for c in df.columns if c not in DROP_COLS
             and pd.api.types.is_numeric_dtype(df[c]) and c != SCORE_COL]
    X = df[feats].to_numpy()
    y = df[SCORE_COL].to_numpy()

    # 1) 相关
    corr_rows = []
    for c, col in zip(feats, X.T):
        rp, pp = stats.pearsonr(col, y)
        rs, ps = stats.spearmanr(col, y)
        corr_rows.append({"feature": c, "pearson_r": round(rp, 4), "p_pearson": round(pp, 4),
                          "spearman_r": round(rs, 4), "p_spearman": round(ps, 4),
                          "direction": "raise_loneliness" if rp > 0 else "relieve_loneliness"})
    corr = pd.DataFrame(corr_rows)
    write_csv(corr, DEFAULT_DATASET.parent / "mechanism_corr.csv")

    # 2) 标准化系数 + 重要性
    ridge = Pipeline([("sc", StandardScaler()), ("m", RidgeCV(alphas=[0.1, 1, 10, 100]))])
    lasso = Pipeline([("sc", StandardScaler()),
                      ("m", LassoCV(alphas=np.logspace(-3, 1, 30),
                                    max_iter=5000, random_state=0))])
    rf = Pipeline([("sc", StandardScaler()),
                  ("m", RandomForestRegressor(n_estimators=400, random_state=0))])
    ridge.fit(X, y); lasso.fit(X, y); rf.fit(X, y)
    ridge_b = ridge.named_steps["m"].coef_
    lasso_b = lasso.named_steps["m"].coef_
    rf_imp = rf.named_steps["m"].feature_importances_

    # SHAP 全局重要性（树模型 TreeExplainer；缺失/异常时回退为空，由 RF 重要性兜底）
    shap_imp = np.full(len(feats), np.nan)
    if _HAS_SHAP:
        try:
            explainer_model = XGBRegressor(
                n_estimators=300, max_depth=3, learning_rate=0.05,
                subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
                objective="reg:squarederror", n_jobs=1, random_state=0)
            explainer_model.fit(X, y)
            explainer = shap.TreeExplainer(explainer_model)
            shap_values = explainer.shap_values(X)
            shap_imp = np.abs(np.asarray(shap_values)).mean(axis=0)
            log("SHAP 已计算（XGBoost TreeExplainer），全局重要性 = mean|SHAP|。")
        except Exception as e:
            log(f"SHAP 计算跳过（{type(e).__name__}: {e}），回退随机森林重要性。")
            shap_imp = np.full(len(feats), np.nan)

    coef = pd.DataFrame({
        "feature": feats,
        "pearson_r": corr.set_index("feature").loc[feats, "pearson_r"].values,
        "spearman_r": corr.set_index("feature").loc[feats, "spearman_r"].values,
        "ridge_coef_std": np.round(ridge_b, 4),
        "lasso_coef_std": np.round(lasso_b, 4),
        "rf_importance": np.round(rf_imp, 4),
        "shap_importance": np.round(shap_imp, 4),
    })

    # 稳健命中：相关显著(p<0.05) 1 次；Lasso 保留(≠0) 1 次；RF 重要性前一半 1 次
    sig = set(corr.loc[corr.p_pearson < 0.05, "feature"])
    lasso_keep = set(f for f, v in zip(feats, lasso_b) if abs(v) > 1e-6)
    top_n = max(1, len(feats) // 2)
    rf_top = set(coef.nlargest(top_n, "rf_importance")["feature"])
    coef["hits_corr"] = coef.feature.isin(sig).astype(int)
    coef["hits_lasso"] = coef.feature.isin(lasso_keep).astype(int)
    coef["hits_rf"] = coef.feature.isin(rf_top).astype(int)
    coef["robust_hits"] = coef[["hits_corr", "hits_lasso", "hits_rf"]].sum(axis=1)
    coef = coef.sort_values("robust_hits", ascending=False).reset_index(drop=True)
    write_csv(coef, DEFAULT_DATASET.parent / "mechanism_coefficients.csv")
    robust = coef[coef.robust_hits >= 2]
    write_csv(robust, DEFAULT_DATASET.parent / "robust_factors.csv")

    log("稳健因子(≥2 法命中): " + (", ".join(robust.feature) if len(robust) else "无（样本不足，待扩样）"))
    log("方向口径：系数/相关为正→抬高孤独；为负→缓解孤独。小样本仅描述关联，不做因果结论。")

    # 3) 可选对比图（英文标签，规避中文字体）
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        # 3.1 相关方向条形
        show = coef.sort_values("pearson_r")
        fig, ax = plt.subplots(figsize=(7, 4.5))
        ypos = np.arange(len(show))
        colors = ["#c0392b" if v > 0 else "#27ae60" for v in show.pearson_r]
        ax.barh(ypos, show.pearson_r, color=colors, alpha=0.85)
        ax.set_yticks(ypos); ax.set_yticklabels(show.feature)
        ax.axvline(0, color="#333", lw=0.8)
        ax.set_xlabel("Pearson correlation with loneliness score")
        ax.set_title("Feature associations (red = raise, green = relieve)")
        fig.tight_layout()
        fig.savefig(FIG_DIR / "mechanism_coef.png", dpi=140)
        plt.close(fig)
        log("已出图 Outputs/figures/mechanism_coef.png")

        # 3.2 SHAP 全局重要性（颜色仍按相关方向区分抬升/缓解）
        if _HAS_SHAP and coef["shap_importance"].notna().any():
            sh = coef.sort_values("shap_importance")
            fig, ax = plt.subplots(figsize=(7, 4.5))
            ypos = np.arange(len(sh))
            ccolors = ["#c0392b" if v > 0 else "#27ae60" for v in sh.pearson_r]
            ax.barh(ypos, sh.shap_importance, color=ccolors, alpha=0.85)
            ax.set_yticks(ypos); ax.set_yticklabels(sh.feature)
            ax.set_xlabel("mean(|SHAP|) magnitude")
            ax.set_title("SHAP global feature importance")
            fig.tight_layout()
            fig.savefig(FIG_DIR / "shap_global.png", dpi=140)
            plt.close(fig)
            log("已出图 Outputs/figures/shap_global.png")

        # 3.3 分箱局部依赖：Top 特征的孤独分随特征变化曲线，虚线标最陡区间（阈值拐点演示）
        imp_col = "shap_importance" if coef["shap_importance"].notna().any() else "rf_importance"
        top_feats = coef.dropna(subset=[imp_col]).nlargest(4, imp_col)["feature"].tolist()
        if top_feats:
            nrow = int(np.ceil(len(top_feats) / 2))
            fig, axes = plt.subplots(nrow, 2, figsize=(10, 3.4 * nrow))
            axes = np.atleast_1d(axes).ravel()
            for ax, f in zip(axes, top_feats):
                x = df[f].to_numpy(dtype=float)
                nb = min(5, len(np.unique(x)))
                try:
                    bins = pd.qcut(x, nb, duplicates="drop")
                except Exception:
                    bins = pd.cut(x, nb)
                tmp = pd.DataFrame({"x": x, "y": y, "b": bins})
                agg = (tmp.groupby("b", observed=True)
                          .agg(xm=("x", "mean"), ym=("y", "mean"))
                          .dropna())
                ax.scatter(x, y, alpha=0.35, color="#888", s=18)
                ax.plot(agg.xm, agg.ym, "-o", color="#2e6fb7", lw=2, ms=5)
                if len(agg) >= 3:
                    diffs = np.abs(np.diff(agg.ym.to_numpy()))
                    k = int(np.argmax(diffs))
                    ax.axvline(float(agg.xm.iloc[k:k + 2].mean()),
                               ls="--", color="#c0392b", lw=1)
                ax.set_title(f, fontsize=11)
                ax.set_xlabel(f)
                ax.set_ylabel("loneliness score")
            for ax in axes[len(top_feats):]:
                ax.axis("off")
            fig.suptitle("Binned local dependence (steepest segment dashed; synthetic sample)")
            fig.tight_layout()
            fig.savefig(FIG_DIR / "threshold_effect.png", dpi=140)
            plt.close(fig)
            log("已出图 Outputs/figures/threshold_effect.png")
    except Exception as e:
        log(f"跳过图形输出（{type(e).__name__}），CSV 结果不受影响。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
