# -*- coding: utf-8 -*-
"""
01 配对比较明细 -> Bradley-Terry 孤独感评分（主）；TrueSkill 为可选对照。

输入 pairs.csv（utf-8-sig）必备列：
    photo_a, photo_b, winner
        winner: a / A / a更孤独 -> photo_a 更孤独；
                b / B            -> photo_b 更孤独；
                tie / equal / 0 / 平票 -> 持平(0.5:0.5)
    可选列 subject_id（被试编号，仅记录不参与打分）
输出 Outputs/loneliness_scores.csv：
    photo_id, bt_mu, score0_10, wins, losses, ties, games, win_rate, ts_mu(可选)
口径：score0_10 = 0~10 标准化孤独分，分越高越容易引发孤独感（与论文“积极情绪高分”方向相反）。

用法：
    python 01_pairing_to_score.py
    python 01_pairing_to_score.py --pairs Data/pairs.csv --out Outputs/loneliness_scores.csv
"""
from __future__ import annotations
import argparse
import numpy as np
import pandas as pd
from collections import defaultdict
from common import (DATA_DIR, OUT_DIR, FIG_DIR, DEFAULT_PAIRS, DEFAULT_SCORES,
                    ID_COL, MU_COL, SCORE_COL, log, read_csv_safe, write_csv, make_plot)


def normalize_winner(raw: str) -> str:
    s = str(raw).strip().lower()
    if s in ("a", "a更孤独", "a 更孤独", "1", "photo_a"):
        return "a"
    if s in ("b", "b更孤独", "b 更孤独", "2", "photo_b"):
        return "b"
    return "tie"


def bradley_terry(pairs: pd.DataFrame, tol: float = 1e-8, max_iter: int = 3000) -> dict:
    """Hunter(2004) 乘子迭代解 BT 模型。

    能力参数用正尺度 w（而非对数 mu）做乘子更新，每步按几何均值归一，
    避免在对数尺度上套胜率公式导致指数发散；返回 mu = log(w)，mean(mu)=0。
    """
    nodes = sorted(set(pairs["photo_a"]).union(set(pairs["photo_b"])))
    idx = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    wins = np.zeros(n)
    games = np.zeros(n)
    # n_ij 对称对比次数矩阵
    cnt = np.zeros((n, n))
    for _, r in pairs.iterrows():
        a, b = idx[r["photo_a"]], idx[r["photo_b"]]
        w = normalize_winner(r["winner"])
        games[a] += 1
        games[b] += 1
        cnt[a, b] += 1
        cnt[b, a] += 1
        if w == "a":
            wins[a] += 1.0
        elif w == "b":
            wins[b] += 1.0
        else:
            wins[a] += 0.5
            wins[b] += 0.5

    # 先验平滑：每张图计 0.5 个虚拟胜，避免小样本下胜率为 0/1 导致边界发散
    wins += 0.5
    w = np.ones(n)
    for _ in range(max_iter):
        w_new = w.copy()
        for i in range(n):
            if games[i] == 0:
                continue
            denom = 0.0
            for j in range(n):
                if i != j and cnt[i, j] > 0:
                    denom += cnt[i, j] * w[i] / (w[i] + w[j])
            if denom > 0:
                w_new[i] = wins[i] / denom
        # 几何均值归一：乘积能力 = 1，消除整体尺度漂移
        log_w = np.log(w_new)
        w_new = np.exp(log_w - log_w.mean())
        if np.max(np.abs(np.log(w_new / w))) < tol:
            w = w_new
            break
        w = w_new
    mu = np.log(w)
    return {nodes[i]: float(mu[i]) for i in range(n)}


