# 社区场景孤独感知评价 · PsychoPy Demo

本目录是图片成对比较实验的**本地可运行 Demo**：每位受试者完成 15 组 A/B 成对比较，
每组先二选一"哪个环境更易感到孤独"，再分别对 A、B 两张照片各评 3 个维度（五级评分），
每 5 组休息一次，结果逐组写入 CSV。

## 一、运行环境

- PsychoPy 2026.2.5 独立 Bundle（自带 Python 3.10），本机路径：`D:\tools\psychopy\python.exe`
- 依赖已由 Bundle 自带，无需再用 pip 安装
- 中文字体：`C:\Windows\Fonts\msyh.ttc`（微软雅黑）

## 二、目录结构

| 路径 | 说明 |
| --- | --- |
| `02_run_psychopy_demo.py` | **主程序（以此为准）**，PIL 绘制中文 + 鼠标点击作答 |
| `02_run_psychopy_demo3.py` / `demo4.py` / `demoootd.py` | 历史版本，保留备查，未做本轮修复 |
| `images/` | Demo 用 30 张测试照片（IMG001–IMG030，jpg/png 混合） |
| `pair_schedule.csv` | 15 组 A/B 配对表（trial, image_A, image_B, file_A, file_B） |
| `image_manifest_demo.csv` | 测试图编号与本地原始照片的映射清单 |
| `make_pairs.py` | 配对表生成器：读图目录、随机洗牌、保证每张图出现一次、A/B 位置随机 |
| `validate_demo.py` | 离线校验：配对一致、图片存在、ID 无重复、流程文案齐全 |
| `results/` | 运行产物（结果 CSV + 诊断日志），已被 `.gitignore` 忽略，不进仓库 |
| `test_render_flip.py` | 渲染方向自测脚本（离屏抓帧，排查文字/图片倒置用） |

## 三、运行步骤

1. 确认 `images/` 内有 30 张图、`pair_schedule.csv` 为 15 组。
2. 用 Bundle 解释器启动主程序：

```powershell
D:\tools\psychopy\python.exe "D:\git\乱七八糟\大创\image_demo\original\02_run_psychopy_demo.py"
```

或在 PsychoPy 应用里 `File → Open` 打开主程序，按 F5 运行。

3. 弹窗填写基本信息 → 阅读指导语 → 依次完成 15 组；`results/` 下生成以受访者编号命名的 CSV 和诊断日志。

## 四、配对规则

- 每位受试者 15 组，每组两张不同图片；Demo 的 30 张图各出现一次；
- 无序配对不重复，A/B 左右位置随机；随机种子 `20261204`；
- 重新生成配对表：`python make_pairs.py`（可加 `--n 组数`）。

## 五、本轮已修复的显示问题

1. **中文文字上下颠倒**：Pillow 数组顶部行与 OpenGL 底部行方向相反，数组路径已做垂直翻转。
2. **场景图几乎全白**：uint8 0–255 数组被 PsychoPy 当作 -1～1 纹理解释，亮部被截断。
   现场景图直接传 PIL Image 对象；文字数组归一化到 0～1 float。
3. 中文字体通过 Pillow 预先绘制成透明图片，绕过 pyglet TextStim 的顶点缓冲区问题。

## 六、待对齐事项（不影响 Demo 跑通）

- 主程序基本信息目前为 6 项（编号、年龄、性别、是否独居、活动便利程度 5 档、居住年限）；
  讨论稿定稿为 4 项（年龄、性别、是否独居、活动方便程度 3 档），正式版前需对齐字段与选项。
- 当前 `images/` 为本地随机抽取的测试图；正式 150 张方案待照片筛选到位后再扩展（见第二步）。
