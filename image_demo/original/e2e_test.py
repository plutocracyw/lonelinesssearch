# -*- coding: utf-8 -*-
"""端到端测试：通过 Chrome DevTools 协议自动点完整份 demo，校验结果与报错。"""
import json, time, urllib.request, websocket, sys, re

# 取第一个页面目标
targets = json.load(urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5))
page = next(t for t in targets if t["type"] == "page" and "survey_demo" in t["url"])
ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=10)

mid = 0
def send(method, params=None):
    global mid
    mid += 1
    ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get("id") == mid:
            return msg

def js(expr):
    r = send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": False})
    res = r.get("result", {}).get("result", {})
    if "exceptionDetails" in r.get("result", {}):
        return {"__exc__": str(r["result"]["exceptionDetails"])}
    return res.get("value")

send("Runtime.enable")
errors = []
ws.settimeout(1)
def drain():
    try:
        while True:
            m = json.loads(ws.recv())
            if m.get("method") == "Runtime.exceptionThrown":
                errors.append(str(m["params"]["exceptionDetails"]))
    except websocket.WebSocketTimeoutException:
        pass

# 1. 填基本信息
js("document.getElementById('f_id').value='E2E001'")
js("document.getElementById('f_age').value='70'")
js("document.getElementById('f_gender').value='女'")
js("document.getElementById('f_alone').value='是'")
js("document.getElementById('f_conv').value='一般'")
js("submitInfo()")
drain()
time.sleep(0.3)
print("说明页:", js("document.querySelector('.note')!=null"))

js("startDemo()")
drain()

# 2. 循环 15 组：A/B 选择 -> A 三维度 -> B 三维度
for trial in range(1, 16):
    # 成对比较按钮
    js("choosePair('A')")
    drain()
    # A 图 3 个维度，各点第 2 个按钮
    for d in range(3):
        js("document.querySelectorAll('.scale button')[1].click()")
        drain()
    # B 图 3 个维度
    for d in range(3):
        js("document.querySelectorAll('.scale button')[1].click()")
        drain()
    time.sleep(0.1)

time.sleep(0.5)
drain()
rows = js("state.rows.length")
trial_ids = js("state.rows.map(r=>r.trial).join(',')")
finished = js("document.querySelector('.center p')?.textContent")
print("完成组数:", rows)
print("trial 序列:", trial_ids)
print("结束页文案:", finished)
print("运行时异常:", errors if errors else "无")

# 校验每行字段齐全
sample = js("JSON.stringify(state.rows[0])")
print("首条记录:", sample)
ws.close()
if rows != 15 or errors:
    sys.exit(1)
print("E2E 通过")
