<template>
  <section class="page scenario-page" data-testid="scenario-view">
    <header class="page-head">
      <div>
        <h2>废止回执 · 巡查发车调度</h2>
        <p class="page-desc">
          核对 EP-490 的 OFF-281 废止回执，恢复同一笔废止的原结果与生效时间；
          巡查发布按仍有效方案接续，唯一发车时段只登记一份派车结果。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" data-testid="scenario-refresh" type="button" :disabled="loading" @click="loadState">
          {{ loading ? '加载中…' : '刷新状态' }}
        </button>
        <button class="btn primary" data-testid="play-script" type="button" :disabled="anyBusy" @click="playFullScript">
          {{ busy === 'play' ? '剧本执行中…' : '按剧本执行完整处置' }}
        </button>
        <button class="btn ghost" data-testid="scenario-reset" type="button" :disabled="anyBusy" @click="resetAll">
          重置剧本
        </button>
      </div>
    </header>

    <p v-if="message" class="scenario-message" :class="message.kind" data-testid="scenario-message">
      {{ message.text }}
    </p>

    <!-- 核查结论 -->
    <div class="answer-grid" data-testid="scenario-answers">
      <article class="answer-card" data-testid="answer-real-crew">
        <span class="stat-label">真实接到派车的班组</span>
        <strong class="answer-main" :data-crew="answers?.真实派车班组?.班组 ?? ''">
          {{ answers?.真实派车班组?.班组 ?? '尚无派车结果（待确认发车）' }}
        </strong>
        <span class="answer-sub">
          <template v-if="answers?.真实派车班组">
            {{ answers.真实派车班组.派车编号 }}｜{{ answers.真实派车班组.发车时段 }}｜
            方案 {{ answers.真实派车班组.方案编号 }}｜发布单 {{ answers.真实派车班组.发布编号 }}
          </template>
          <template v-else>在下方“发车时段派车登记”中由有效方案班组确认发车</template>
        </span>
      </article>
      <article class="answer-card" data-testid="answer-effective-time">
        <span class="stat-label">OFF-281 原废止生效时间</span>
        <strong class="answer-main mono" :data-effective-time="answers?.原废止生效时间?.原废止生效时间 ?? ''">
          {{ answers?.原废止生效时间?.原废止生效时间 ?? '—' }}
        </strong>
        <span class="answer-sub">
          {{ answers?.原废止生效时间?.回执编号 ?? 'RC-OFF-281' }}｜
          受理 {{ answers?.原废止生效时间?.受理时间 ?? '2026-12-04 09:12:05' }}｜方案 EP-490
        </span>
      </article>
      <article class="answer-card" data-testid="answer-earliest-basis">
        <span class="stat-label">最早已发车巡查的原依据</span>
        <strong class="answer-main" :data-plan="answers?.最早已发车巡查原依据?.原依据方案编号 ?? ''">
          {{ answers?.最早已发车巡查原依据?.发布编号 ?? 'PAT-601' }} 采用
          {{ answers?.最早已发车巡查原依据?.原依据方案编号 ?? 'EP-490' }}
        </strong>
        <span class="answer-sub">
          办理时间 {{ answers?.最早已发车巡查原依据?.办理时间 ?? '2026-12-04 06:50:00' }}｜
          发车 {{ answers?.最早已发车巡查原依据?.发车时间 ?? '2026-12-04 07:20:00' }}｜
          {{ answers?.最早已发车巡查原依据?.班组 ?? '龙池巡查一班（林巡班组）' }}
        </span>
      </article>
    </div>

    <!-- 废止申请与回执 -->
    <section class="panel" data-testid="receipt-panel">
      <h3>应急方案废止申请与回执（EP-490 两笔申请相互独立）</h3>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>申请编号</th>
              <th>受理方案</th>
              <th>申请状态 / 回执结果</th>
              <th>受理时间</th>
              <th>废止生效时间</th>
              <th>回执编号</th>
              <th>回包送达</th>
              <th>回执恢复</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="req in state?.abolition_requests ?? []"
              :key="String(req.id)"
              :data-testid="`receipt-row-${req.申请编号}`"
              :data-request-no="req.申请编号"
            >
              <td><strong>{{ req.申请编号 }}</strong></td>
              <td>{{ req.方案编号 }} {{ req.方案名称 }}</td>
              <td>
                <span class="tag" :class="req.status === '已生效' ? 'tag-ok' : 'tag-warn'">{{ req.status }}</span>
                <div class="cell-sub">{{ req.回执结果 }}</div>
              </td>
              <td class="mono">{{ req.受理时间 }}</td>
              <td class="mono" :data-effective="req.生效时间">{{ req.生效时间 }}</td>
              <td class="mono">{{ req.回执编号 }}</td>
              <td class="cell-sub">{{ req.回包送达 }}</td>
              <td class="row-actions">
                <button
                  class="link"
                  :data-testid="`recover-${req.申请编号}`"
                  type="button"
                  :disabled="busy === req.申请编号"
                  @click="recoverReceipt(req.申请编号, false)"
                >
                  恢复回执
                </button>
                <button
                  class="link"
                  :data-testid="`retry-normal-${req.申请编号}`"
                  type="button"
                  :disabled="busy === req.申请编号"
                  @click="recoverReceipt(req.申请编号, true)"
                >
                  正常重试
                </button>
                <button
                  v-if="req.申请编号 === 'OFF-281'"
                  class="link danger"
                  data-testid="fault-recover-OFF-281"
                  type="button"
                  :disabled="busy === 'fault-OFF-281'"
                  @click="faultRecoverOff281"
                >
                  模拟断连后恢复
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <article
        v-for="receipt in visibleReceipts"
        :key="receipt.申请编号"
        class="receipt-card"
        :data-testid="`receipt-card-${receipt.申请编号}`"
        :data-receipt-no="receipt.回执编号"
        :data-plan-code="receipt.方案编号"
        :data-effective-time="receipt.废止生效时间"
      >
        <div class="receipt-head">
          <strong>废止回执 {{ receipt.回执编号 }}</strong>
          <span class="tag tag-ok">{{ receipt.回执结果 }}</span>
          <span v-if="receipt.重试回放" class="tag tag-info">幂等回放</span>
        </div>
        <dl class="receipt-grid">
          <dt>申请编号</dt><dd>{{ receipt.申请编号 }}</dd>
          <dt>受理的方案</dt>
          <dd>{{ receipt.受理方案?.方案编号 ?? receipt.方案编号 }}｜{{ receipt.受理方案?.方案名称 ?? receipt.方案名称 }}
            <span class="cell-sub">（{{ receipt.受理方案?.响应级别 ?? '' }} / {{ receipt.受理方案?.关联隐患点 ?? receipt.关联隐患点 }}）</span>
          </dd>
          <dt>受理时间</dt><dd class="mono">{{ receipt.受理时间 }}</dd>
          <dt>废止生效时间</dt><dd class="mono strong">{{ receipt.废止生效时间 }}</dd>
          <dt>回包状态</dt><dd>{{ receipt.回包送达 || '回执已生成' }}</dd>
        </dl>
      </article>
    </section>

    <!-- 巡查发布单 -->
    <section class="panel" data-testid="publication-panel">
      <h3>巡查发布列表（与应急方案工作台同受废止回执影响）</h3>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>发布编号</th>
              <th>班组</th>
              <th>发车时段</th>
              <th>当前采用方案</th>
              <th>原依据（快照）</th>
              <th>办理时间</th>
              <th>发车时间 / 派车单</th>
              <th>状态</th>
              <th>接续办理</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="pub in state?.patrol_publications ?? []"
              :key="String(pub.id)"
              :data-testid="`publication-row-${pub.发布编号}`"
              :data-status="pub.status"
            >
              <td><strong>{{ pub.发布编号 }}</strong></td>
              <td>{{ pub.班组 }}</td>
              <td class="mono">{{ pub.发车时段 }}</td>
              <td>
                <span :class="planCodeClass(pub.采用方案编号)">{{ pub.采用方案编号 }}</span>
                <div class="cell-sub">{{ pub.依据方案名称 }}</div>
              </td>
              <td>
                <span class="mono">{{ pub.原依据方案编号 }}</span>
                <div class="cell-sub">{{ pub.办理时间 }}</div>
              </td>
              <td>
                <template v-if="pub.发车时间">
                  <span class="mono">{{ pub.发车时间 }}</span>
                  <div class="cell-sub mono">{{ pub.派车编号 }}</div>
                </template>
                <span v-else class="muted">未出发</span>
              </td>
              <td><span class="tag" :class="pubStatusClass(pub.status)">{{ pub.status }}</span></td>
              <td class="row-actions">
                <template v-if="pub.发布编号 === 'PAT-613'">
                  <select
                    v-model="alternativePlan"
                    class="inline-select"
                    data-testid="alternative-plan-PAT-613"
                    aria-label="选择替代方案"
                  >
                    <option v-for="plan in alternativePlans" :key="String(plan.id)" :value="String(plan.方案编号)">
                      {{ plan.方案编号 }} {{ plan.方案名称 }}（{{ plan.status }}）
                    </option>
                  </select>
                  <button
                    class="link"
                    data-testid="resume-PAT-613"
                    type="button"
                    :disabled="busy === 'resume-PAT-613'"
                    @click="resumePat613"
                  >
                    按替代方案恢复办理
                  </button>
                  <button
                    class="link danger"
                    data-testid="dispatch-PAT-613-attempt"
                    type="button"
                    :disabled="busy === 'dispatch-PAT-613'"
                    @click="attemptPat613Dispatch"
                  >
                    尝试同段发车
                  </button>
                </template>
                <span v-else-if="pub.发布编号 === 'PAT-614'" class="muted">
                  在下方面板确认发车登记
                </span>
                <span v-else class="muted">废止前已归档快照</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 派车登记 -->
    <section class="panel" data-testid="dispatch-panel">
      <h3>当天唯一剩余发车时段派车登记</h3>
      <p class="slot-line" data-testid="slot-afternoon">
        唯一剩余时段：<strong class="mono">{{ state?.slot_afternoon ?? '2026-12-04 15:00-16:00' }}</strong>
        （一次时段只能登记一份派车结果；EP-490 已废止，不可选用）
      </p>
      <form class="dispatch-form" data-testid="dispatch-form" @submit.prevent="confirmDispatch">
        <label class="form-field">
          <span>出车班组</span>
          <input v-model="dispatchForm.crew" data-testid="dispatch-crew" />
        </label>
        <label class="form-field">
          <span>实际采用方案（必须仍有效）</span>
          <select v-model="dispatchForm.plan_code" data-testid="dispatch-plan">
            <option
              v-for="plan in state?.plans ?? []"
              :key="String(plan.id)"
              :value="String(plan.方案编号)"
              :disabled="!isPlanUsable(String(plan.方案编号))"
            >
              {{ plan.方案编号 }} {{ plan.方案名称 }}（{{ plan.status }}{{ isPlanUsable(String(plan.方案编号)) ? '' : '·不可用' }}）
            </option>
          </select>
        </label>
        <label class="form-field">
          <span>关联巡查发布单</span>
          <select v-model="dispatchForm.publication_code" data-testid="dispatch-publication">
            <option value="">不关联发布单</option>
            <option v-for="pub in state?.patrol_publications ?? []" :key="String(pub.id)" :value="pub.发布编号">
              {{ pub.发布编号 }}｜{{ pub.班组 }}｜{{ pub.发车时段 }}
            </option>
          </select>
        </label>
        <button class="btn primary" data-testid="dispatch-confirm" type="submit" :disabled="busy === 'dispatch'">
          {{ busy === 'dispatch' ? '登记中…' : '确认发车并登记派车结果' }}
        </button>
      </form>
      <p v-if="dispatchFeedback" class="scenario-message" :class="dispatchFeedback.kind" data-testid="dispatch-result">
        {{ dispatchFeedback.text }}
      </p>

      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>派车编号</th><th>发车时段</th><th>班组</th><th>巡查发布单</th><th>采用方案</th><th>登记时间</th><th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="dsp in state?.dispatch_records ?? []" :key="String(dsp.id)" :data-testid="`dispatch-row-${dsp.派车编号}`">
              <td class="mono"><strong>{{ dsp.派车编号 }}</strong></td>
              <td class="mono">{{ dsp.发车时段 }}</td>
              <td>{{ dsp.班组 }}</td>
              <td class="mono">{{ dsp.发布编号 || '—' }}</td>
              <td><span :class="planCodeClass(dsp.方案编号)">{{ dsp.方案编号 }}</span></td>
              <td class="mono">{{ dsp.登记时间 }}</td>
              <td><span class="tag tag-ok">{{ dsp.status }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 剧本执行轨迹 -->
    <section v-if="trace.length" class="panel" data-testid="play-trace">
      <h3>完整处置链执行轨迹</h3>
      <ol class="trace-list">
        <li v-for="(step, idx) in trace" :key="idx" :data-testid="`trace-step-${idx}`" :data-ok="step.ok ? 'true' : 'false'">
          <span class="trace-badge" :class="step.ok ? 'tag-ok' : (step.expected_blocked ? 'tag-warn' : 'tag-err')">
            {{ step.ok ? '成功' : (step.expected_blocked ? '按规则拦截' : '失败') }}
          </span>
          <div>
            <strong>{{ step.step }}</strong>
            <div class="cell-sub">{{ step.message }}</div>
          </div>
        </li>
      </ol>
    </section>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  getAbolitionRequest,
  getScenarioState,
  playScenario,
  registerDispatch,
  resetScenario,
  resumePatrolPublication,
  submitAbolition,
} from '@/api/scenario'
import type { PlayTraceStep, ScenarioState } from '@/api/scenario'
import type { AbolitionReceipt } from '@/data/types'

