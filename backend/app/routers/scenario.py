"""废止回执、巡查发布接续与发车派车的场景接口。

这些固定路径必须先于资源路由的动态 /api/{module} 注册（见 app.routers.ROUTERS）。
业务判断全部在 app.services 中完成，路由只做参数分派与结果回传。
"""
from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request

from app.schemas import (
    AbolishRequestPayload,
    ActionResult,
    DispatchPayload,
    PatrolPublicationPayload,
    ResumePublicationPayload,
)
from app.services.abolition import abolition_service
from app.services.patrol_dispatch import patrol_dispatch_service

router = APIRouter(prefix="/api", tags=["废止回执与派车调度"])


# ── 应急方案废止申请与回执 ─────────────────────────────────────

@router.get("/abolition-requests")
def list_abolition_requests(plan_code: str | None = None) -> dict[str, Any]:
    items = abolition_service.list_requests(plan_code)
    return {"items": items, "total": len(items)}


@router.get("/abolition-requests/{request_no}")
def get_abolition_request(request_no: str) -> dict[str, Any]:
    request = abolition_service.get_request(request_no)
    if request is None:
        raise HTTPException(status_code=404, detail=f"废止申请 {request_no} 不存在")
    return {
        "ok": True,
        "request": request,
        "receipt": abolition_service.receipt_view(request),
    }


@router.post("/abolition-requests", response_model=ActionResult)
def create_abolition_request(
    payload: AbolishRequestPayload,
    request: Request,
    x_scenario_fault: str | None = Header(default=None),
) -> ActionResult:
    """提交废止申请；带 request_no 时为幂等重试，回放同一笔原回执。

    fault=drop（或请求头 X-Scenario-Fault: drop-after-commit）会在事务实际
    落库之后模拟回包断开，用于检验“状态已落库、回执未送达”的恢复链路。
    fault=hold 会在落库后挂起响应，便于客户端主动中止/超时。
    """
    fault = (payload.fault or x_scenario_fault or "").strip()
    if fault in ("drop-after-commit", "drop"):
        fault = "drop"
    elif fault in ("hold", "slow"):
        fault = "hold"

    req, receipt, replayed, error = abolition_service.submit(
        plan_code=payload.plan_code,
        plan_id=payload.plan_id,
        request_no=(payload.request_no or "").strip() or None,
        operator=payload.operator,
        source=payload.source or "废止申请接口",
    )
    if error is not None:
        # 业务失败仍按统一契约 200 + ok=false 回传，不再出现“提交后无回执”。
        return ActionResult(ok=False, message=error)

    if fault == "hold":
        time.sleep(2.0)
    if fault == "drop":
        # 此时申请与方案废止状态均已提交落库；故意不返回回执，模拟浏览器断连。
        raise HTTPException(
            status_code=500,
            detail=(
                "场景故障：废止结果已实际落库，但回执回包在送达前断开；"
                f"请凭申请编号 {req['申请编号']} 调用 "
                f"GET /api/abolition-requests/{req['申请编号']} 恢复同一笔废止回执"
            ),
        )

    assert receipt is not None
    action = "幂等重试，回放原回执" if replayed else "废止申请已受理"
    return ActionResult(
        ok=True,
        message=f"{action}：{req['申请编号']} / 回执 {req['回执编号']}，{receipt['回执结果']}",
        entry=req,
        receipt=receipt,
    )


# ── 巡查发布单 ─────────────────────────────────────────────────

@router.get("/patrol-publications")
def list_patrol_publications() -> dict[str, Any]:
    items = patrol_dispatch_service.list_publications()
    return {"items": items, "total": len(items)}


@router.get("/patrol-publications/{code}")
def get_patrol_publication(code: str) -> dict[str, Any]:
    publication = patrol_dispatch_service.get_publication(code)
    if publication is None:
        raise HTTPException(status_code=404, detail=f"巡查发布单 {code} 不存在")
    return {"ok": True, "item": publication}


@router.post("/patrol-publications", response_model=ActionResult)
def create_patrol_publication(payload: PatrolPublicationPayload) -> ActionResult:
    publication, error = patrol_dispatch_service.create_publication(
        code=(payload.发布编号 or "").strip() or None,
        route_name=payload.路线名称,
        hazard_point=payload.隐患点编号 or "",
        crew=payload.班组,
        leader=payload.负责人 or "",
        slot=payload.发车时段,
        plan_code=payload.方案编号,
    )
    if error is not None:
        return ActionResult(ok=False, message=error)
    return ActionResult(
        ok=True,
        message=f"巡查发布单 {publication['发布编号']} 已受理，采用方案 {publication['采用方案编号']}",
        entry=publication,
    )


@router.post("/patrol-publications/{code}/resume", response_model=ActionResult)
def resume_patrol_publication(code: str, payload: ResumePublicationPayload) -> ActionResult:
    publication, error = patrol_dispatch_service.resume_with_alternative(
        code, payload.alternative_plan_code.strip()
    )
    if error is not None:
        return ActionResult(ok=False, message=error)
    return ActionResult(
        ok=True,
        message=(
            f"巡查发布单 {code} 已恢复办理并明确选择替代方案 "
            f"{publication['采用方案编号']}（原依据 {publication.get('原依据方案编号')}）"
        ),
        entry=publication,
    )


# ── 发车派车结果（时段唯一） ───────────────────────────────────

@router.get("/dispatch-records")
def list_dispatch_records() -> dict[str, Any]:
    items = patrol_dispatch_service.list_dispatches()
    return {"items": items, "total": len(items)}


@router.post("/dispatch-records", response_model=ActionResult)
def create_dispatch_record(payload: DispatchPayload) -> ActionResult:
    dispatch, error = patrol_dispatch_service.register_dispatch(
        slot=payload.发车时段,
        crew=payload.班组,
        plan_code=payload.方案编号,
        publication_code=(payload.发布编号 or "").strip() or None,
        operator=payload.操作员,
    )
    if error is not None:
        return ActionResult(ok=False, message=error)
    return ActionResult(
        ok=True,
        message=(
            f"派车结果 {dispatch['派车编号']} 已登记：{dispatch['班组']} / "
            f"{dispatch['发车时段']} / 采用 {dispatch['方案编号']}"
        ),
        entry=dispatch,
    )


# ── 剧本总览、核查结论与重置/演练 ──────────────────────────────

@router.get("/scenario/state")
def scenario_state() -> dict[str, Any]:
    return patrol_dispatch_service.scenario_state()


@router.get("/scenario/answers")
def scenario_answers() -> dict[str, Any]:
    return patrol_dispatch_service.answers()


@router.post("/scenario/reset")
def scenario_reset() -> dict[str, Any]:
    return {"ok": True, "state": patrol_dispatch_service.reset_scenario()}


@router.post("/scenario/play")
def scenario_play() -> dict[str, Any]:
    return patrol_dispatch_service.play_script()
