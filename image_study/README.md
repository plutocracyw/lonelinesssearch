# 社区场景孤独感知评价 · 正式版（150 张图片池）

在第一步 demo 基础上扩展的正式问卷：从统一的 150 张图片池中，为每名受试者抽取
15 组（30 张）做 A/B 成对比较，每组先二选一“哪个环境更易感到孤独”，再分别对
A、B 两张照片各评 3 个维度（五级评分），每 5 组休息一次，结果逐组写入 CSV。

## 一、运行环境

- PsychoPy 2026.2.5 独立 Bundle（自带 Python 3.10），本机路径：`D:\tools\psychopy\python.exe`
- 依赖由 Bundle 自带，无需 pip 安装
- 中文字体：`C:\Windows\Fonts\msyh.ttc`（微软雅黑）

## 二、目录结构

| 路径 | 说明 |
| --- | --- |
| `../150-photos/` | 压缩后的 150 张实验图（EXP001–EXP150，JPG，合计约 26MB），仓库根目录 |
| `02_run_psychopy_study.py` | **主程序（以此为准）**，PIL 绘制中文 + 鼠标点击作答 |
| `manifest_study.csv` | 图片溯源清单：编号、来源套目录、原文件名、原路径、原图哈希、原始/压缩分辨率与体积 |
| `pair_schedule.csv` | 本次默认配对表：15 组 A/B（trial, image_A, image_B, file_A, file_B） |
| `prepare_images.py` | 预处理脚本：读原图 → 压缩到长边 ≤1000px、JPEG q85 → 规范编号 → 写清单 |
| `make_pairs_study.py` | 配对表生成器：从 150 张池随机抽 30 张配 15 对，无序不重复、A/B 位置随机 |
| `validate_study.py` | 离线校验：图片池 150 张、清单连续、配对不重复且图片齐全、脚本文案与基本信息字段 |
| `check_render.py` | 离屏抓帧自测：渲染第一组双栏页面，确认文字正立、场景图彩色正常 |
| `results/` | 运行产物（结果 CSV + 诊断日志 + 抓帧图），已被 `.gitignore` 忽略，不进仓库 |

## 三、运行步骤

1. 确认 `150-photos/` 内有 150 张图、`pair_schedule.csv` 为 15 组（必要时先跑 `validate_study.py`）。
2. 用 Bundle 解释器启动主程序：

```powershell
D:\tools\psychopy\python.exe "D:\git\乱七八糟\大创\image_study\02_run_psychopy_study.py"
```

3. 弹窗填写基本信息 → 阅读指导语 → 依次完成 15 组；`results/` 下生成以受访者编号命名的 CSV 和诊断日志。

### 自动冒烟测试（无需人工点击）

```powershell
D:\tools\psychopy\python.exe "D:\git\乱七八糟\大创\image_study\02_run_psychopy_study.py" --auto
```

`--auto` 模式跳过基本信息弹窗、以默认测试信息自动作答（成对比较选 A、三维度取中间档 3），
用于端到端验证图片加载、渲染与 CSV 落表；人工施测时不要加该参数。抓帧自测：
`python check_render.py`，产物在 `results/render_check_study.png`。

## 四、图片预处理与溯源

- 原图位于仓库外的 `paring images/30-1 … 30-5`（959.6MB，**不进 Git**，已在 `.gitignore` 忽略）；
- `prepare_images.py` 将原图统一压缩到长边 ≤1000px、JPEG 质量 85，重命名为 EXP001–EXP150，输出到仓库根目录 `150-photos/`；
- 每张图的原图哈希、原文件名、原路径都记录在 `manifest_study.csv`，可回溯到原始照片；
- 重新生成压缩图与清单：`python prepare_images.py`（`--dry-run` 只统计不写图）。

## 五、配对规则

- 每名受试者 15 组、30 张，组内图片各不相同；无序配对不重复，A/B 左右位置随机；
- 默认随机种子 `20261205`；换受试者可用 `--participant 编号` 派生不同抽样；
- 重新生成配对表：`python make_pairs_study.py`（可加 `--n 组数`、`--seed 种子`、`--participant 编号`）。

## 六、基本信息（讨论稿定稿 4 项）

受访者编号（仅用于结果文件命名）、年龄、性别、是否独自居住、社区活动便利程度
（方便 / 一般 / 不太方便）；已移除 demo 中的“居住年限”字段。

## 七、待办（不阻塞本地跑通）

- **练习试次**：讨论稿建议正式数据前加非正式练习图，练习结果不录入 CSV；当前版本尚未加入。
- **多受试者抽样与覆盖均衡**：当前默认表为单人 15 组；正式施测需安排多名受试者，
  并控制 150 张图被评价次数尽量均衡（每人抽不同子集），配对表按受试者批量生成。
- **量表适老化**：三维度措辞与文字/图形化量表形式，需在预实验中检验老人是否容易理解。
