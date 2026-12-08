# -*- coding: utf-8 -*-
"""
08 生成地图演示用 GeoJSON：读取场景聚类/分数表，赋示意坐标，输出站点静态 GeoJSON。

注意：坐标为演示用合成网格点位，**非真实 GPS**；真实落地需替换为场景实测坐标。
TODO：接入现场采集的场景经纬度后，替换下方示意网格坐标生成逻辑。
输出：web_survey/model_demo/scenes.geojson
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from common import (OUT_DIR, BASE_DIR, ID_COL, SCORE_COL,
                    log, read_csv_safe)

OUT_GEOJSON = BASE_DIR.parent / "web_survey" / "model_demo" / "scenes.geojson"
CENTER_LON, CENTER_LAT = 117.166, 39.103      # 示意住区中心（天津，非真实点位）
COLS, ROWS = 8, 5
LON_STEP, LAT_STEP = 0.0013, 0.0011
FEAT_SHOW = ["GVI", "BVI", "ROAD", "VEHICLE", "PERSON", "SEAT", "FACILITY", "WATER"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(OUT_DIR / "scene_clusters.csv"))
    args = ap.parse_args()

    df = read_csv_safe(Path(args.data))
    if df.empty:
        log("缺少场景表（先跑 07 聚类或 02 建数据集）。")
        return 1
    if "cluster" not in df.columns:
        df["cluster"] = -1
    df = df.sort_values(ID_COL).reset_index(drop=True)

    rng = np.random.default_rng(20261208)
    features = []
    for i, row in df.iterrows():
        r, c = divmod(i, COLS)
        lon = CENTER_LON + c * LON_STEP + rng.uniform(-0.0003, 0.0003)
        lat = CENTER_LAT + r * LAT_STEP + rng.uniform(-0.0003, 0.0003)
        props = {
            "photo_id": row[ID_COL],
            "score": round(float(row[SCORE_COL]), 2),
            "cluster": int(row["cluster"]),
            "features": {f: round(float(row[f]) * 100, 1)
                         for f in FEAT_SHOW if f in df.columns},
        }
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
            "properties": props,
        })

    collection = {"type": "FeatureCollection", "features": features}
    OUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_GEOJSON.write_text(json.dumps(collection, ensure_ascii=False, indent=2),
                           encoding="utf-8")
    log(f"写出 {OUT_GEOJSON.relative_to(BASE_DIR.parent)}（{len(features)} 个示意点位）。")
    log("坐标为合成演示点位，真实落地前须替换为实测 GPS。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