type Feedback = { kind: 'ok' | 'err'; text: string }
type BusyKey = string | false

const state = ref<ScenarioState | null>(null)
const loading = ref(false)
const busy = ref<BusyKey>(false)
const anyBusy = computed(() => busy.value !== false)
const message = ref<Feedback | null>(null)
const dispatchFeedback = ref<Feedback | null>(null)
const receipts = ref<Record<string, AbolitionReceipt>>({})
const trace = ref<PlayTraceStep[]>([])

const alternativePlan = ref('EP-491')
const dispatchForm = ref({
  crew: '龙池巡查三班（何安班组）',
  plan_code: 'EP-491',
  publication_code: 'PAT-614',
})

const answers = computed(() => state.value?.answers ?? null)

const effectivePlanCodes = computed(() => new Set(
  (state.value?.abolition_receipts ?? [])
    .filter((r) => r.申请状态 === '已生效')
    .map((r) => r.方案编号),
))

function isPlanUsable(code: string): boolean {
  const plan = state.value?.plans.find((p) => String(p.方案编号) === code)
  if (!plan) return false
  if (effectivePlanCodes.value.has(code)) return false
  return plan.status === '已发布'
}

const alternativePlans = computed(() =>
  (state.value?.plans ?? []).filter(
    (p) => String(p.关联隐患点 ?? '') === 'HP-25006' && isPlanUsable(String(p.方案编号)),
  ),
)

