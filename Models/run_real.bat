@echo off
chcp 65001 >nul
title Real data pipeline
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
echo [env] python = %PY%
rem 前置：真实 features.csv 已由语义分割生成；配对明细放到 Data\pairs.csv
echo === 01 BT 孤独评分（Data\pairs.csv）===
"%PY%" 01_pairing_to_score.py
echo. && echo === 02 合并分割特征与孤独分 ===
"%PY%" 02_build_dataset.py
echo. && echo === 03 分类算法筛选（对标论文 Table3）===
"%PY%" 03_classification_screen.py
echo. && echo === 04 SVR 回归主模型 ===
"%PY%" 04_regression_main.py
echo. && echo === 05 机制解释 ===
"%PY%" 05_mechanism_explain.py
echo.
pause
