"""应急方案领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

「废止方案」不走裸状态翻转，而是创建/回放一笔废止申请并返回可恢复的废止回执：
同一申请编号（如 OFF-281）重试只回放原回执与原生效时间。
"""
from __future__ import annotations

from typing import Any

from app.services.abolition import abolition_service
from app.services.base import BaseModuleService
from app.store import store


class EmergencyPlanService(BaseModuleService):
    MODULE = "emergency_plan"
    ENTITY = "应急预案"
    OPERATION_TERM = "提交审批"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "方案名称", "适用灾种", "响应级别", "指挥长", "撤离路线", "安置点",
        "编制日期", "备注说明", "方案编号",
    ]
    REQUIRED_FIELDS = ["方案名称", "适用灾种", "响应级别"]
    STATUS_ORDER = ["编制中", "已审批", "演练中", "已发布", "已废止"]
    ACTION_RULES = {"提交审批": "已审批", "审批通过": "演练中", "组织演练": "已发布", "废止方案": "已废止"}
    NEGATIVE_ACTIONS = []

    def run_action(
        self,
        entry_id: int,
        action: str,
        context: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        context = context or {}
        with store.edit(self.MODULE):
            entry = store.find(self.MODULE, entry_id)
            if entry is None:
                return None, f"{self.ENTITY} {entry_id} 不存在或已归档", None

            if action == "废止方案":
                # 行上已挂的原始申请编号（如 EP-490 → OFF-281）优先作为幂等键，
                # 让工作台对同一笔废止的重复点击恢复同一张回执。
                request_no = context.get("request_no") or entry.get("废止申请编号") or None
                request, receipt, replayed, error = abolition_service.submit(
                    plan_id=entry_id,
                    request_no=str(request_no) if request_no else None,
                    operator=context.get("operator") or "应急指挥员（工作台）",
                    source="应急方案工作台",
                )
                if error is not None:
                    return None, error, None
                refreshed = store.find(self.MODULE, entry_id) or entry
                suffix = "（幂等回放原回执）" if replayed else ""
                message = (
                    f"应急预案「{refreshed.get('方案名称')}」废止申请 {request['申请编号']} 已受理，"
                    f"回执 {request['回执编号']}：{request['回执结果']}；"
                    f"废止生效时间 {request['生效时间']}{suffix}"
                )
                extras = {"receipt": receipt, "request_no": request["申请编号"], "replayed": replayed}
                return refreshed, message, extras

            entry, message = self._run_action(entry_id, action, context)
            return entry, message, None
