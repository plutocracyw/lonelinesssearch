# -*- coding: utf-8 -*-
"""
07 场景聚类：按客观视觉特征把场景图聚成若干类型，输出簇标签与画像。
无监督，不依赖 y；对应申报书「住区单一场景类型体系」的计算侧打样。

输出：
    Outputs/scene_clusters.csv    每图簇标签 + 孤独分 + 特征
    Outputs/cluster_profiles.csv  各簇特征 z-score 均值与代表场景
    Outputs/figures/cluster_profiles.png  簇×特征画像热力图
    Outputs/figures/cluster_scatter.png   PCA 投影聚类散点
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA
from common import (DEFAULT_DATASET, SCORE_COL, FIG_DIR, ID_COL,
                    log, read_csv_safe, write_csv, make_plot)

DROP_COLS = {ID_COL, SCORE_COL, "games", "flag_bad_other", "community",
             "bt_mu", "ts_mu"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DEFAULT_DATASET))
    ap.add_argument("--k", type=int, default=0,
                    help="指定簇数；0 = 按轮廓系数在 2..6 自动选")
    args = ap.parse_args()

    df = read_csv_safe(Path(args.data))
    if df.empty:
        log("缺少 dataset.csv，先跑 01、02。")
        return 1

    feats = [c for c in df.columns if c not in DROP_COLS
             and pd.api.types.is_numeric_dtype(df[c])]
    X = StandardScaler().fit_transform(df[feats].to_numpy())
    log(f"聚类 n={len(df)}，特征 {len(feats)} 个：{feats}")

    # 选簇数：轮廓系数
    km_grid = {}
    if args.k and args.k >= 2:
        best_k = args.k
    else:
        best_k, best_sil = 2, -1.0
        for k in range(2, min(7, len(df) - 1)):
            km = KMeans(n_clusters=k, random_state=0, n_init=10).fit(X)
            sil = silhouette_score(X, km.labels_)
            km_grid[k] = sil
            if sil > best_sil:
                best_k, best_sil = k, sil
        log("轮廓系数: " + ", ".join(f"k={k}:{v:.3f}" for k, v in km_grid.items())
            + f"；自动选 k={best_k}")

    km = KMeans(n_clusters=best_k, random_state=0, n_init=10).fit(X)
    labels = km.labels_
    df = df.copy()
    df["cluster"] = labels

    # 簇画像（标准化空间 z-score 均值，跨特征可比）
    Xz = pd.DataFrame(X, columns=feats)
    Xz["cluster"] = labels
    prof = Xz.groupby("cluster").mean()

    # 每簇代表场景：簇内到簇中心最近的样本
    reps = {}
    for c in range(best_k):
        mask = (labels == c)
        dist = np.linalg.norm(X[mask] - km.cluster_centers_[c], axis=1)
        reps[c] = df.loc[mask].iloc[int(np.argmin(dist))][ID_COL]

    out = df[[ID_COL, "cluster", SCORE_COL] + feats].copy()
    write_csv(out, DEFAULT_DATASET.parent / "scene_clusters.csv")

    prof_out = prof.copy()
    prof_out.insert(0, "representative", pd.Series(reps))
    write_csv(prof_out.reset_index().rename(columns={"index": "cluster"}),
              DEFAULT_DATASET.parent / "cluster_profiles.csv")

    # 簇规模与平均孤独分
    summary = df.groupby("cluster").agg(n=(ID_COL, "size"),
                                        mean_score=(SCORE_COL, "mean"))
    for c, row in summary.iterrows():
        log(f"  簇 C{c}: n={int(row['n'])}，平均孤独分={row['mean_score']:.2f}，代表={reps[c]}")

    # 出图（英文标签，规避中文字体）
    try:
        plt = make_plot()
        # 1) 簇×特征画像热力
        fig, ax = plt.subplots(figsize=(10, 4.5))
        im = ax.imshow(prof.to_numpy(), aspect="auto", cmap="RdBu_r",
                       vmin=-1.5, vmax=1.5)
        ax.set_xticks(range(len(feats)))
        ax.set_xticklabels(feats, rotation=45, ha="right", fontsize=8)
        ax.set_yticks(range(best_k))
        ax.set_yticklabels([f"C{c} (n={int((labels == c).sum())})"
                            for c in range(best_k)])
        fig.colorbar(im, ax=ax, label="mean z-score")
        ax.set_title("Cluster feature profiles (red = high, blue = low)")
        fig.tight_layout()
        fig.savefig(FIG_DIR / "cluster_profiles.png", dpi=140)
        plt.close(fig)

        # 2) PCA 投影散点，点大小按孤独分
        P = PCA(n_components=2, random_state=0).fit_transform(X)
        fig, ax = plt.subplots(figsize=(7, 5))
        for c in range(best_k):
            m = labels == c
            ax.scatter(P[m, 0], P[m, 1], s=30 + df.loc[m, SCORE_COL] * 12,
                       alpha=0.75, label=f"C{c}", edgecolor="white")
        ax.set_xlabel("PC1"); ax.set_ylabel("PC2")
        ax.legend(); ax.set_title("Scene clusters (PCA projection)")
        fig.tight_layout()
        fig.savefig(FIG_DIR / "cluster_scatter.png", dpi=140)
        plt.close(fig)
        log("已出图 Outputs/figures/cluster_profiles.png、cluster_scatter.png")
    except Exception as e:
        log(f"跳过图形输出（{type(e).__name__}），CSV 结果不受影响。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
