# 语义分割代码交接（刘人源 → 王）

> 用途：给你搭预测模型提供 **X（客观视觉特征）**。你不用改算法，也不用训练分割模型；把照片丢进去就能拿到特征表。
> 当前 `Data\photos\` 里是 2 张 ADE20K 公开样例图，只用来验证环境，**不能用于建模**。

---

## 1. 这套东西是什么

用**现成的开源预训练模型**做批量特征提取，不是训练模型，CPU 就能跑，不需要显卡。

- 模型：`nvidia/segformer-b0-finetuned-ade-512-512`（SegFormer-B0 / ADE20K **150 类**），HuggingFace 开源权重约 15 MB，首次运行自动下载。
- 框架：HuggingFace `transformers`；原论文 SegFormer, NeurIPS 2021（NVlabs/SegFormer）。
- 输入：社区场景照片；输出：每张照片各类要素的**像素占比** + 分割着色图。
- 类别合并规则（ADE20K 150 类 → 11 个研究用大类）写在 `Codes\run_segmentation.py` 的 `GROUPS`，论文方法部分可直接引用，换模型只改这一处。

⚠️ **写论文方法时要注明口径差异**：Chen 2022 用 PSPNet / Cityscapes 19 类，Dai 2021 用 FCN-8s / ADE20K 151 类，我们这边是 **SegFormer-B0 / ADE20K 150 类**，三者不可直接比较数值。

---

## 2. 三步跑起来（Windows）

1. 装 Python **3.11 / 3.12 / 3.13**（安装时勾选 `Add Python to PATH`）。已有可跳过；3.14 也能跑，但部分依赖 wheel 偏少。
2. **双击 `第一次运行_装环境.bat`**（只跑一次）。会建 `.venv` 并下载 CPU 版 torch（约 200 MB），慢，耐心等；看到 `SETUP OK` 即完成。
3. **双击 `运行分割.bat`**。跑完 `Outputs\features.csv` 出现 2 行样例数据 = 环境正常。

命令行等价写法：

```powershell
cd <解压后的目录>
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r Codes\requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
.\.venv\Scripts\python.exe Codes\run_segmentation.py
```

其他可选参数：

```powershell
python Codes\run_segmentation.py --input Data\photos --out Outputs
python Codes\run_segmentation.py --no-overlay          # 只要 CSV，不出图，最快
python Codes\run_segmentation.py --model nvidia/segformer-b1-finetuned-ade-512-512   # 换更大模型，更慢
```

首次运行会下载模型权重；国内已默认走 `hf-mirror.com`，要走官方源就先设 `HF_ENDPOINT=https://huggingface.co`。

---

## 3. 换成真实照片

1. **删掉** `Data\photos\` 里的 `sample_*.jpg`（不删会混进结果）。
2. 把社区照片放进去，命名 `社区名_场景类型_序号_日期.jpg`，例如 `XX社区_休憩空间_01_20261108.jpg`。
3. 重跑 `运行分割.bat`。

**`photo_id` = 文件名去掉扩展名**，是两张表唯一的 join 键。问卷星导出的每一条照片评价记录**必须带同名 `photo_id` 列**，否则和特征表 join 不上（这是周二整合最容易卡住的地方）。场景类型口径以孙的腾讯文档为准。

---

## 4. 输出文件

| 文件 | 内容 | 你建模时 |
|---|---|---|
| `Outputs\features.csv` | 每张照片 12 个视觉指标，**主键 `photo_id`** | 直接当 X |
| `Outputs\class_ratio_long.csv` | 150 类逐类像素占比长表（`photo_id, class_id, class_name, group, pixel_count, ratio`） | 想自己重新组合街景要素特征时用 |
| `Outputs\overlays\*_overlay.png` | 原图 + 类别着色叠加图 | 汇报 PPT |
| `Outputs\overlays\legend.png` | 颜色图例 | 汇报 PPT |

CSV 是 `utf-8-sig`，Excel 双击不乱码。包里 `Outputs\features_格式样例_勿用于建模.csv` 和 `class_ratio_long_格式样例_勿用于建模.csv` 是**格式参考，不能用于建模**（只有 2 张公开样例图）；王第一次双击 `运行分割.bat` 后才会生成真正的 `features.csv`。字段含义见 `字段字典.csv`。

---

## 5. 和问卷表合并（示例）

```python
import pandas as pd
X = pd.read_csv("Outputs/features.csv", encoding="utf-8-sig")
survey = pd.read_csv("问卷星导出.csv", encoding="utf-8-sig")
df = survey.merge(X, on="photo_id", how="left", validate="many_to_one")
print(df["GVI"].isna().sum())   # 若为 0，说明全部对上了
```

成对比较题里一张照片通常以 `P01`/`P02` 这类编号出现，建模前用映射表把编号换成真实 `photo_id`。

---

## 6. ⚠️ 建模前必须知道的 4 个坑

1. **完全共线性**：`GVI … NATURE_OTHER` + `OTHER` 这 11 个比例列加起来**恰好 = 1**（`ENTROPY` 也是由同一组比例算出来的）。全部丢进线性模型会奇异，Ridge/Lasso 也会被干扰。**至少去掉一列**（建议把 `OTHER` 只当质控哨兵、不进模型），Pearson 相关 + VIF 先查一遍。
2. **样本量**：现在只有 10 张照片 → 10 个样本、12 个特征，`p > n`。论文那套「5 算法 10 折 CV」在小样本上跑不出可信结果，只能算**流程打样**；δ 阈值建议从 0.3 起扫，别照搬论文的 1.0。
3. **`OTHER` 是质量哨兵**：偏高说明照片可能是室内照或模型误判，先当质控条件筛掉，别当解释变量。
4. **系数方向反过来**：论文高分代表积极情绪，我们问卷问的是「哪张更容易让您感到孤独」，即 **H 高分 = 更孤独**。解释回归系数正负号时别照抄论文结论。

---

## 7. 局限（写论文 / 汇报时用得上）

- ADE20K 是通用场景数据集，**未针对国内老旧社区微调**，座椅、无障碍设施、老旧立面等识别偏弱。
- 拍摄视角、焦距、距离不统一会直接影响像素占比；建议固定拍摄高度与视角，或在论文中作为控制变量说明。
- 像素占比只是**客观视觉代理变量**，不等于主观感知；两者关系需要用问卷数据验证。
- 30 份问卷只能做探索性相关分析，**不能下因果结论**；中介效应、显著性和泛化能力在这个样本量下都不成立。

---

## 8. 开源出处

| 用途 | 仓库 / 模型 |
|---|---|
| 本包采用 | `nvidia/segformer-b0-finetuned-ade-512-512`（HuggingFace）、`huggingface/transformers`、SegFormer（`NVlabs/SegFormer`, NeurIPS 2021） |
| 可替换的更强模型 | `nvidia/segformer-b1~b5-finetuned-ade-512-512`、Mask2Former、mmsegmentation |
| 和问卷环节最贴近 | `whuyao/human-machine-adversarial`（Place Pulse 感知评分 + 分割，MIT） |

除第一行外**未在本机实测**，别对外说成"都跑通了"。
