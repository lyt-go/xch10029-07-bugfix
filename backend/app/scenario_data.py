"""废止回执 / 巡查发布 / 发车派车的固定剧本数据。

所有编号（EP-490、OFF-281、PAT-613 等）是同一条故障链路的业务锚点：

- EP-490：2026-12-04 09:12:05 由 OFF-281 废止生效，回执 RC-OFF-281；
  OFF-282 是同一方案的第二笔废止请求，持有独立回执 RC-OFF-282。
- PAT-601：废止前（06:50 办理 / 07:20 发车）已发布的巡查单，
  其当时采用 EP-490 的依据以快照保留，永久可查。
- PAT-613：08:40 取得巡查发布受理、尚未出发，原依据 EP-490；
  废止生效后不得继续采用，可明确改按仍有效的替代方案 EP-491 接续。
- PAT-614：另一个班组（龙池巡查三班·何安班组）09:20 用 EP-491 申请
  当天唯一剩余发车时段 2026-12-04 15:00-16:00，并率先登记派车结果。
"""
from __future__ import annotations

# 剧本固定时钟（所有“原结果/生效时间”都以这些落库值为准，重试不得改变）
DAY = "2026-12-04"
SLOT_AFTERNOON = f"{DAY} 15:00-16:00"
OFF281_ACCEPTED_AT = f"{DAY} 09:12:05"
OFF281_EFFECTIVE_AT = f"{DAY} 09:12:05"
OFF282_ACCEPTED_AT = f"{DAY} 09:16:40"
PAT601_HANDLED_AT = f"{DAY} 06:50:00"
PAT601_DEPARTED_AT = f"{DAY} 07:20:00"
PAT613_ACCEPTED_AT = f"{DAY} 08:40:00"
PAT614_ACCEPTED_AT = f"{DAY} 09:20:00"

EP490_CODE = "EP-490"
EP491_CODE = "EP-491"
OFF281_NO = "OFF-281"
OFF282_NO = "OFF-282"
RC_OFF281 = "RC-OFF-281"
RC_OFF282 = "RC-OFF-282"
PAT601_NO = "PAT-601"
PAT613_NO = "PAT-613"
PAT614_NO = "PAT-614"
SLOT_MORNING = f"{DAY} 07:00-08:00"
DSP_MORNING = "DSP-20261204-0700"
DSP_AFTERNOON = "DSP-20261204-1500"

CREW_EARLIEST = "龙池巡查一班（林巡班组）"
CREW_PAT613 = "龙池巡查二班（杨巡班组）"
CREW_OTHER = "龙池巡查三班（何安班组）"

HP_LONG = "HP-25006"
ROUTE_LONG_NAME = "龙池白沙河巡查线"

EP490_PLAN: dict = {
    "id": 5,
    "status": "已废止",
    "pending": False,
    "abnormal": False,
    "方案编号": EP490_CODE,
    "方案名称": "龙池白沙河滑坡应急巡查方案（EP-490）",
    "关联隐患点": HP_LONG,
    "适用灾种": "滑坡",
    "响应级别": "Ⅲ级",
    "指挥长": "马指挥",
    "撤离路线": "沿白沙河右岸便道向龙池镇安置点撤离",
    "安置点": "龙池镇文体广场",
    "编制日期": "2026-11-22",
    "备注说明": "OFF-281 废止生效（回执 RC-OFF-281）；废止前已发车巡查单仍按当时快照可查",
    "废止申请编号": OFF281_NO,
    "废止回执编号": RC_OFF281,
    "废止生效时间": OFF281_EFFECTIVE_AT,
    "废止时间": OFF281_EFFECTIVE_AT,
}

EP491_PLAN: dict = {
    "id": 6,
    "status": "已发布",
    "pending": False,
    "abnormal": False,
    "方案编号": EP491_CODE,
    "方案名称": "龙池白沙河滑坡替代巡查方案（EP-491）",
    "关联隐患点": HP_LONG,
    "适用灾种": "滑坡",
    "响应级别": "Ⅲ级",
    "指挥长": "孙指挥",
    "撤离路线": "经龙池隧道出口绕行至白沙河大桥集结",
    "安置点": "龙池中学操场",
    "编制日期": DAY,
    "备注说明": "EP-490 废止后仍有效的替代方案，巡查发布可明确选择本方案接续",
}

