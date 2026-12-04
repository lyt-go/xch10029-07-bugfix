/** 废止回执 / 巡查发布接续 / 发车派车调度的场景接口封装。 */
import { request } from './client'
import type { AbolitionReceipt, ActionResult, EntryRow } from '@/data/types'

export type AbolitionRequestRow = EntryRow & {
  申请编号: string
  回执编号: string
  方案编号: string
  方案名称?: string
  状态: string
  回执结果: string
  受理时间: string
  生效时间: string
  回包送达?: string
  幂等键?: string
}

export type PatrolPublicationRow = EntryRow & {
  发布编号: string
  路线名称: string
  隐患点编号?: string
  班组: string
  负责人?: string
  发车时段: string
  状态: string
  采用方案编号: string
  原依据方案编号?: string
  依据方案名称?: string
  办理时间?: string
  受理时间?: string
  发车时间?: string
  派车编号?: string
  接续方案编号?: string
}

export type DispatchRow = EntryRow & {
  派车编号: string
  发车时段: string
  班组: string
  发布编号?: string
  方案编号: string
  登记时间: string
  状态: string
}

export type ScenarioAnswers = {
  真实派车班组: {
    派车编号: string
    班组: string
    发布编号: string
    方案编号: string
    发车时段: string
    登记时间: string
  } | null
  原废止生效时间: {
    申请编号: string
    回执编号: string
    方案编号: string
    受理时间: string
    原废止生效时间: string
    回执: AbolitionReceipt
  } | null
  最早已发车巡查原依据: {
    发布编号: string
    班组: string
    路线名称: string
    原依据方案编号: string
    依据方案名称: string
    办理时间: string
    发车时间: string
    派车编号: string
  } | null
}

export type ScenarioState = {
  slot_afternoon: string
  plans: EntryRow[]
  abolition_requests: AbolitionRequestRow[]
  abolition_receipts: AbolitionReceipt[]
  patrol_publications: PatrolPublicationRow[]
  dispatch_records: DispatchRow[]
  answers: ScenarioAnswers
}

export type PlayTraceStep = {
  step: string
  ok: boolean
  message: string
  [key: string]: unknown
}

async function parseJson<T>(response: Response): Promise<T> {
  const text = await response.text()
  const data = text ? (JSON.parse(text) as T) : ({} as T)
  if (!response.ok) {
    const detail = (data as { detail?: string; message?: string }).detail
      || (data as { message?: string }).message
      || `接口返回 ${response.status}`
    throw new Error(detail)
  }
  return data
}

async function getJson<T>(path: string): Promise<T> {
  return parseJson<T>(await request(path))
}

async function postJson<T>(path: string, body: Record<string, unknown> = {}): Promise<T> {
  return parseJson<T>(await request(path, { method: 'POST', body: JSON.stringify(body) }))
}

export function listAbolitionRequests(): Promise<{ items: AbolitionRequestRow[]; total: number }> {
  return getJson('/api/abolition-requests')
}

export function getAbolitionRequest(
  requestNo: string,
): Promise<{ ok: boolean; request: AbolitionRequestRow; receipt: AbolitionReceipt }> {
  return getJson(`/api/abolition-requests/${encodeURIComponent(requestNo)}`)
}

export function submitAbolition(payload: {
  plan_code?: string
  plan_id?: number
  request_no?: string
  operator?: string
  fault?: string
}): Promise<ActionResult & { receipt?: AbolitionReceipt | null }> {
  return postJson('/api/abolition-requests', payload)
}

export function listPatrolPublications(): Promise<{ items: PatrolPublicationRow[]; total: number }> {
  return getJson('/api/patrol-publications')
}

export function resumePatrolPublication(
  code: string,
  alternativePlanCode: string,
): Promise<ActionResult> {
  return postJson(`/api/patrol-publications/${encodeURIComponent(code)}/resume`, {
    alternative_plan_code: alternativePlanCode,
  })
}

export function listDispatchRecords(): Promise<{ items: DispatchRow[]; total: number }> {
  return getJson('/api/dispatch-records')
}

export function registerDispatch(payload: {
  发车时段: string
  班组: string
  方案编号: string
  发布编号?: string
  操作员?: string
}): Promise<ActionResult & { entry?: DispatchRow | null }> {
  return postJson('/api/dispatch-records', payload)
}

export function getScenarioState(): Promise<ScenarioState> {
  return getJson('/api/scenario/state')
}

export function getScenarioAnswers(): Promise<ScenarioAnswers> {
  return getJson('/api/scenario/answers')
}

export function resetScenario(): Promise<{ ok: boolean; state: ScenarioState }> {
  return postJson('/api/scenario/reset')
}

export function playScenario(): Promise<{ trace: PlayTraceStep[]; state: ScenarioState }> {
  return postJson('/api/scenario/play')
}
