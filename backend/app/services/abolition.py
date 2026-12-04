"""应急方案废止申请与废止回执领域服务。

核心约定：
- 每一笔废止申请（OFF-####）都是独立聚合，拥有独立回执（RC-OFF-####）；
- 申请编号即幂等键：对同一 OFF-281 的重试只回放它自己的原回执、
  原受理时间和原废止生效时间，绝不会改用另一笔申请（OFF-282）的回执；
- 方案 EP-490 的废止只生效一次，首次生效时间由第一笔申请落库决定，
  后续重复申请的回执沿用同一生效时间，但保留各自的受理时间与回执编号。
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

REQUEST_MODULE = "abolition_request"
PLAN_MODULE = "emergency_plan"

_OFF_NO_RE = re.compile(r"^OFF-(\d+)$")


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def next_request_no(rows: list[dict[str, Any]]) -> str:
    max_seq = 280
    for row in rows:
        match = _OFF_NO_RE.match(str(row.get("申请编号", "")))
        if match:
            max_seq = max(max_seq, int(match.group(1)))
    return f"OFF-{max_seq + 1}"


def receipt_view(request: dict[str, Any], *, replayed: bool = False) -> dict[str, Any]:
    """把废止申请记录规整为工作台/接口使用的废止回执。"""
    no = str(request.get("申请编号", ""))
    snapshot = request.get("受理方案快照") or {}
    return {
        "申请编号": no,
        "回执编号": request.get("回执编号") or f"RC-{no}",
        "方案编号": request.get("方案编号", ""),
        "方案名称": request.get("方案名称", ""),
        "关联隐患点": request.get("关联隐患点", ""),
        "受理方案": {
            "方案编号": snapshot.get("方案编号", request.get("方案编号", "")),
            "方案名称": snapshot.get("方案名称", request.get("方案名称", "")),
            "关联隐患点": snapshot.get("关联隐患点", request.get("关联隐患点", "")),
            "适用灾种": snapshot.get("适用灾种", ""),
            "响应级别": snapshot.get("响应级别", ""),
            "指挥长": snapshot.get("指挥长", ""),
        },
        "申请状态": request.get("status", ""),
        "回执结果": request.get("回执结果", "废止成功"),
        "受理时间": request.get("受理时间", ""),
        "废止生效时间": request.get("生效时间", ""),
        "回包送达": request.get("回包送达", ""),
        "幂等键": request.get("幂等键", no),
        "请求序号": request.get("请求序号"),
        "重试回放": replayed,
    }


class AbolitionService:
    """废止申请台账；记录本身就是可恢复的废止回执。"""

    def list_requests(self, plan_code: str | None = None) -> list[dict[str, Any]]:
        rows = list(store.rows(REQUEST_MODULE))
        if plan_code:
            rows = [r for r in rows if r.get("方案编号") == plan_code]
        return sorted(rows, key=lambda r: int(r.get("id", 0)))

    def get_request(self, request_no: str) -> dict[str, Any] | None:
        return next(
            (r for r in store.rows(REQUEST_MODULE) if r.get("申请编号") == request_no),
            None,
        )

    def get_receipt(self, request_no: str) -> dict[str, Any] | None:
        request = self.get_request(request_no)
        return receipt_view(request) if request else None

    def receipt_view(self, request: dict[str, Any], *, replayed: bool = False) -> dict[str, Any]:
        return receipt_view(request, replayed=replayed)

    def effective_receipt_for_plan(self, plan_code: str) -> dict[str, Any] | None:
        """返回某方案最早一笔已生效废止回执（巡查发布核对的权威依据）。"""
        candidates = [
            r
            for r in store.rows(REQUEST_MODULE)
            if r.get("方案编号") == plan_code and r.get("status") == "已生效"
        ]
        if not candidates:
            return None
        first = min(candidates, key=lambda r: str(r.get("生效时间") or r.get("受理时间") or ""))
        return receipt_view(first)

    def submit(
        self,
        *,
        plan_code: str | None = None,
        plan_id: int | None = None,
        request_no: str | None = None,
        operator: str | None = None,
        source: str = "应急方案工作台",
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None, bool, str | None]:
        """提交或幂等回放一笔废止申请。

        返回 (申请记录, 回执视图, 是否回放, 错误信息)。
        同一 request_no 已存在时直接回放原记录，不产生新结果、不改生效时间。
        """
        with store.edit(REQUEST_MODULE) as requests:
            if request_no:
                existing = next(
                    (r for r in requests if r.get("申请编号") == request_no), None
                )
                if existing is not None:
                    return existing, receipt_view(existing, replayed=True), True, None

            plans = store.rows(PLAN_MODULE)
            plan: dict[str, Any] | None = None
            if plan_id is not None:
                plan = next((p for p in plans if p.get("id") == plan_id), None)
            if plan is None and plan_code:
                plan = next((p for p in plans if p.get("方案编号") == plan_code), None)
            if plan is None:
                target = plan_code or f"id={plan_id}"
                return None, None, False, f"未找到待废止的应急方案：{target}"

            no = request_no or next_request_no(requests)
            if any(r.get("申请编号") == no for r in requests):
                existing = next(r for r in requests if r.get("申请编号") == no)
                return existing, receipt_view(existing, replayed=True), True, None

            timestamp = now_text()
            original_effective = plan.get("废止生效时间") or (
                plan.get("废止时间") if plan.get("status") == "已废止" else None
            )
            if plan.get("status") == "已废止" and original_effective:
                # 方案的废止时刻唯一：重复申请只登记自己的回执，沿用原生效时间。
                effective_at = str(original_effective)
                result_text = "废止成功（方案此前已废止，本申请出具独立回执，沿用首次生效时间）"
            else:
                effective_at = timestamp
                result_text = "废止成功"
                plan["status"] = "已废止"
                plan["pending"] = False
                plan["abnormal"] = False
                plan["废止生效时间"] = effective_at
                plan["废止时间"] = effective_at
                plan["废止申请编号"] = no
                plan["废止回执编号"] = f"RC-{no}"

            snapshot = {
                key: plan.get(key, "")
                for key in (
                    "方案编号",
                    "方案名称",
                    "关联隐患点",
                    "适用灾种",
                    "响应级别",
                    "指挥长",
                )
            }
            request = {
                "id": max((int(r.get("id", 0)) for r in requests), default=0) + 1,
                "申请编号": no,
                "回执编号": f"RC-{no}",
                "方案编号": plan.get("方案编号", ""),
                "方案名称": plan.get("方案名称", ""),
                "关联隐患点": plan.get("关联隐患点", ""),
                "申请类型": "废止方案",
                "申请来源": source,
                "操作员": operator or "应急指挥员（工作台）",
                "status": "已生效",
                "回执结果": result_text,
                "受理时间": timestamp,
                "生效时间": effective_at,
                "受理方案快照": snapshot,
                "回包送达": "回执已生成并随正常响应回传",
                "幂等键": no,
                "请求序号": len(requests) + 1,
                "备注": "",
            }
            requests.append(request)
            return request, receipt_view(request), False, None


abolition_service = AbolitionService()


class AbolitionRequestModuleService(BaseModuleService):
    """把废止申请台账接入通用资源路由（/api/abolition_request）。

    状态流转与回执语义由 AbolitionService 的专用端点负责；这里只提供
    统一的列表/查询/登记骨架，避免通用动态路由对新台账返回 404。
    """

    MODULE = REQUEST_MODULE
    ENTITY = "废止申请"
    LIST_FIELDS = [
        "申请编号", "回执编号", "方案编号", "方案名称", "关联隐患点", "申请类型",
        "申请来源", "操作员", "status", "回执结果", "受理时间", "生效时间",
        "回包送达", "幂等键",
    ]
    REQUIRED_FIELDS = ["申请编号", "方案编号"]
    STATUS_ORDER = ["已提交", "已受理", "已生效"]
    ACTION_RULES: dict[str, str] = {}