HAZARD_LONG: dict = {
    "id": 6,
    "status": "监测中",
    "pending": False,
    "abnormal": True,
    "隐患点编号": HP_LONG,
    "灾害类型": "滑坡",
    "地理位置": "四川省成都市都江堰市龙池镇白沙河",
    "威胁对象": "龙池社区沿线居民36户112人及两个巡查班组",
    "风险等级": "高",
    "登记人": "杨巡",
    "登记日期": "2026-11-20",
    "备注说明": "白沙河左岸缓坡雨后开裂，龙池巡查线每日两班，发车时段需逐段核对",
}

PATROL_ROUTE_LONG: dict = {
    "id": 5,
    "status": "待执行",
    "pending": True,
    "abnormal": False,
    "路线名称": ROUTE_LONG_NAME,
    "途经隐患点": HP_LONG,
    "巡查周期": "每日两班",
    "巡查内容": "白沙河左岸裂缝测量、坡体巡视、发车时段与应急方案回执核对",
    "负责人": "杨巡",
    "最近巡查": DAY,
    "下次巡查": DAY,
    "采用方案编号": EP490_CODE,
    "备注说明": "发布方案动作须核对 EP-490 废止回执；当天唯一剩余发车时段为 15:00-16:00",
}


def _accepted_plan_snapshot() -> dict:
    return {
        "方案编号": EP490_CODE,
        "方案名称": EP490_PLAN["方案名称"],
        "关联隐患点": HP_LONG,
        "适用灾种": "滑坡",
        "响应级别": "Ⅲ级",
        "指挥长": "马指挥",
    }


SCENARIO_ABOLITION_REQUESTS: list[dict] = [
    {
        "id": 1,
        "申请编号": OFF281_NO,
        "回执编号": RC_OFF281,
        "方案编号": EP490_CODE,
        "方案名称": EP490_PLAN["方案名称"],
        "关联隐患点": HP_LONG,
        "申请类型": "废止方案",
        "申请来源": "应急方案工作台",
        "操作员": "应急指挥员（工作台）",
        "status": "已生效",
        "回执结果": "废止成功",
        "受理时间": OFF281_ACCEPTED_AT,
        "生效时间": OFF281_EFFECTIVE_AT,
        "受理方案快照": _accepted_plan_snapshot(),
        "回包送达": "未送达：状态已实际落库，但浏览器在收到回执前断开",
        "幂等键": OFF281_NO,
        "请求序号": 1,
        "备注": "同一笔 EP-490 废止的原始申请；重试只能恢复本笔回执与原生效时间",
    },
    {
        "id": 2,
        "申请编号": OFF282_NO,
        "回执编号": RC_OFF282,
        "方案编号": EP490_CODE,
        "方案名称": EP490_PLAN["方案名称"],
        "关联隐患点": HP_LONG,
        "申请类型": "废止方案",
        "申请来源": "应急方案工作台（重复发起）",
        "操作员": "另一名应急指挥员",
        "status": "已生效",
        "回执结果": "废止成功（第二笔申请独立回执，沿用方案首次生效时间）",
        "受理时间": OFF282_ACCEPTED_AT,
        "生效时间": OFF281_EFFECTIVE_AT,
        "受理方案快照": _accepted_plan_snapshot(),
        "回包送达": "已送达",
        "幂等键": OFF282_NO,
        "请求序号": 2,
        "备注": "同一份 EP-490 的另一笔废止请求；不得被 OFF-281 的重试冒充为其成功回执",
    },
]

