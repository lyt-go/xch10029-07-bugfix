#!/usr/bin/env python3
"""EP-490 / OFF-281 / PAT-613 场景的 HTTP 端到端核验脚本（仅用标准库）。

用法：先启动后端（cd backend && ./run.sh），然后：
    python3 scripts/verify_scenario_e2e.py
可用环境变量 SCENARIO_BASE 覆盖后端地址。脚本末尾会调用 /api/scenario/reset
把剧本恢复到“OFF-281 已落库但回包断开”的初始状态。
"""
import json
import os
import socket
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("SCENARIO_BASE", "http://127.0.0.1:8000").rstrip("/")
FAILS = []
CHECKS = 0


def check(name, cond, detail=""):
    global CHECKS
    CHECKS += 1
    mark = "PASS" if cond else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail and not cond else (f" ({detail})" if detail else "")))
    if not cond:
        FAILS.append(name)


def call(method, path, body=None, raw=False, headers=None):
    url = BASE + path
    data = None
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            text = resp.read().decode("utf-8")
            return resp.status, (text if raw else json.loads(text))
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8")
        try:
            parsed = json.loads(text)
        except Exception:
            parsed = {"_raw": text}
        return e.code, parsed


def raw_disconnect_post(path, body):
    """发完请求不等回包直接断开 TCP，模拟浏览器在收到回执前断开。"""
    payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
    sock = socket.create_connection(("127.0.0.1", 8000), timeout=5)
    req = (
        f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:8000\r\n"
        f"Content-Type: application/json\r\nContent-Length: {len(payload)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode("utf-8") + payload
    sock.sendall(req)
    # 不读取任何响应，直接断开
    sock.close()


# ── 0. 初始剧本状态 ─────────────────────────────────────────────
st, state = call("GET", "/api/scenario/state")
check("scenario state 200", st == 200)
reqs = {r["申请编号"]: r for r in state["abolition_requests"]}
check("seed OFF-281 exists", "OFF-281" in reqs)
check("seed OFF-282 exists", "OFF-282" in reqs)
check("OFF-281 original effective time", reqs["OFF-281"]["生效时间"] == "2026-12-04 09:12:05")
check("OFF-281 receipt no", reqs["OFF-281"]["回执编号"] == "RC-OFF-281")
check("OFF-282 has own receipt", reqs["OFF-282"]["回执编号"] == "RC-OFF-282")
plans = {p["方案编号"]: p for p in state["plans"]}
check("EP-490 seeded abolished", plans["EP-490"]["status"] == "已废止")
check("EP-491 seeded published", plans["EP-491"]["status"] == "已发布")
pubs = {p["发布编号"]: p for p in state["patrol_publications"]}
check("PAT-613 accepted on EP-490", pubs["PAT-613"]["status"] == "已受理" and pubs["PAT-613"]["采用方案编号"] == "EP-490")
check("PAT-614 accepted on EP-491", pubs["PAT-614"]["采用方案编号"] == "EP-491")
check("afternoon slot free initially", not [d for d in state["dispatch_records"] if d["发车时段"].endswith("15:00-16:00")])

# ── 1. 核心缺陷修复：通用动作接口不再 500，且回传回执 ────────────
st, res = call("POST", "/api/emergency_plan/5/actions", {"action": "废止方案"})
check("generic abolish action returns 200 (NameError fixed)", st == 200, f"status={st} body={res}")
check("generic abolish ok=true", res.get("ok") is True, str(res)[:200])
rcpt = res.get("receipt") or {}
check("generic click recovers OFF-281 receipt (row binding)", rcpt.get("申请编号") == "OFF-281", str(rcpt)[:200])
check("generic receipt is RC-OFF-281", rcpt.get("回执编号") == "RC-OFF-281")
check("generic receipt keeps original effective time", rcpt.get("废止生效时间") == "2026-12-04 09:12:05")
check("generic receipt names accepted plan EP-490", rcpt.get("方案编号") == "EP-490" and rcpt.get("受理方案", {}).get("方案编号") == "EP-490")
check("generic replay flag", rcpt.get("重试回放") is True)

# 其它动作也恢复正常（此前所有动作都在提交后 NameError）
st, res2 = call("POST", "/api/emergency_plan/3/actions", {"action": "提交审批"})
check("other module actions work (emergency_plan id3)", st == 200 and res2.get("ok") is True, str(res2)[:160])

# ── 2. 回执隔离：OFF-281 重试绝不返回 OFF-282 的回执 ────────────
st, r281 = call("GET", "/api/abolition-requests/OFF-281")
st, r282 = call("GET", "/api/abolition-requests/OFF-282")
check("GET OFF-281 receipt RC-OFF-281", r281["receipt"]["回执编号"] == "RC-OFF-281")
check("GET OFF-282 receipt RC-OFF-282", r282["receipt"]["回执编号"] == "RC-OFF-282")
check("two receipts keep distinct accepted times",
      r281["receipt"]["受理时间"] == "2026-12-04 09:12:05" and r282["receipt"]["受理时间"] == "2026-12-04 09:16:40")
st, retry = call("POST", "/api/abolition-requests", {"request_no": "OFF-281"})
check("POST replay OFF-281 ok", st == 200 and retry.get("ok") is True, str(retry)[:200])
check("replay returns RC-OFF-281 not RC-OFF-282", retry["receipt"]["回执编号"] == "RC-OFF-281")
check("replay effective time unchanged", retry["receipt"]["废止生效时间"] == "2026-12-04 09:12:05")
st, r282_after = call("GET", "/api/abolition-requests/OFF-282")
check("OFF-282 receipt untouched after OFF-281 retry", r282_after["receipt"]["回执编号"] == "RC-OFF-282")

# ── 3. 回包断开模拟与恢复 ───────────────────────────────────────
st, fault = call("POST", "/api/abolition-requests", {"request_no": "OFF-281", "fault": "drop"})
check("fault drop surfaces error to client (500)", st == 500, f"status={st}")
st, rec = call("GET", "/api/abolition-requests/OFF-281")
check("after drop, OFF-281 durable receipt recoverable", st == 200 and rec["receipt"]["回执编号"] == "RC-OFF-281")
check("after drop, effective time still original", rec["receipt"]["废止生效时间"] == "2026-12-04 09:12:05")

raw_disconnect_post("/api/abolition-requests", {"request_no": "OFF-281"})
import time as _t
_t.sleep(0.8)
st, rec2 = call("GET", "/api/abolition-requests/OFF-281")
check("raw socket disconnect: state still persisted & receipt intact",
      st == 200 and rec2["receipt"]["废止生效时间"] == "2026-12-04 09:12:05")

# ── 4. 巡查路线发布动作核对应急方案废止回执 ─────────────────────
st, gate = call("POST", "/api/patrol_route/5/actions", {"action": "发布方案"})
check("patrol publish on EP-490 returns business failure", st == 200 and gate.get("ok") is False, str(gate)[:220])
check("gate message cites RC-OFF-281", "RC-OFF-281" in gate.get("message", ""), gate.get("message", ""))
check("gate message cites effective time", "2026-12-04 09:12:05" in gate.get("message", ""))
check("gate suggests EP-491 alternative", "EP-491" in gate.get("message", ""), gate.get("message", ""))

st, gate2 = call("POST", "/api/patrol_route/5/actions", {"action": "发布方案", "plan_code": "EP-490"})
check("explicit EP-490 publish blocked too", gate2.get("ok") is False and "RC-OFF-281" in gate2.get("message", ""))

# 用废止方案登记派车也必须被拒
st, bad_disp = call("POST", "/api/dispatch-records", {
    "发车时段": "2026-12-04 15:00-16:00", "班组": "某错误班组", "方案编号": "EP-490"})
check("dispatch with abolished EP-490 rejected", bad_disp.get("ok") is False and "RC-OFF-281" in bad_disp.get("message", ""), str(bad_disp)[:200])

# ── 5. 另一个班组先用有效方案确认唯一剩余时段发车 ───────────────
st, disp = call("POST", "/api/dispatch-records", {
    "发车时段": "2026-12-04 15:00-16:00",
    "班组": "龙池巡查三班（何安班组）",
    "方案编号": "EP-491",
    "发布编号": "PAT-614",
})
check("other crew dispatch succeeds", st == 200 and disp.get("ok") is True, str(disp)[:220])
check("dispatch number is DSP-20261204-1500", disp.get("entry", {}).get("派车编号") == "DSP-20261204-1500", str(disp)[:220])

st, state = call("GET", "/api/scenario/state")
pubs = {p["发布编号"]: p for p in state["patrol_publications"]}
check("PAT-614 marked departed with dispatch no",
      pubs["PAT-614"]["status"] == "已发车" and pubs["PAT-614"]["派车编号"] == "DSP-20261204-1500")

# 同段第二份派车（PAT-613 班组抢先尝试）必须被唯一性拦截
st, dup = call("POST", "/api/dispatch-records", {
    "发车时段": "2026-12-04 15:00-16:00",
    "班组": "龙池巡查二班（杨巡班组）",
    "方案编号": "EP-491",
    "发布编号": "PAT-613",
})
check("second dispatch same slot rejected (uniqueness)", dup.get("ok") is False, str(dup)[:220])
check("conflict names real winner crew", "龙池巡查三班（何安班组）" in dup.get("message", ""), dup.get("message", ""))
check("conflict names existing dispatch", "DSP-20261204-1500" in dup.get("message", ""))

# ── 6. 恢复 PAT-613 办理并明确选择替代方案 ──────────────────────
st, resume = call("POST", "/api/patrol-publications/PAT-613/resume", {"alternative_plan_code": "EP-491"})
check("PAT-613 resume with EP-491 ok", resume.get("ok") is True, str(resume)[:220])
st, p613 = call("GET", "/api/patrol-publications/PAT-613")
item = p613["item"]
check("PAT-613 adopted plan switched to EP-491", item["采用方案编号"] == "EP-491", str(item)[:200])
check("PAT-613 original basis EP-490 preserved", item["原依据方案编号"] == "EP-490")
check("PAT-613 status 已改按替代方案", item["status"] == "已改按替代方案", item["status"])

# 接续后再尝试同段发车仍被时段唯一拦截
st, dup2 = call("POST", "/api/dispatch-records", {
    "发车时段": "2026-12-04 15:00-16:00",
    "班组": "龙池巡查二班（杨巡班组）",
    "方案编号": "EP-491",
    "发布编号": "PAT-613",
})
check("PAT-613 dispatch after resume still blocked by slot", dup2.get("ok") is False and "一份派车结果" in dup2.get("message", ""))

# 无效替代方案也要被拒
st, badalt = call("POST", "/api/patrol-publications/PAT-613/resume", {"alternative_plan_code": "EP-490"})
check("resume to abolished EP-490 rejected", badalt.get("ok") is False and "RC-OFF-281" in badalt.get("message", ""))

# ── 7. 废止前已发布巡查单的快照仍可查 ───────────────────────────
st, p601 = call("GET", "/api/patrol-publications/PAT-601")
snap = p601["item"]
check("PAT-601 still shows original plan EP-490", snap["原依据方案编号"] == "EP-490" and snap["采用方案编号"] == "EP-490")
check("PAT-601 handling time preserved", snap["办理时间"] == "2026-12-04 06:50:00", str(snap.get("办理时间")))
check("PAT-601 departure time preserved", snap["发车时间"] == "2026-12-04 07:20:00")

# ── 8. 核查结论三问 ─────────────────────────────────────────────
st, ans = call("GET", "/api/scenario/answers")
a = ans
check("ANSWER real dispatch crew = 何安三班",
      a["真实派车班组"] and a["真实派车班组"]["班组"] == "龙池巡查三班（何安班组）",
      json.dumps(a["真实派车班组"], ensure_ascii=False))
check("ANSWER real dispatch plan EP-491 / PAT-614",
      a["真实派车班组"]["方案编号"] == "EP-491" and a["真实派车班组"]["发布编号"] == "PAT-614")
check("ANSWER OFF-281 effective time",
      a["原废止生效时间"]["原废止生效时间"] == "2026-12-04 09:12:05" and a["原废止生效时间"]["申请编号"] == "OFF-281")
check("ANSWER earliest departed basis PAT-601/EP-490/06:50",
      a["最早已发车巡查原依据"]["发布编号"] == "PAT-601"
      and a["最早已发车巡查原依据"]["原依据方案编号"] == "EP-490"
      and a["最早已发车巡查原依据"]["办理时间"] == "2026-12-04 06:50:00",
      json.dumps(a["最早已发车巡查原依据"], ensure_ascii=False))

# ── 9. 重置 + 一键剧本可重复 ───────────────────────────────────
st, reset = call("POST", "/api/scenario/reset")
check("reset ok", reset.get("ok") is True)
st, state0 = call("GET", "/api/scenario/state")
check("reset clears afternoon dispatch",
      not [d for d in state0["dispatch_records"] if d["发车时段"].endswith("15:00-16:00")])
check("reset restores PAT-613 accepted EP-490",
      {p["发布编号"]: p for p in state0["patrol_publications"]}["PAT-613"]["status"] == "已受理")
st, played = call("POST", "/api/scenario/play")
trace = played["trace"]
check("play has 4 steps", len(trace) == 4)
check("play step1 OFF-281 replay same time",
      trace[0]["ok"] and trace[0]["effective_at"] == "2026-12-04 09:12:05" and trace[0]["replayed"] is True)
check("play step2 other crew dispatch", trace[1]["ok"] and trace[1]["dispatch_no"] == "DSP-20261204-1500")
check("play step3 PAT-613 alternative", trace[2]["ok"] and trace[2]["adopted_plan"] == "EP-491")
check("play step4 expected slot block", trace[3]["expected_blocked"] is True)
st, ans2 = call("GET", "/api/scenario/answers")
check("answers after play correct",
      ans2["真实派车班组"]["班组"] == "龙池巡查三班（何安班组）"
      and ans2["原废止生效时间"]["原废止生效时间"] == "2026-12-04 09:12:05"
      and ans2["最早已发车巡查原依据"]["原依据方案编号"] == "EP-490")

# 最终重置回初始待验状态
call("POST", "/api/scenario/reset")

print(f"\n共 {CHECKS} 项检查，失败 {len(FAILS)} 项")
if FAILS:
    print("失败项:", FAILS)
    sys.exit(1)
print("全部通过 ✅")