const visibleReceipts = computed(() => {
  const keys = new Set<string>([
    ...(state.value?.abolition_requests ?? []).map((r) => r.申请编号),
    ...Object.keys(receipts.value),
  ])
  return [...keys]
    .map((no) => receipts.value[no] ?? state.value?.abolition_receipts.find((r) => r.申请编号 === no))
    .filter((r): r is AbolitionReceipt => Boolean(r))
})

function planCodeClass(code: string): string {
  if (effectivePlanCodes.value.has(code)) return 'plan-badge plan-dead'
  return isPlanUsable(code) ? 'plan-badge plan-ok' : 'plan-badge plan-muted'
}

function pubStatusClass(status: string): string {
  if (status === '已发车') return 'tag-ok'
  if (status === '已改按替代方案') return 'tag-info'
  if (status === '已受理') return 'tag-warn'
  return 'tag-muted'
}

async function loadState(): Promise<void> {
  loading.value = true
  try {
    state.value = await getScenarioState()
  } catch (error) {
    message.value = { kind: 'err', text: error instanceof Error ? error.message : '场景状态读取失败' }
  } finally {
    loading.value = false
  }
}

function showError(error: unknown, fallback: string): Feedback {
  return { kind: 'err', text: error instanceof Error ? error.message : fallback }
}