def trueskill_optional(pairs: pd.DataFrame) -> dict | None:
    """可选 TrueSkill 对照；未安装库则返回 None，不影响主流程。"""
    try:
        from trueskill import Rating, rate_1vs1
    except Exception:
        log("未安装 trueskill（pip install trueskill），跳过 TrueSkill 对照列。")
        return None
    ratings: dict[str, Rating] = defaultdict(Rating)
    for _, r in pairs.iterrows():
        a, b = r["photo_a"], r["photo_b"]
        w = normalize_winner(r["winner"])
        if w == "a":
            ratings[a], ratings[b] = rate_1vs1(ratings[a], ratings[b])
        elif w == "b":
            ratings[b], ratings[a] = rate_1vs1(ratings[b], ratings[a])
        else:
            ratings[a], ratings[b] = rate_1vs1(ratings[a], ratings[b], drawn=True)
    return {k: float(v.mu) for k, v in ratings.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default=str(DEFAULT_PAIRS))
    ap.add_argument("--out", default=str(DEFAULT_SCORES))
    args = ap.parse_args()

    pairs = read_csv_safe(__import__("pathlib").Path(args.pairs))
    if pairs.empty:
        log(f"找不到配对明细 {args.pairs}。")
        log("模板列: photo_a,photo_b,winner[,subject_id]；a/b 表示哪张更孤独，tie 表示平票。")
        return 1
    need = {"photo_a", "photo_b", "winner"}
    if not need.issubset(pairs.columns):
        log(f"pairs.csv 缺列 {need - set(pairs.columns)}；现有列: {list(pairs.columns)}")
        return 1
    pairs = pairs.dropna(subset=["photo_a", "photo_b", "winner"]).reset_index(drop=True)
    log(f"读取配对 {len(pairs)} 条，涉及 {len(set(pairs.photo_a)|set(pairs.photo_b))} 张照片。")

    mu = bradley_terry(pairs)
    ts = trueskill_optional(pairs)

    recs = []
    for pid, m in mu.items():
        sub = pairs[(pairs.photo_a == pid) | (pairs.photo_b == pid)]
        # 胜=被选为更孤独，负=未被选中，平=tie
        wins = losses = ties = 0
        for _, r in sub.iterrows():
            wn = normalize_winner(r.winner)
            if wn == "tie":
                ties += 1
            elif (wn == "a" and r.photo_a == pid) or (wn == "b" and r.photo_b == pid):
                wins += 1
            else:
                losses += 1
        games = wins + losses + ties
        recs.append({
            ID_COL: pid, MU_COL: m,
            "wins": wins, "losses": losses, "ties": ties, "games": games,
            "win_rate": round(wins / games, 4) if games else np.nan,
            "ts_mu": ts.get(pid) if ts else np.nan,
        })
    df = pd.DataFrame(recs)

    # 0~10 线性标准化（越高越孤独）；若全相同则给 5.0
    lo, hi = df[MU_COL].min(), df[MU_COL].max()
    if hi - lo < 1e-9:
        df[SCORE_COL] = 5.0
    else:
        df[SCORE_COL] = ((df[MU_COL] - lo) / (hi - lo) * 10).round(4)
    df = df.sort_values(SCORE_COL, ascending=False).reset_index(drop=True)

    # 排序结果预览：最孤独 Top5 / 最不孤独 Top5
    log("孤独分 Top5（最易引发孤独）:")
    print(df.head(5)[[ID_COL, SCORE_COL, "games"]].to_string(index=False))
    log("低孤独 Top5（最疗愈）:")
    print(df.tail(5)[[ID_COL, SCORE_COL, "games"]].to_string(index=False))

    write_csv(df, __import__("pathlib").Path(args.out))

    # 演示图表：孤独分分布直方图 + 高/低孤独 Top 榜单（英文标签，规避中文字体）
    try:
        plt = make_plot()
        # 1) 分布直方图
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.hist(df[SCORE_COL], bins=12, color="#2e6fb7", alpha=0.85, edgecolor="white")
        ax.set_xlabel("Loneliness score (0-10, higher = lonelier)")
        ax.set_ylabel("Number of photos")
        ax.set_title("Distribution of BT loneliness scores")
        fig.tight_layout()
        fig.savefig(FIG_DIR / "score_distribution.png", dpi=140)
        plt.close(fig)

        # 2) Top8 最孤独 / Bottom8 最疗愈
        top = df.head(8).iloc[::-1]
        bot = df.tail(8)
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
        axes[0].barh(top[ID_COL], top[SCORE_COL], color="#c0392b", alpha=0.85)
        axes[0].set_title("Top 8 loneliest scenes")
        axes[0].set_xlabel("score")
        axes[1].barh(bot[ID_COL], bot[SCORE_COL], color="#27ae60", alpha=0.85)
        axes[1].set_title("Top 8 most comforting scenes")
        axes[1].set_xlabel("score")
        for ax in axes:
            ax.tick_params(axis="y", labelsize=8)
        fig.tight_layout()
        fig.savefig(FIG_DIR / "score_top_bottom.png", dpi=140)
        plt.close(fig)
        log("已出图 Outputs/figures/score_distribution.png、score_top_bottom.png")
    except Exception as e:
        log(f"跳过图形输出（{type(e).__name__}），CSV 结果不受影响。")

    log("提示：每张图建议参与 ≥10 次配对，评分才稳定；未参与任何配对的照片不会出现在表中。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
