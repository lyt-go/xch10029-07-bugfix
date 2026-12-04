/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow | null
  receipt?: AbolitionReceipt | null
}

export type AbolitionReceipt = {
  申请编号: string
  回执编号: string
  方案编号: string
  方案名称: string
  关联隐患点?: string
  受理方案?: {
    方案编号?: string
    方案名称?: string
    关联隐患点?: string
    适用灾种?: string
    响应级别?: string
    指挥长?: string
  }
  申请状态: string
  回执结果: string
  受理时间: string
  废止生效时间: string
  回包送达?: string
  幂等键?: string
  请求序号?: number | null
  重试回放?: boolean
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}