async function recoverReceipt(requestNo: string, viaRetry: boolean): Promise<void> {
  busy.value = requestNo
  message.value = null
  try {
    if (viaRetry) {
      const result = await submitAbolition({ request_no: requestNo })
      if (!result.ok) throw new Error(result.message || '废止申请重试失败')
      if (result.receipt) receipts.value[requestNo] = result.receipt
    } else {
      const result = await getAbolitionRequest(requestNo)
      receipts.value[requestNo] = result.receipt
    }
    const receipt = receipts.value[requestNo]
    message.value = {
      kind: 'ok',
      text: `已恢复同一笔废止回执 ${receipt.回执编号}：受理方案 ${receipt.方案编号}，原废止生效时间 ${receipt.废止生效时间}（重试不改变原结果）。`,
    }
    await loadState()
  } catch (error) {
    message.value = showError(error, '回执恢复失败')
  } finally {
    busy.value = false
  }
}

async function faultRecoverOff281(): Promise<void> {
  busy.value = 'fault-OFF-281'
  message.value = null
  try {
    try {
      await submitAbolition({ request_no: 'OFF-281', fault: 'drop' })
    } catch (error) {
      message.value = {
        kind: 'err',
        text: `回包在送达前断开：${error instanceof Error ? error.message : '网络错误'}。服务端状态已落库，正在凭 OFF-281 恢复原回执…`,
      }
    }
    const result = await getAbolitionRequest('OFF-281')
    receipts.value['OFF-281'] = result.receipt
    message.value = {
      kind: 'ok',
      text: `无响应恢复成功：OFF-281 原回执 ${result.receipt.回执编号} 已找回，生效时间仍为 ${result.receipt.废止生效时间}（未被 OFF-282 回执替代）。`,
    }
    await loadState()
  } catch (error) {
    message.value = showError(error, '断连恢复失败')
  } finally {
    busy.value = false
  }
}

