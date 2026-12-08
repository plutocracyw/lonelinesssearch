# 预测模型流水线（Models）

从成对比较评分到回归预测、机制解释的建模流程。当前可用**合成数据**打通全链路并出演示图表；真实问卷与分割特征到位后，替换 `Data/` 下对应文件即可走 `real` 流程，脚本无需改动。

> 演示批次为合成数据、小样本，存在过拟合，指标与因子仅用于验证链路和展示效果，**不作为正式研究结论**。

## 运行

```powershell
# 一键演示（合成数据跑通 01→05）
.\run_demo.bat
# 或在 GNU Make 下：make demo

# 真实数据流程（前置：Data\pairs.csv + 分割 Outputs/features.csv）
.\run_real.bat   # 或 make real
```

虚拟环境：`.venv\Scripts\python.exe`；依赖见 `requirements_model.txt`（scikit-learn / pandas / numpy / scipy / matplotlib / xgboost / shap）。

## 流水线

| 步骤 | 脚本 | 作用 |
| --- | --- | --- |
| 数据 | `demo_make_synthetic.py` | 生成合成配对 `Data/pairs.csv` 与特征 `Data/features_synthetic.csv` |
| 01 | `01_pairing_to_score.py` | Bradley-Terry 把成对比较转为 0–10 孤独分（越高越孤独） |
| 02 | `02_build_dataset.py` | 合并特征与评分、质控、派生特征、特征选择，产出建模宽表 |
| 03 | `03_classification_screen.py` | 上下分位二分类，KNN/RF/NB/LR/SVM 交叉验证对比 |
| 04 | `04_regression_main.py` | SVR(RBF) 回归主模型 + Linear/Ridge/Lasso/KNN/RF/XGBoost 基线对照，输出 OOF 预测与落盘模型 |
| 05 | `05_mechanism_explain.py` | 相关 + 正则化系数 + RF/SHAP 重要性筛稳健因子；SHAP 全局权重与分箱局部依赖拐点 |
| 06 | `06_feature_qc.py` | 仅对客观特征 X 做质控（不需要 y） |
| 07 | `07_cluster_scenes.py` | 无监督聚类场景类型，输出簇标签、特征画像与 PCA 投影 |
| 08 | `08_map_geojson.py` | 汇总分数/簇标签生成地图演示 GeoJSON（示意坐标，非真实 GPS） |

## 产物（`Outputs/`）

| 文件 | 内容 |
| --- | --- |
| `loneliness_scores.csv` | 每张图 BT 孤独分、胜负场次、胜率 |
| `dataset.csv` | 建模宽表（特征 + 目标 + 质控标记） |
| `metrics_classification.csv` | 五分类算法 Acc/F1/AUC 均值±标准差 |
| `model_metrics.csv` | 各回归模型 R²/RMSE/MAE |
| `predictions_oof.csv` | 主模型 SVR 的 OOF 观测/预测对照 |
| `mechanism_corr.csv` | 特征与孤独分 Pearson/Spearman 相关及显著性 |
| `mechanism_coefficients.csv` | 相关、正则化系数、RF/SHAP 重要性与稳健命中次数 |
| `robust_factors.csv` | 三法命中 ≥2 的稳健因子 |
| `scene_clusters.csv` | 每图簇标签 + 孤独分 + 特征（07 聚类） |
| `cluster_profiles.csv` | 各簇特征 z-score 均值与代表场景 |
| `best_svr.joblib` | 全量拟合的主模型（含特征列），供新图预测 |

### 演示图表（`Outputs/figures/`）

| 图 | 对应步骤 | 内容 |
| --- | --- | --- |
| `score_distribution.png` | 01 | 孤独分分布直方图 |
| `score_top_bottom.png` | 01 | 最孤独 / 最疗愈 Top8 榜单 |
| `classifier_comparison.png` | 03 | 五分类算法 Acc/F1/AUC 对比 |
| `regression_obs_vs_pred.png` | 04 | SVR 观测值 vs OOF 预测散点（含 y=x 参考线） |
| `regression_metrics.png` | 04 | 各模型 R² / RMSE 对比 |
| `mechanism_coef.png` | 05 | 特征与孤独分相关方向（红=抬高孤独，绿=缓解） |
| `shap_global.png` | 05 | SHAP 全局特征重要性（mean\|SHAP\|，颜色按相关方向） |
| `threshold_effect.png` | 05 | Top 特征分箱局部依赖曲线，虚线标最陡变化区间（阈值拐点演示） |
| `cluster_profiles.png` | 07 | 簇×特征画像热力图 |
| `cluster_scatter.png` | 07 | 聚类 PCA 投影散点（点大小随孤独分） |

图内标签均为英文，规避不同机器中文字体缺失导致的乱码；正式汇报如需中文图，可在脚本绘图段替换标签。

## 空间分布地图（站点演示页）

`08_map_geojson.py` 把分数与簇标签写成 `web_survey/model_demo/scenes.geojson`，由站点页 `web_survey/model_demo/map.html`（Leaflet）读取：点位按孤独分红—绿上色、半径随分值增大，叠加热力层，弹窗显示簇标签与主要特征占比。GeoJSON 中的坐标为**合成示意网格**，非真实 GPS；真实落地须替换为场景实测坐标。

## 口径说明

- 目标 `score0_10`：0–10，**越高越容易引发孤独感**；机制项系数/相关为正 = 抬高孤独，为负 = 缓解（疗愈）。
- 小样本（n<40）回归用留一法 LOOCV；分类按上下分位切两类、剔除中间样本。
- 机制层为关联分析，不做因果结论；稳健因子需真实数据扩样后复核。
