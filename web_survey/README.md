# 网页版图片评价问卷（web_survey）

面向实地施测的静态网页问卷。与 `image_study/` 下的 PsychoPy 版本题目、字段、评分口径完全一致，
区别是本版本用浏览器打开即可作答，不需要安装 PsychoPy 环境。

## 目录

| 文件 | 说明 |
| --- | --- |
| `index.html` | 问卷页面本体（HTML + JS + CSS 自包含） |
| `merge_csv.py` | 把回收的多份 CSV 合并成一张总表 |
| `results/` | 存放回收的各份 CSV 与合并总表（不入库） |

图片来自仓库根目录 `150-photos/`（`EXP001.jpg` … `EXP150.jpg`），页面用相对路径 `../150-photos/` 引用。

## 问卷流程

1. **基本信息**：受访者编号、年龄、性别、是否独自居住、社区活动便利程度。
2. **指导语**：说明评价对象是场景感受，而非照片中的人物；调查员可协助点击但不代答。
3. **15 组成对比较**：每组同时展示照片 A、B，二选一判断"哪个环境更容易感到孤独"；无法判断可跳过（记为缺失）。
4. **三维度五级评分**：选完后分别对 A、B 各评三项——
   - 活力感—冷清感
   - 社交友好性—社交不友好性
   - 氛围友善感—冷漠感
   - 1 分积极、5 分消极，分越高越消极。
5. 每完成 5 组休息一次；全部结束后预览并导出 CSV。

## 本地打开与自测

- **直接打开**：双击 `index.html` 即可在浏览器中作答（同目录相对图片可正常加载）。
- **起本地静态服务器**（推荐，路径行为与线上一致）：

  ```powershell
  cd D:\git\乱七八糟\大创
  py -3 -m http.server 8000
  # 浏览器访问 http://localhost:8000/web_survey/
  ```

## 部署到静态网站

本页面是纯静态文件，可直接放到任意静态托管（GitHub Pages、课题组静态服务器等）：

- 确保 `web_survey/index.html` 与 `150-photos/` 的相对目录关系不变；
- 网站首页"填写问卷"按钮已指向 `web_survey/index.html`。

## 数据回收与汇总

> 纯静态网页**没有后端，不能自动把多人结果存到服务器**。当前做法：每位受访者结束后导出一份 CSV，由调查员统一收回，再离线合并。

1. 每份问卷结束页点"导出结果 CSV"，文件名形如 `P001_2026-12-05-14-30-00.csv`。
2. 把所有回收的 CSV 放进 `web_survey/results/`。
3. 运行汇总脚本：

  ```powershell
  cd web_survey
  py -3 merge_csv.py
  # 输出 results/merged_results.csv，同受访者同试次重复时保留先出现的一条
  ```

### 输出字段（与 PsychoPy 版一致）

`participant_id, age, gender, living_alone, activity_convenience, trial, image_A, image_B, choice_more_lonely, A_vitality_coldness, A_social_friendliness, A_atmosphere_warmth, B_vitality_coldness, B_social_friendliness, B_atmosphere_warmth, timestamp`

## 待办（后续阶段）

- 练习试次：讨论稿要求正式评价前有不计入数据的练习组，当前版本尚未加入。
- 多人均衡抽样：当前为固定 15 组配对表；多人实测时需按受访者编号派生不同子集，保证 150 张图都被多次评价。
- 在线提交：若需要网页直接把结果存入后台，需后续接后端接口/数据库（远期 Django + MySQL 平台）。
