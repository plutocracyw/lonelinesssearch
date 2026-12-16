# 网页版图片评价问卷（web_survey）

面向实地施测的静态网页问卷。浏览器打开即可作答，不需要安装 PsychoPy 环境。

## 目录

| 文件 | 说明 |
| --- | --- |
| `index.html` | 问卷页面本体（HTML + JS + CSS 自包含） |
| `schedule.csv` | 离线配平排程表：每名受访者一段 40 组，保证每图每维度曝光 25–30 次 |
| `merge_csv.py` | 把回收的多份 CSV 合并成一张总表 |
| `results/` | 存放回收的各份 CSV 与合并总表（不入库） |

图片来自仓库根目录 `150-photos/`（`EXP001.jpg` … `EXP139.jpg`，共 139 张），页面用相对路径 `../150-photos/` 引用。

## 问卷流程

1. **基本信息**：问卷卷号由**系统自动分配**（多台设备共享同一发号队列，取下一个未用段号，1–329 对应排程表中的一段），受试者编号按卷号自动生成 `P001`…；再填年龄、性别、是否独自居住、社区活动便利程度。发号接口不可用时，页面回退为调查员手动填写卷号。
2. **指导语**：说明评价对象是场景感受，而非照片中的人物；调查员可协助点击但不代答。
3. **40 组成对比较**：按卷号从配平表取该段 40 组；段内组序与 A/B 左右随机打乱，单人 80 张照片互不重复。每组按该组预定的**一个维度**二选一，选完即进入下一组，不做五级评分。无法判断可跳过（记为缺失）。
4. 每完成 8 组休息一次；全部结束后预览并导出 CSV。

## 评价维度（7 个）

| 维度 key | 题干 | 附在题干下的解释词 |
| --- | --- | --- |
| `loneliness` 孤独感 | 哪个环境更容易让您感到孤独？ | 评价的是场景带给您的感受，而不是判断照片中的人物是否孤独。 |
| `safety` 感知安全感 | 哪个地方会觉得更安全？ | 想象独自在场景中停留时，是否感到安全。 |
| `friendliness` 氛围友善感 | 哪个地方更让您觉得自己在那里是受欢迎的？ | 场景氛围是否让自己感到受欢迎。 |
| `richness` 视觉丰富感 | 哪个地方看起来有更多不同的东西可看？ | 照片中可见的景物和空间要素是否多样。 |
| `vitality` 场景活力感 | 哪个地方更有日常活动的气息？ | 场景是否呈现出日常生活和活动的气息。 |
| `comfort` 停留舒适感 | 哪个地方会觉得更舒适？ | 想象在场景中停留时，是否感到舒适。 |
| `sociability` 感知社交友好性 | 哪个地方更适合大家停下来打个招呼或聊几句？ | 场景是否有利于人们自然地开展日常交往。 |

- 积极维度只呈现正向词，不并列负向表述。
- 配对与维度由离线配平表预定以保证全局覆盖；单人段内的答题顺序与左右位置随机打乱。

## 本地打开与自测

- **直接打开**：双击 `index.html` 即可在浏览器中作答。
- **起本地静态服务器**（推荐，路径行为与线上一致）：

  ```powershell
  cd D:\git\乱七八糟\大创
  py -3 -m http.server 8000
  # 浏览器访问 http://localhost:8000/web_survey/
  ```

## 部署到静态网站

问卷页面本身是静态文件；**自动发号**依赖仓库根目录的 Netlify Function `netlify/functions/assign.mjs`（站点级 Blobs 存已用卷号），**答卷在线收集**依赖 `netlify/functions/answers.mjs`（站点级 Blobs 存答卷）。在 Netlify 部署时函数随站点自动打包；换到不支持该函数的托管时，发号与在线收集接口不可用，页面自动回退手动填卷号、离线导出 CSV，不影响作答。

- 后台导出前，需在 Netlify 环境变量配置 `ANSWERS_EXPORT_TOKEN`（清单 / 导出 CSV 的访问令牌）；
- 确保 `web_survey/index.html` 与 `150-photos/` 的相对目录关系不变；
- 网站首页"开始填写问卷"按钮已指向 `web_survey/index.html`；
- 发号段数上限由函数读取 `schedule.csv` 自动统计（participant 去重计数），表有多少段就允许发多少份，重算排程表后无需手工同步函数。

## 分层配平排程表（多人覆盖用）

要保证 **139 张图 × 7 个维度，每个"图-维度"组合都被问到 25–30 次**，配对与维度由离线排程表预定，前端按卷号加载对应一段：

```powershell
cd image_study
py -3 make_pairs_balanced.py --target 27
# 输出 pair_schedule_balanced.csv，再复制为 web_survey/schedule.csv
# 字段：participant, trial, dimension, dimension_label, image_A, image_B
```

- 每个维度独立配平，贪心选取曝光最少的两张图；默认每张每维度曝光 27 次（`--target` 可调到 25–30）。
- 组装时保证**单人段内 80 张照片互不重复**，同维度在段内尽量分散。
- 表内每 40 组切给一名受访者；卷号 1–329 对应各段。
- 按 target=27 估算：总 13132 组，需约 **329 名**有效受访者才能跑满覆盖；份数不足时各单元曝光会相应低于目标。

## 数据回收与汇总

### 模式 A：在线自动提交（当前使用）

结束页把整份答卷（基本信息 + 40 行评价）一次性 POST 到本站 Netlify Function
`netlify/functions/answers.mjs`，按受试者编号存入站点级 Netlify Blobs，跨部署持久。

- 提交端点：`POST /.netlify/functions/answers`，body 为 `{ info, rows }`。
- 后台端点（`GET`，需环境变量 `ANSWERS_EXPORT_TOKEN` 令牌，避免公开下载人口学信息）：
  - `?action=status`：份数 / 总行数概览（公开，不含明细）；
  - `?action=list`：编号、行数、提交时间清单；
  - `?action=export`：导出合并好的 CSV（UTF-8 BOM，字段同下）。
- 同一编号重复提交会覆盖为最新一份；清空旧答卷时把函数里 `STORE_NAME` 版本号 +1。
- 函数不可达时，页面自动回退到模式 B。

### 模式 B：离线导出 CSV（兜底）

提交失败或接口不可用时沿用此模式：

1. 每份问卷结束页点"导出结果 CSV"，文件名形如 `P25944_2026-12-06-15-30-00.csv`。
2. 把所有回收的 CSV 放进 `web_survey/results/`。
3. 运行汇总脚本：

  ```powershell
  cd web_survey
  py -3 merge_csv.py
  # 输出 results/merged_results.csv，同受访者同试次重复时保留先出现的一条
  ```

### 输出字段

`participant_id, age, gender, living_alone, activity_convenience, trial, dimension, image_A, image_B, choice, timestamp`

- `dimension`：本组评价维度 key（见上表）。
- `choice`：`A` / `B` / `skip`。

## 待办（后续阶段）

- 练习试次：正式评价前加不计入数据的练习组，当前版本尚未加入。
- 覆盖复核：回收问卷后按 `participant_id` 汇总，核对每个"图-维度"组合是否达到 25–30 次，不足单元安排补测。
- 在线提交：已落地为本站 `answers` 函数 + Blobs；若迁移到不支持 Netlify 函数的托管，需替换为同等后端接口，否则回退离线 CSV。
