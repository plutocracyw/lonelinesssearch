# 建模流水线 Makefile（Windows GNU Make，内置 cmd 执行）
# 在本目录 D:\git\乱七八糟\大创\Models 下执行：make <target>
# 先 make env 装好依赖；日常用 make demo / make real / make qc。

SHELL = cmd.exe
.SHELLFLAGS = /c
.RECIPEPREFIX = >

PY = .venv\Scripts\python.exe
SEG_PY = ..\语义分割\.venv\Scripts\python.exe
SEG_RUN = ..\语义分割\Codes\run_segmentation.py

.PHONY: help env demo real qc seg clean check-pairs

# 默认：打印帮助
help:
> chcp 65001 >nul
> @echo ===== Make targets =====
> @echo make env     建立/重建建模虚拟环境并安装依赖（首次或换机器用一次）
> @echo make demo     合成数据跑通 01-05 全流程（流程演示，禁止写入正式结论）
> @echo make real     真实数据跑 01-05（前置：Data\pairs.csv 已放好 + 分割 features.csv 存在）
> @echo make qc      仅对真实分割特征做 X 侧质控（脚本 06，不需要 y）
> @echo make seg      调用分割环境批量跑 Data\photos 的语义分割（--no-overlay，只出 CSV）
> @echo make clean    删除 demo 可再生成产物；保留真实 X 质控文件与真实分割特征
> @echo make help     显示本帮助

# 虚拟环境与依赖
env:
> chcp 65001 >nul
> py -3.12 -m venv .venv
> $(PY) -m pip install -U pip -i https://pypi.tuna.tsinghua.edu.cn/simple
> $(PY) -m pip install -r requirements_model.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
> $(PY) -c "import sklearn,pandas,scipy,matplotlib,joblib;print('ENV_OK')"

# 演示链路：合成 X + 合成 y，固定使用合成特征表保证主键一致
demo:
> chcp 65001 >nul
> $(PY) demo_make_synthetic.py
> $(PY) 01_pairing_to_score.py
> $(PY) 02_build_dataset.py --features Data\features_synthetic.csv
> $(PY) 03_classification_screen.py
> $(PY) 04_regression_main.py
> $(PY) 05_mechanism_explain.py
> $(PY) 07_cluster_scenes.py
> $(PY) 08_map_geojson.py
> $(PY) 09_predict_single.py
> @echo [done] demo finished. OUTPUTS ARE SYNTHETIC DATA, DO NOT USE FOR REAL CONCLUSIONS.

# 真实链路：02 不传 --features，自动读取分割包真实 features.csv
real: check-pairs
> chcp 65001 >nul
> $(PY) 01_pairing_to_score.py
> $(PY) 02_build_dataset.py
> $(PY) 03_classification_screen.py
> $(PY) 04_regression_main.py
> $(PY) 05_mechanism_explain.py
> $(PY) 07_cluster_scenes.py
> $(PY) 08_map_geojson.py
> $(PY) 09_predict_single.py
> @echo [done] real pipeline finished; see Outputs\.

check-pairs:
> if not exist Data\pairs.csv ( echo [ERROR] missing Data\pairs.csv: put questionnaire paired choices here & exit /b 1 )

# 仅客观特征 X 质控（不依赖 y）
qc:
> chcp 65001 >nul
> $(PY) 06_feature_qc.py

# 语义分割（上游 X 生成）；如需叠加图把 --no-overlay 去掉
seg:
> chcp 65001 >nul
> $(SEG_PY) $(SEG_RUN) --no-overlay

# 清理 demo 可再生产物；if exist 保证文件缺失不报错；不动真实分割输出
clean:
> chcp 65001 >nul
> if exist Data\pairs.csv del /q Data\pairs.csv
> if exist Data\features_synthetic.csv del /q Data\features_synthetic.csv
> if exist Outputs\loneliness_scores.csv del /q Outputs\loneliness_scores.csv
> if exist Outputs\dataset.csv del /q Outputs\dataset.csv
> if exist Outputs\data_report.txt del /q Outputs\data_report.txt
> if exist Outputs\metrics_classification.csv del /q Outputs\metrics_classification.csv
> if exist Outputs\model_metrics.csv del /q Outputs\model_metrics.csv
> if exist Outputs\predictions_oof.csv del /q Outputs\predictions_oof.csv
> if exist Outputs\best_svr.joblib del /q Outputs\best_svr.joblib
> if exist Outputs\mechanism_corr.csv del /q Outputs\mechanism_corr.csv
> if exist Outputs\mechanism_coefficients.csv del /q Outputs\mechanism_coefficients.csv
> if exist Outputs\robust_factors.csv del /q Outputs\robust_factors.csv
> if exist Outputs\figures del /q Outputs\figures\*.png
> @echo [clean] demo artifacts removed; X_features_qc.csv / x_qc_report.txt and real features.csv kept.
