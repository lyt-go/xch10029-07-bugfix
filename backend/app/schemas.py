"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None
    receipt: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None
    # 废止申请幂等键（如 OFF-281）：同一申请编号重试只恢复原回执
    request_no: str | None = None
    # 发布/发车时明确选择的方案编号（替代方案接续）
    plan_code: str | None = None
    operator: str | None = None
    # 场景故障注入：drop=提交落库后断开回包；hold=挂起回包便于客户端中止
    fault: str | None = None


class AbolishRequestPayload(BaseModel):
    plan_code: str | None = None
    plan_id: int | None = None
    request_no: str | None = None
    operator: str | None = None
    source: str | None = None
    fault: str | None = None


class PatrolPublicationPayload(BaseModel):
    发布编号: str | None = None
    路线名称: str
    隐患点编号: str | None = None
    班组: str
    负责人: str | None = None
    发车时段: str
    方案编号: str
    备注说明: str | None = None


class ResumePublicationPayload(BaseModel):
    alternative_plan_code: str


class DispatchPayload(BaseModel):
    发车时段: str
    班组: str
    方案编号: str
    发布编号: str | None = None
    操作员: str | None = None
