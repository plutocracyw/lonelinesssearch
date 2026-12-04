PsychoPy Demo项目
================

输入图片目录：
E:\dachuanglunwen\demo-images

本项目内容：
- images/：30张压缩后的实验图片
- image_manifest.csv：IMG编号与原始图片文件名映射
- pair_schedule.csv：15组A/B配对任务
- demo_contact_sheet.jpg：30张编号缩略图
- validation_report.txt：图片和配对检查结果
- results/：实验数据保存目录
- 02_run_psychopy_demo.py：PsychoPy本地实验程序

配对规则：
- 每位Demo受试者完成15组；
- 每组两张不同图片；
- 30张图片在本次Demo中各出现一次；
- 15组无重复无序图片组合；
- A/B位置随机；
- 随机种子：20261204

问卷流程：
基本信息 -> 指导语 -> A/B孤独感比较 -> 评价A图三个维度 -> 评价B图三个维度。
每完成5组出现休息提示。

注意：
这是本地Python版PsychoPy Demo。Pavlovia在线运行需要适配PsychoJS/JavaScript，
不能直接把Python脚本原样上传。
原始图片不会被修改。
