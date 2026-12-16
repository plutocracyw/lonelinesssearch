# 平台二维码（供打印张贴）

| 文件 | 编码链接 | 用途 |
| --- | --- | --- |
| `qrcode-survey.png` | https://lonelinesssearch.netlify.app/web_survey/index.html | 问卷填写入口，现场发放给受访者扫码填写 |
| `qrcode-home.png` | https://lonelinesssearch.netlify.app/ | 平台首页（问卷入口、模型演示、实地相册） |

## 打印建议

- 黑白打印即可，二维码模块为深色 `#111827`、白底，勿反色。
- 张贴尺寸建议不小于 3 cm × 3 cm，保留四周白边，不要在码上压字或贴图。
- 链接为静态站点，无需登录；若站点域名变更，需重新生成二维码。

## 重新生成

```bash
python -m pip install qrcode pillow
python gen_qrcode.py
```

`gen_qrcode.py` 可按上面两个 URL 修改后重跑，产物默认输出到本目录。
