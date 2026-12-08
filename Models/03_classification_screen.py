# -*- coding: utf-8 -*-
"""
03 分类算法筛选（对标 Chen 2022 论文 Table 3：KNN/RF/NB/LR/SVM 交叉验证对比）。
把连续孤独分按上下分位切成“高孤独=1 / 低孤独=0”，中间样本剔除；比较五算法。

输出：
    Outputs/metrics_classification.csv  各算法 Accuracy/F1/AUC 的均值±标准差
    Outputs/classifier_table.csv        每折明细（可选）
用法：
    python 03_classification_screen.py
    python 03_classification_screen.py --tail 0.2 --drop-bad
注意：小样本（n<40）仅用于流程打样，不能据此宣称算法优劣显著。
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.neighbors import KNeighborsClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from common import (DEFAULT_DATASET, SCORE_COL, CLS_LABEL, FIG_DIR,
                    log, read_csv_safe, write_csv, make_plot)

DROP_COLS = {"photo_id", SCORE_COL, "games", "flag_bad_other", "community",
             "bt_mu", "ts_mu"}


def build_models() -> dict:
    return {
        "KNN": Pipeline([("sc", StandardScaler()),
                         ("m", KNeighborsClassifier(n_neighbors=5))]),
        "RF": Pipeline([("sc", StandardScaler()),
                        ("m", RandomForestClassifier(n_estimators=300, random_state=0))]),
        "NB": Pipeline([("sc", StandardScaler()), ("m", GaussianNB())]),
        "LR": Pipeline([("sc", StandardScaler()),
                        ("m", LogisticRegression(max_iter=2000, random_state=0))]),
        "SVM_RBF": Pipeline([("sc", StandardScaler()),
                             ("m", SVC(C=1.0, kernel="rbf", probability=True,
                                       random_state=0))]),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DEFAULT_DATASET))
    ap.add_argument("--tail", type=float, default=0.25,
                    help="取上下分位比例，默认0.25即剔除中间一半样本")
    ap.add_argument("--drop-bad", action="store_true", help="剔除 flag_bad_other=1 样本")
    args = ap.parse_args()

    df = read_csv_safe(Path(args.data))
    if df.empty:
        log("缺少 dataset.csv，先依次运行 01、02。")
        return 1
    if args.drop_bad and "flag_bad_other" in df:
        df = df[df.flag_bad_other == 0].copy()

    # 按位次取上下两段（避免分数并列时阈值重合导致某类为空）；中间样本剔除
    order = df[SCORE_COL].rank(method="first")
    k = max(2, int(round(args.tail * len(df))))
    hi_idx = set(order.nlargest(k).index)
    lo_idx = set(order.nsmallest(k).index)
    cls = df.loc[list(hi_idx | lo_idx)].copy()
    cls[CLS_LABEL] = cls.index.isin(hi_idx).astype(int)
    log(f"按排名取上下 {args.tail:.0%}：高孤独 n={(cls[CLS_LABEL] == 1).sum()}，"
        f"低孤独 n={(cls[CLS_LABEL] == 0).sum()}，中间剔除 {len(df) - len(cls)} 张。")

    feature_cols = [c for c in cls.columns if c not in DROP_COLS
                    and pd.api.types.is_numeric_dtype(cls[c])]
    X, y = cls[feature_cols].to_numpy(), cls[CLS_LABEL].to_numpy()
    if len(np.unique(y)) < 2 or min(np.bincount(y)) < 3:
        log("每类样本过少（<3），无法做交叉验证；请先扩充配对数据。")
        return 1

    n_splits = min(10, min(np.bincount(y)))
    if len(cls) < 40:
        n_splits = min(5, n_splits)
        log("样本量偏小，仅作流程打样；结果不做显著性结论。")
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=0)
    scoring = {"Accuracy": "accuracy", "F1_macro": "f1_macro", "AUC": "roc_auc"}

    rows = []
    for name, model in build_models().items():
        out = cross_validate(model, X, y, cv=cv, scoring=scoring, n_jobs=-1)
        row = {"model": name, "n_train": len(cls), "n_splits": n_splits}
        for k in scoring:
            row[f"{k}_mean"] = round(float(out[f"test_{k}"].mean()), 4)
            row[f"{k}_std"] = round(float(out[f"test_{k}"].std(ddof=1)), 4)
        rows.append(row)
        log(f"{name:8s} Acc={row['Accuracy_mean']:.3f}±{row['Accuracy_std']:.3f} "
            f"F1={row['F1_macro_mean']:.3f} AUC={row['AUC_mean']:.3f}")

    res = pd.DataFrame(rows).sort_values("Accuracy_mean", ascending=False)
    write_csv(res, DEFAULT_DATASET.parent / "metrics_classification.csv")

    # 演示图表：五算法 Acc / F1 / AUC 分组柱状（英文标签）
    try:
        plt = make_plot()
        metrics = [("Accuracy_mean", "Accuracy"), ("F1_macro_mean", "F1 macro"),
                   ("AUC_mean", "AUC")]
        models = res["model"].tolist()
        x = np.arange(len(models))
        width = 0.25
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for k, (col, label) in enumerate(metrics):
            ax.bar(x + (k - 1) * width, res[col], width, label=label, alpha=0.88)
        ax.set_xticks(x)
        ax.set_xticklabels(models)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("Cross-validation score")
        ax.set_title("Classifier screening: Accuracy / F1 / AUC")
        ax.legend(loc="lower right", fontsize=8)
        fig.tight_layout()
        fig.savefig(FIG_DIR / "classifier_comparison.png", dpi=140)
        plt.close(fig)
        log("已出图 Outputs/figures/classifier_comparison.png")
    except Exception as e:
        log(f"跳过图形输出（{type(e).__name__}），CSV 结果不受影响。")

    log("算法筛选完成；论文中 SVM 通常最稳，小样本下以流程打通为先。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