async function resumePat613(): Promise<void> {
  busy.value = 'resume-PAT-613'
  message.value = null
  try {
    const result = await resumePatrolPublication('PAT-613', alternativePlan.value)
    if (!result.ok) throw new Error(result.message || '替代方案接续失败')
    message.value = { kind: 'ok', text: result.message }
    await loadState()
  } catch (error) {
    message.value = showError(error, 'PAT-613 接续失败')
  } finally {
    busy.value = false
  }
}

async function attemptPat613Dispatch(): Promise<void> {
  busy.value = 'dispatch-PAT-613'
  dispatchFeedback.value = null
  try {
    const pub = state.value?.patrol_publications.find((p) => p.发布编号 === 'PAT-613')
    const result = await registerDispatch({
      发车时段: pub?.发车时段 ?? '2026-12-04 15:00-16:00',
      班组: pub?.班组 ?? '龙池巡查二班（杨巡班组）',
      方案编号: pub?.采用方案编号 || alternativePlan.value,
      发布编号: 'PAT-613',
    })
    if (!result.ok) {
      dispatchFeedback.value = { kind: 'err', text: result.message }
      message.value = { kind: 'err', text: `PAT-613 同段发车被规则拦截：${result.message}` }
    } else {
      dispatchFeedback.value = { kind: 'ok', text: result.message }
      await loadState()
    }
  } catch (error) {
    dispatchFeedback.value = showError(error, 'PAT-613 发车登记失败')
  } finally {
    busy.value = false
  }
}

async function confirmDispatch(): Promise<void> {
  busy.value = 'dispatch'
  dispatchFeedback.value = null
  try {
    const result = await registerDispatch({
      发车时段: state.value?.slot_afternoon ?? '2026-12-04 15:00-16:00',
      班组: dispatchForm.value.crew,
      方案编号: dispatchForm.value.plan_code,
      发布编号: dispatchForm.value.publication_code || undefined,
    })
    if (!result.ok) {
      dispatchFeedback.value = { kind: 'err', text: result.message }
      return
    }
    dispatchFeedback.value = { kind: 'ok', text: result.message }
    message.value = { kind: 'ok', text: `派车成功：${dispatchForm.value.crew} 接到真实派车，方案 ${dispatchForm.value.plan_code}。` }
    await loadState()
  } catch (error) {
    dispatchFeedback.value = showError(error, '派车登记失败')
  } finally {
    busy.value = false
  }
}

async function playFullScript(): Promise<void> {
  busy.value = 'play'
  message.value = null
  try {
    const result = await playScenario()
    trace.value = result.trace
    state.value = result.state
    const blocked = result.trace.filter((step) => !step.ok && step.expected_blocked).length
    message.value = {
      kind: 'ok',
      text: `完整处置剧本执行完成（${result.trace.length} 步，其中 ${blocked} 步为时段唯一性的预期拦截）。`,
    }
  } catch (error) {
    message.value = showError(error, '剧本执行失败')
  } finally {
    busy.value = false
  }
}

