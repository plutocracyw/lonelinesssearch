@echo off
chcp 65001 >nul
title Demo pipeline (synthetic data, workflow dry-run only)
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
echo [env] python = %PY%
echo === [demo] 生成合成数据 ===
"%PY%" demo_make_synthetic.py
echo. && echo === 01 BT 孤独评分 ===
"%PY%" 01_pairing_to_score.py
echo. && echo === 02 合并与质控（demo 用合成特征表，保证 photo_id 与 pairs 一致）===
"%PY%" 02_build_dataset.py --features Data\features_synthetic.csv
echo. && echo === 03 分类算法筛选 ===
"%PY%" 03_classification_screen.py
echo. && echo === 04 SVR 回归主模型 ===
"%PY%" 04_regression_main.py
echo. && echo === 05 机制解释 ===
"%PY%" 05_mechanism_explain.py
echo. && echo === 07 场景聚类 ===
"%PY%" 07_cluster_scenes.py
echo. && echo === 08 地图 GeoJSON ===
"%PY%" 08_map_geojson.py
echo. && echo === 09 单图预测与局部 SHAP ===
"%PY%" 09_predict_single.py --plots 8
echo.
echo 全部流程结束，产物见 Outputs\。本批次为合成数据，禁止写入正式结论。
pause
