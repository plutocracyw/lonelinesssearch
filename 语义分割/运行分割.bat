@echo off
chcp 65001 >nul
title Run - Semantic Segmentation
cd /d "%~dp0"
echo.
echo  ==========================================================
echo   Community Scene Segmentation - feature extraction
echo  ==========================================================
echo.
if not exist ".venv\Scripts\python.exe" (
  echo  [ERROR] Environment not ready.
  echo  Please run the SETUP .bat file first (the other .bat in this folder).
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "Codes\run_segmentation.py"
if errorlevel 1 (
  echo.
  echo  [ERROR] Segmentation failed. See the message above.
  echo  Common cause: no photos in Data\photos, or model download blocked.
  pause
  exit /b 1
)
echo.
echo  Done. Results are in the Outputs folder:
echo    features.csv            <- use this as X for your prediction model
echo    class_ratio_long.csv    150-class pixel ratio detail
echo    overlays\               colour masks + legend (for slides)
echo.
pause