async function resetAll(): Promise<void> {
  busy.value = 'reset'
  message.value = null
  try {
    const result = await resetScenario()
    state.value = result.state
    receipts.value = {}
    trace.value = []
    dispatchFeedback.value = null
    alternativePlan.value = 'EP-491'
    dispatchForm.value = {
      crew: '龙池巡查三班（何安班组）',
      plan_code: 'EP-491',
      publication_code: 'PAT-614',
    }
    message.value = { kind: 'ok', text: '剧本已重置为 OFF-281 回包断开后的初始状态，可重新逐步检验。' }
  } catch (error) {
    message.value = showError(error, '重置失败')
  } finally {
    busy.value = false
  }
}

onMounted(loadState)
</script>

<style scoped>
.scenario-page h3 {
  font-size: 16px;
  margin: 0 0 10px;
  color: #192e27;
}
.panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px;
  margin: 16px 0;
}
.answer-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 12px;
  margin: 14px 0;
}
.answer-card {
  background: #fff;
  border: 1px solid var(--border);
  border-top: 3px solid #708c70;
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.answer-main {
  font-size: 18px;
  line-height: 1.4;
  color: #163e32;
}
.answer-sub {
  font-size: 12px;
  color: var(--muted);
  line-height: 1.6;
}
.mono {
  font-family: 'IBM Plex Mono', ui-monospace, monospace;
  font-size: 12.5px;
}
.strong {
  font-weight: 700;
}
.muted {
  color: var(--muted);
  font-size: 12px;
}
.cell-sub {
  font-size: 12px;
  color: var(--muted);
  margin-top: 2px;
  line-height: 1.5;
}
.scenario-message {
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  margin: 10px 0;
  border: 1px solid transparent;
  white-space: pre-wrap;
}
.scenario-message.ok {
  background: #eef7ec;
  border-color: #b9d8b2;
  color: #23501f;
}
.scenario-message.err {
  background: #fdf0ee;
  border-color: #f0c2bb;
  color: #b42318;
}
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  white-space: nowrap;
}
.tag-ok { background: #e3f3e0; color: #23501f; }
.tag-warn { background: #fdf3dd; color: #8a5a00; }
.tag-err { background: #fde7e4; color: #b42318; }
.tag-info { background: #e4edfb; color: #1f4e9e; }
.tag-muted { background: #eef1ef; color: #50665e; }
.plan-badge {
  display: inline-block;
  padding: 1px 7px;
  border-radius: 6px;
  font-family: 'IBM Plex Mono', ui-monospace, monospace;
  font-size: 12px;
  font-weight: 700;
}
.plan-ok { background: #e3f3e0; color: #23501f; }
.plan-dead { background: #fde7e4; color: #b42318; text-decoration: line-through; }
.plan-muted { background: #eef1ef; color: #50665e; }
.link.danger { color: #b42318; }
.receipt-card {
  margin-top: 14px;
  border: 1px solid #b9d8b2;
  border-radius: 10px;
  background: #f7fbf5;
  padding: 14px 16px;
}
.receipt-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
  font-size: 15px;
}
.receipt-grid {
  display: grid;
  grid-template-columns: 130px 1fr;
  gap: 6px 14px;
  margin: 0;
}
.receipt-grid dt {
  font-size: 12px;
  color: var(--muted);
}
.receipt-grid dd {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
}
.inline-select {
  min-height: 34px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 4px 8px;
  font-size: 12.5px;
  max-width: 260px;
  margin-bottom: 4px;
  width: 100%;
}
.slot-line {
  font-size: 13px;
  background: #f4f7f3;
  border-radius: 8px;
  padding: 10px 12px;
}
.dispatch-form {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
  align-items: end;
  margin: 12px 0;
}
.form-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 12px;
  color: var(--muted);
}
.form-field input,
.form-field select {
  font: inherit;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 8px;
  color: #192e27;
  background: #fff;
}
.trace-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.trace-list li {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  background: #f7f9f7;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
}
.trace-badge {
  flex-shrink: 0;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
}
</style>
