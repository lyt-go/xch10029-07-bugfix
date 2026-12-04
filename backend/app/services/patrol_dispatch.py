"""巡查发布与发车派车领域服务。

业务规则（对应 EP-490 / OFF-281 / PAT-613 剧本）：
1. 巡查发布的“发布方案/接续/发车”动作必须核对应急方案废止回执：
   方案存在已生效废止回执（或方案状态已是已废止）时，未办成的发布不得继续采用；
2. 废止前已发布的巡查单保留“当时采用方案 + 办理时间”快照，不受后续废止影响；
3. 原发布申请可明确选择仍有效的替代方案接续（PAT-613 → EP-491）；
4. 实际发车登记必须使用仍有效方案；同一发车时段只能登记一份派车结果。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app import scenario_data as scene
from app.services.abolition import abolition_service
from app.services.base import BaseModuleService
from app.store import store

PUB_MODULE = "patrol_publication"
DISPATCH_MODULE = "dispatch_record"
PLAN_MODULE = "emergency_plan"


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def dispatch_no_for_slot(slot: str) -> str:
    """由发车时段派生派车单号：2026-12-04 15:00-16:00 → DSP-20261204-1500。"""
    try:
        date_part, time_part = slot.split()[0], slot.split()[1]
        start_hm = time_part.split("-")[0].replace(":", "")
        return f"DSP-{date_part.replace('-', '')}-{start_hm}"
    except (IndexError, ValueError):
        return f"DSP-{datetime.now().strftime('%Y%m%d%H%M%S')}"


class PatrolDispatchService:
    # ── 查询 ──────────────────────────────────────────────────────
    def list_publications(self) -> list[dict[str, Any]]:
        return sorted(store.rows(PUB_MODULE), key=lambda r: int(r.get("id", 0)))

    def get_publication(self, code: str) -> dict[str, Any] | None:
        return next(
            (r for r in store.rows(PUB_MODULE) if r.get("发布编号") == code), None
        )

    def list_dispatches(self) -> list[dict[str, Any]]:
        return sorted(store.rows(DISPATCH_MODULE), key=lambda r: int(r.get("id", 0)))

    def list_plans(self) -> list[dict[str, Any]]:
        return list(store.rows(PLAN_MODULE))

    def get_plan(self, plan_code: str) -> dict[str, Any] | None:
        return next((p for p in store.rows(PLAN_MODULE) if p.get("方案编号") == plan_code), None)

    # ── 方案有效性与废止回执核对 ─────────────────────────────────
    def check_plan(self, plan_code: str) -> dict[str, Any]:
        """返回 {usable, reason, receipt, plan}。"""
        code = (plan_code or "").strip()
        plan = self.get_plan(code) if code else None
        if plan is None:
            return {"usable": False, "reason": f"应急方案 {code or '（空）'} 不存在，无法核对废止回执",
                    "receipt": None, "plan": None}
        receipt = abolition_service.effective_receipt_for_plan(code)
        if receipt is not None:
            return {
                "usable": False,
                "reason": (
                    f"方案 {code} 已凭废止回执 {receipt['回执编号']} 于 "
                    f"{receipt['废止生效时间']} 废止（申请 {receipt['申请编号']}），"
                    "尚未办成的巡查发布不得继续采用该方案"
                ),
                "receipt": receipt,
                "plan": plan,
            }
        if plan.get("status") == "已废止":
            return {
                "usable": False,
                "reason": f"方案 {code} 状态为「已废止」，不可用于巡查发布或实际发车",
                "receipt": receipt,
                "plan": plan,
            }
        if plan.get("status") != "已发布":
            return {
                "usable": False,
                "reason": f"方案 {code} 当前状态为「{plan.get('status')}」，不是仍有效、可发车的已发布方案",
                "receipt": receipt,
                "plan": plan,
            }
        return {"usable": True, "reason": "", "receipt": None, "plan": plan}

    def suggest_alternative(self, hazard_point: str, exclude_code: str = "") -> dict[str, Any] | None:
        """为同一隐患点找一个仍有效的替代方案。"""
        for plan in self.list_plans():
            code = plan.get("方案编号", "")
            if code == exclude_code:
                continue
            if hazard_point and plan.get("关联隐患点") != hazard_point:
                continue
            if self.check_plan(code)["usable"]:
                return plan
        return None

    def gate_message(self, plan_code: str, hazard_point: str = "") -> str | None:
        check = self.check_plan(plan_code)
        if check["usable"]:
            return None
        alt = self.suggest_alternative(hazard_point) if hazard_point else None
        message = check["reason"]
        if alt is not None:
            message += f"；可改用仍有效方案 {alt.get('方案编号')}（{alt.get('方案名称')}）接续"
        return message

    # ── 巡查发布登记 ─────────────────────────────────────────────
    def create_publication(
        self,
        *,
        route_name: str,
        crew: str,
        slot: str,
        plan_code: str,
        hazard_point: str = "",
        leader: str = "",
        code: str | None = None,
        source: str = "巡查路线发布",
    ) -> tuple[dict[str, Any] | None, str | None]:
        check = self.check_plan(plan_code)
        if not check["usable"]:
            return None, check["reason"]
        with store.edit(PUB_MODULE) as publications:
            if code and any(p.get("发布编号") == code for p in publications):
                return None, f"巡查发布编号 {code} 已存在"
            if not code:
                max_seq = 613
                for row in publications:
                    num = str(row.get("发布编号", ""))
                    if num.startswith("PAT-") and num[4:].isdigit():
                        max_seq = max(max_seq, int(num[4:]))
                code = f"PAT-{max_seq + 1}"
            plan = check["plan"]
            publication = {
                "id": max((int(r.get("id", 0)) for r in publications), default=0) + 1,
                "发布编号": code,
                "路线名称": route_name,
                "隐患点编号": hazard_point or plan.get("关联隐患点", ""),
                "班组": crew,
                "负责人": leader,
                "发车时段": slot,
                "status": "已受理",
                "pending": True,
                "abnormal": False,
                "采用方案编号": plan_code,
                "原依据方案编号": plan_code,
                "依据方案名称": plan.get("方案名称", ""),
                "办理时间": now_text(),
                "受理时间": now_text(),
                "发车时间": "",
                "派车编号": "",
                "接续方案编号": "",
                "来源": source,
                "备注": "",
                "办理日志": [{"时间": now_text(), "动作": "取得巡查发布受理", "方案": plan_code}],
            }
            publications.append(publication)
            return publication, None

    def create_publication_from_route(
        self, route: dict[str, Any], plan_code: str, context: dict[str, Any] | None = None
    ) -> tuple[dict[str, Any] | None, str | None]:
        context = context or {}
        return self.create_publication(
            route_name=route.get("路线名称", ""),
            hazard_point=route.get("途经隐患点", ""),
            crew=context.get("班组") or route.get("负责人") or "巡查班组",
            leader=route.get("负责人", ""),
            slot=context.get("发车时段") or "",
            plan_code=plan_code,
            source="巡查路线工作台发布方案",
        )

    # ── 原申请按替代方案接续（恢复 PAT-613 办理并明确选择） ──────
    def resume_with_alternative(
        self, code: str, alternative_plan_code: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        with store.edit(PUB_MODULE) as publications:
            publication = next((p for p in publications if p.get("发布编号") == code), None)
            if publication is None:
                return None, f"巡查发布单 {code} 不存在"
            check = self.check_plan(alternative_plan_code)
            if not check["usable"]:
                return None, check["reason"]
            old_code = publication.get("采用方案编号", "")
            if old_code == alternative_plan_code and publication.get("status") == "已改按替代方案":
                return publication, None  # 幂等接续
            publication["原依据方案编号"] = publication.get("原依据方案编号") or old_code
            publication["采用方案编号"] = alternative_plan_code
            publication["接续方案编号"] = alternative_plan_code
            publication["依据方案名称"] = check["plan"].get("方案名称", "")
            publication["status"] = "已改按替代方案"
            publication["pending"] = True
            publication["接续办理时间"] = now_text()
            log = publication.setdefault("办理日志", [])
            log.append({
                "时间": now_text(),
                "动作": "恢复原申请办理，明确选择替代方案接续",
                "原方案": old_code,
                "替代方案": alternative_plan_code,
                "说明": "原 EP-490 废止回执已生效，实际出发改用仍有效方案",
            })
            return publication, None

    # ── 派车结果登记：方案有效 + 时段唯一 ────────────────────────
    def register_dispatch(
        self,
        *,
        slot: str,
        crew: str,
        plan_code: str,
        publication_code: str | None = None,
        operator: str | None = None,
    ) -> tuple[dict[str, Any] | None, str | None]:
        slot = (slot or "").strip()
        crew = (crew or "").strip()
        if not slot:
            return None, "缺少发车时段，无法登记派车结果"
        if not crew:
            return None, "缺少承运/出车班组，无法登记派车结果"
        check = self.check_plan(plan_code)
        if not check["usable"]:
            return None, check["reason"]

        with store.edit(DISPATCH_MODULE) as dispatches:
            occupied = next(
                (d for d in dispatches if d.get("发车时段") == slot and d.get("status") != "已取消"),
                None,
            )
            if occupied is not None:
                return None, (
                    f"发车时段 {slot} 已有唯一派车结果：{occupied.get('班组')}"
                    f"（派车单 {occupied.get('派车编号')}，方案 {occupied.get('方案编号')}）；"
                    "一次时段只能登记一份派车结果"
                )

            publication = None
            if publication_code:
                publication = self.get_publication(publication_code)
                if publication is None:
                    return None, f"巡查发布单 {publication_code} 不存在"
                if publication.get("status") == "已发车" and publication.get("派车编号"):
                    return None, (
                        f"巡查发布单 {publication_code} 已登记派车 {publication.get('派车编号')}，"
                        "不能重复发车"
                    )

            dispatch_no = dispatch_no_for_slot(slot)
            if any(d.get("派车编号") == dispatch_no for d in dispatches):
                dispatch_no = f"{dispatch_no}-{max(int(d.get('id', 0)) for d in dispatches) + 1}"
            timestamp = now_text()
            dispatch = {
                "id": max((int(d.get("id", 0)) for d in dispatches), default=0) + 1,
                "派车编号": dispatch_no,
                "发车时段": slot,
                "班组": crew,
                "发布编号": publication_code or "",
                "方案编号": plan_code,
                "登记时间": timestamp,
                "操作员": operator or "调度员",
                "status": "已发车",
                "pending": False,
                "abnormal": False,
                "备注": "同一发车时段的唯一派车结果；实际出发采用经回执核对仍有效的方案",
            }
            dispatches.append(dispatch)

            if publication is not None:
                # publications 与 dispatches 同属一个事务（store 多模块暂存）
                publication["status"] = "已发车"
                publication["发车时间"] = timestamp
                publication["派车编号"] = dispatch_no
                publication["采用方案编号"] = plan_code
                publication.setdefault("办理日志", []).append({
                    "时间": timestamp,
                    "动作": "确认发车并登记派车结果",
                    "派车编号": dispatch_no,
                    "方案": plan_code,
                    "班组": crew,
                })
            return dispatch, None

    # ── 剧本核查结论 ─────────────────────────────────────────────
    def answers(self) -> dict[str, Any]:
        dispatches = self.list_dispatches()
        publications = self.list_publications()
        requests = abolition_service.list_requests()

        afternoon = [d for d in dispatches if d.get("发车时段") == scene.SLOT_AFTERNOON]
        real_dispatch = afternoon[0] if afternoon else None

        off281 = next((r for r in requests if r.get("申请编号") == scene.OFF281_NO), None)
        original_abolition = None
        if off281:
            receipt = abolition_service.receipt_view(off281)
            original_abolition = {
                "申请编号": scene.OFF281_NO,
                "回执编号": off281.get("回执编号", scene.RC_OFF281),
                "方案编号": scene.EP490_CODE,
                "受理时间": off281.get("受理时间"),
                "原废止生效时间": off281.get("生效时间"),
                "回执": receipt,
            }

        departed = [
            p for p in publications
            if p.get("status") == "已发车" and p.get("发车时间")
        ]
        earliest = min(departed, key=lambda p: str(p.get("发车时间"))) if departed else None
        earliest_basis = None
        if earliest:
            earliest_basis = {
                "发布编号": earliest.get("发布编号"),
                "班组": earliest.get("班组"),
                "路线名称": earliest.get("路线名称"),
                "原依据方案编号": earliest.get("原依据方案编号") or earliest.get("采用方案编号"),
                "依据方案名称": earliest.get("依据方案名称"),
                "办理时间": earliest.get("办理时间") or earliest.get("受理时间"),
                "发车时间": earliest.get("发车时间"),
                "派车编号": earliest.get("派车编号"),
            }

        return {
            "真实派车班组": (
                {
                    "派车编号": real_dispatch.get("派车编号"),
                    "班组": real_dispatch.get("班组"),
                    "发布编号": real_dispatch.get("发布编号"),
                    "方案编号": real_dispatch.get("方案编号"),
                    "发车时段": real_dispatch.get("发车时段"),
                    "登记时间": real_dispatch.get("登记时间"),
                }
                if real_dispatch
                else None
            ),
            "原废止生效时间": original_abolition,
            "最早已发车巡查原依据": earliest_basis,
        }

    def scenario_state(self) -> dict[str, Any]:
        return {
            "slot_afternoon": scene.SLOT_AFTERNOON,
            "plans": self.list_plans(),
            "abolition_requests": abolition_service.list_requests(),
            "abolition_receipts": [
                abolition_service.receipt_view(r) for r in abolition_service.list_requests()
            ],
            "patrol_publications": self.list_publications(),
            "dispatch_records": self.list_dispatches(),
            "answers": self.answers(),
        }

    # ── 重置与一键剧本 ───────────────────────────────────────────
    def reset_scenario(self) -> dict[str, Any]:
        modules = scene.canonical_scenario_modules()
        for module, rows in modules.items():
            store.replace_module(module, rows)
        return self.scenario_state()

    def play_script(self) -> dict[str, Any]:
        """按任务指定顺序执行完整处置链，返回每一步的可观测结果。"""
        trace: list[dict[str, Any]] = []

        # 1) OFF-281 凭原申请编号恢复同一笔回执（幂等，原生效时间不变）
        req, receipt, replayed, error = abolition_service.submit(
            request_no=scene.OFF281_NO, source="剧本回放：回执恢复"
        )
        trace.append({
            "step": "恢复 OFF-281 废止回执",
            "ok": error is None,
            "request_no": scene.OFF281_NO,
            "receipt_no": receipt["回执编号"] if receipt else None,
            "effective_at": receipt["废止生效时间"] if receipt else None,
            "replayed": replayed,
            "message": error or "已恢复 OFF-281 原回执，生效时间与首次落库一致",
        })

        # 2) 另一个班组先用有效替代方案 EP-491 确认唯一剩余时段发车
        dispatch, d_error = self.register_dispatch(
            slot=scene.SLOT_AFTERNOON,
            crew=scene.CREW_OTHER,
            plan_code=scene.EP491_CODE,
            publication_code=scene.PAT614_NO,
            operator="调度员（剧本）",
        )
        trace.append({
            "step": "另一班组用 EP-491 登记 15:00-16:00 唯一派车结果",
            "ok": d_error is None,
            "dispatch_no": dispatch.get("派车编号") if dispatch else None,
            "crew": scene.CREW_OTHER,
            "message": d_error or f"{scene.CREW_OTHER} 接到真实派车 {dispatch['派车编号']}",
        })

        # 3) 恢复 PAT-613 办理并明确选择替代方案 EP-491
        pub, p_error = self.resume_with_alternative(scene.PAT613_NO, scene.EP491_CODE)
        trace.append({
            "step": "恢复 PAT-613 并明确选择替代方案 EP-491",
            "ok": p_error is None,
            "publication": scene.PAT613_NO,
            "status": pub.get("status") if pub else None,
            "adopted_plan": pub.get("采用方案编号") if pub else None,
            "message": p_error or "PAT-613 已按 EP-491 接续办理",
        })

        # 4) PAT-613 再申请同一时段派车：必须被时段唯一性拒绝
        conflict, c_error = self.register_dispatch(
            slot=scene.SLOT_AFTERNOON,
            crew=scene.CREW_PAT613,
            plan_code=scene.EP491_CODE,
            publication_code=scene.PAT613_NO,
            operator="调度员（剧本）",
        )
        trace.append({
            "step": "PAT-613 同段派车尝试（应被唯一性拦截）",
            "ok": False,  # 预期失败
            "expected_blocked": c_error is not None,
            "message": c_error or "意外：同段出现第二份派车结果",
        })

        return {"trace": trace, "state": self.scenario_state()}


patrol_dispatch_service = PatrolDispatchService()


class PatrolPublicationModuleService(BaseModuleService):
    """巡查发布单台账接入通用资源路由（/api/patrol_publication）。"""

    MODULE = PUB_MODULE
    ENTITY = "巡查发布单"
    LIST_FIELDS = [
        "发布编号", "路线名称", "隐患点编号", "班组", "负责人", "发车时段",
        "status", "采用方案编号", "原依据方案编号", "依据方案名称",
        "办理时间", "受理时间", "发车时间", "派车编号", "接续方案编号",
        "来源", "备注",
    ]
    REQUIRED_FIELDS = ["发布编号", "路线名称", "班组", "发车时段", "采用方案编号"]
    STATUS_ORDER = ["已受理", "已改按替代方案", "已发车"]
    ACTION_RULES: dict[str, str] = {}


class DispatchRecordModuleService(BaseModuleService):
    """派车结果台账接入通用资源路由（/api/dispatch_record）。"""

    MODULE = DISPATCH_MODULE
    ENTITY = "派车结果"
    LIST_FIELDS = [
        "派车编号", "发车时段", "班组", "发布编号", "方案编号",
        "登记时间", "操作员", "status", "备注",
    ]
    REQUIRED_FIELDS = ["派车编号", "发车时段", "班组", "方案编号"]
    STATUS_ORDER = ["已登记", "已发车", "已取消"]
    ACTION_RULES: dict[str, str] = {}