SCENARIO_PATROL_PUBLICATIONS: list[dict] = [
    {
        "id": 1,
        "发布编号": PAT601_NO,
        "路线名称": ROUTE_LONG_NAME,
        "隐患点编号": HP_LONG,
        "班组": CREW_EARLIEST,
        "负责人": "林巡",
        "发车时段": SLOT_MORNING,
        "status": "已发车",
        "pending": False,
        "abnormal": False,
        "采用方案编号": EP490_CODE,
        "原依据方案编号": EP490_CODE,
        "依据方案名称": EP490_PLAN["方案名称"],
        "办理时间": PAT601_HANDLED_AT,
        "受理时间": PAT601_HANDLED_AT,
        "发车时间": PAT601_DEPARTED_AT,
        "派车编号": DSP_MORNING,
        "接续方案编号": "",
        "来源": "巡查路线发布（EP-490 废止前）",
        "备注": "废止前已发布并最早发车的巡查单；当时采用 EP-490 的依据与办理时间按快照保留",
    },
    {
        "id": 2,
        "发布编号": PAT613_NO,
        "路线名称": ROUTE_LONG_NAME,
        "隐患点编号": HP_LONG,
        "班组": CREW_PAT613,
        "负责人": "杨巡",
        "发车时段": SLOT_AFTERNOON,
        "status": "已受理",
        "pending": True,
        "abnormal": False,
        "采用方案编号": EP490_CODE,
        "原依据方案编号": EP490_CODE,
        "依据方案名称": EP490_PLAN["方案名称"],
        "办理时间": PAT613_ACCEPTED_AT,
        "受理时间": PAT613_ACCEPTED_AT,
        "发车时间": "",
        "派车编号": "",
        "接续方案编号": "",
        "来源": "巡查路线发布",
        "备注": "已取得巡查发布受理但尚未出发；EP-490 废止生效后不能继续采用，须明确改按有效替代方案接续",
    },
    {
        "id": 3,
        "发布编号": PAT614_NO,
        "路线名称": ROUTE_LONG_NAME,
        "隐患点编号": HP_LONG,
        "班组": CREW_OTHER,
        "负责人": "何安",
        "发车时段": SLOT_AFTERNOON,
        "status": "已受理",
        "pending": True,
        "abnormal": False,
        "采用方案编号": EP491_CODE,
        "原依据方案编号": EP491_CODE,
        "依据方案名称": EP491_PLAN["方案名称"],
        "办理时间": PAT614_ACCEPTED_AT,
        "受理时间": PAT614_ACCEPTED_AT,
        "发车时间": "",
        "派车编号": "",
        "接续方案编号": "",
        "来源": "巡查路线发布（可用替代方案）",
        "备注": "另一个班组用仍有效的 EP-491 申请当天唯一剩余发车时段，等待确认发车",
    },
]

SCENARIO_DISPATCH_RECORDS: list[dict] = [
    {
        "id": 1,
        "派车编号": DSP_MORNING,
        "发车时段": SLOT_MORNING,
        "班组": CREW_EARLIEST,
        "发布编号": PAT601_NO,
        "方案编号": EP490_CODE,
        "登记时间": f"{DAY} 06:55:00",
        "操作员": "调度员",
        "status": "已发车",
        "pending": False,
        "abnormal": False,
        "备注": "废止前早班时段派车结果",
    },
]


def canonical_scenario_modules() -> dict[str, list[dict]]:
    """重置剧本时使用的完整模块快照（含被改写的 EP-490 计划行）。"""
    from app.seed import SEED_ROWS  # 延迟导入，避免循环

    emergency_rows = [
        row for row in SEED_ROWS["emergency_plan"]
        if row.get("方案编号") not in (EP490_CODE, EP491_CODE)
    ]
    emergency_rows = [*emergency_rows, EP490_PLAN, EP491_PLAN]
    patrol_rows = [
        row for row in SEED_ROWS["patrol_route"]
        if row.get("路线名称") != ROUTE_LONG_NAME
    ]
    patrol_rows = [*patrol_rows, PATROL_ROUTE_LONG]
    hazard_rows = [
        row for row in SEED_ROWS["hazard_point"]
        if row.get("隐患点编号") != HP_LONG
    ]
    hazard_rows = [*hazard_rows, HAZARD_LONG]
    return {
        "hazard_point": hazard_rows,
        "emergency_plan": emergency_rows,
        "patrol_route": patrol_rows,
        "abolition_request": [dict(row) for row in SCENARIO_ABOLITION_REQUESTS],
        "patrol_publication": [dict(row) for row in SCENARIO_PATROL_PUBLICATIONS],
        "dispatch_record": [dict(row) for row in SCENARIO_DISPATCH_RECORDS],
    }
