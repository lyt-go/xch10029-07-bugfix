"""巡查路线领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

「发布方案」动作在状态流转前核对应急方案废止回执：
- 所采用方案已有生效废止回执（如 EP-490 / RC-OFF-281）时拦截发布；
- 显式传入仍有效的替代方案编号（如 EP-491）时才受理发布并登记巡查发布单。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.services.patrol_dispatch import patrol_dispatch_service
from app.store import store


class PatrolRouteService(BaseModuleService):
    MODULE = "patrol_route"
    ENTITY = "巡查方案"
    OPERATION_TERM = "发布方案"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "路线名称", "途经隐患点", "巡查周期", "巡查内容", "负责人", "最近巡查",
        "下次巡查", "备注说明", "采用方案编号",
    ]
    REQUIRED_FIELDS = ["路线名称", "途经隐患点", "巡查周期"]
    STATUS_ORDER = ["待执行", "已执行", "正常", "发现异常", "需加密"]
    ACTION_RULES = {"发布方案": "已执行", "记录正常": "正常", "标记异常": "发现异常", "加密巡查": "需加密"}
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

            if action == "发布方案":
                plan_code = str(
                    context.get("plan_code") or entry.get("采用方案编号") or ""
                ).strip()
                hazard_point = str(entry.get("途经隐患点") or "")
                block_message = patrol_dispatch_service.gate_message(plan_code, hazard_point)
                if block_message:
                    # 业务拦截：不做状态流转，事务提交仅保留读取过程中暂存的快照（无副作用）。
                    return None, block_message, {"blocked": True, "plan_code": plan_code}

                target = self.ACTION_RULES["发布方案"]
                entry["status"] = target
                entry["pending"] = False
                entry["abnormal"] = False
                entry["采用方案编号"] = plan_code
                entry["方案核验时间"] = patrol_dispatch_service.now_text()
                publication, pub_error = patrol_dispatch_service.create_publication_from_route(
                    entry, plan_code, context
                )
                if pub_error:
                    return None, pub_error, {"blocked": True, "plan_code": plan_code}
                message = (
                    f"巡查路线「{entry.get('路线名称')}」发布方案已核对应急方案废止回执，"
                    f"采用仍有效方案 {plan_code}，巡查发布已受理（发布单 {publication['发布编号']}）"
                )
                return entry, message, {"publication": publication, "plan_code": plan_code}

            entry, message = self._run_action(entry_id, action, context)
            return entry, message, None
