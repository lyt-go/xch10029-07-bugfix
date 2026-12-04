<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <RouterLink
          v-if="meta.key === 'emergency_plan' || meta.key === 'patrol_route'"
          to="/scenario"
          class="btn"
          data-testid="goto-scenario"
        >
          废止回执·派车调度台
        </RouterLink>
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div
      v-if="actionReceipt"
      class="receipt-banner"
      data-testid="action-receipt"
      :data-receipt-no="actionReceipt.回执编号"
      :data-request-no="actionReceipt.申请编号"
      :data-plan-code="actionReceipt.方案编号"
      :data-effective-time="actionReceipt.废止生效时间"
    >
      <div class="receipt-banner-head">
        <strong>废止回执 {{ actionReceipt.回执编号 }}（申请 {{ actionReceipt.申请编号 }}）</strong>
        <span class="receipt-tag">{{ actionReceipt.回执结果 }}</span>
        <button class="link receipt-close" type="button" @click="actionReceipt = null">关闭</button>
      </div>
      <div class="receipt-banner-body">
        <span>受理的方案：<strong>{{ actionReceipt.方案编号 }}</strong> {{ actionReceipt.方案名称 }}</span>
        <span>受理时间：{{ actionReceipt.受理时间 }}</span>
        <span>废止生效时间：<strong class="mono">{{ actionReceipt.废止生效时间 }}</strong></span>
        <span v-if="actionReceipt.重试回放" class="receipt-replay">同一申请编号幂等回放，原结果与生效时间不变</span>
      </div>
    </div>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <div
      v-if="meta.key === 'emergency_plan' && abolitionHints.length"
      class="receipt-hints"
      data-testid="emergency-receipts"
    >
      <article
        v-for="row in abolitionHints"
        :key="String(row.id)"
        class="receipt-hint-card"
        :data-testid="`workbench-receipt-${row['废止申请编号']}`"
        :data-request-no="row['废止申请编号']"
        :data-receipt-no="row['废止回执编号']"
        :data-plan-code="row['方案编号']"
        :data-effective-time="row['废止生效时间']"
      >
        <div class="receipt-hint-head">
          <strong>废止回执 {{ row['废止回执编号'] }}（申请 {{ row['废止申请编号'] }}）</strong>
          <span class="receipt-tag">废止成功</span>
        </div>
        <div class="receipt-hint-body">
          <span>受理的方案：<strong>{{ row['方案编号'] }}</strong> {{ row['方案名称'] }}</span>
          <span>废止生效时间：<strong class="mono">{{ row['废止生效时间'] }}</strong></span>
          <RouterLink to="/scenario" class="link receipt-hint-link">到回执调度台恢复/核对 →</RouterLink>
        </div>
      </article>
    </div>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td class="row-actions">
            <button
              v-for="action in meta.actions"
              :key="action"
              class="link"
              type="button"
              :data-testid="`action-${row.id}-${action}`"
              @click="runAction(action, row)"
            >
              {{ action }}
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 2" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" :required="meta.fields.slice(0, 3).includes(field)" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="errorMessage" class="error-text">{{ errorMessage }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  listEntries,
  moduleMeta,
  runAction as applyAction,
} from '@/api/backend-service'
import type { AbolitionReceipt, EntryRow } from '@/data/types'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const actionReceipt = ref<AbolitionReceipt | null>(null)
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

// 应急方案行上持久化的废止回执锚点（如 EP-490 ↔ OFF-281 / RC-OFF-281），
// 工作台首屏即可显示“这次废止成功及受理的方案”，不依赖丢失的那一次回包。
const abolitionHints = computed(() =>
  meta.key === 'emergency_plan'
    ? rows.value.filter((row) => Boolean(row['废止申请编号']))
    : [],
)

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  creating.value = true
  errorMessage.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    if (!result.ok) throw new Error(result.message)
    showCreate.value = false
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

async function runAction(action: string, row: EntryRow) {
  errorMessage.value = ''
  actionReceipt.value = null
  // 把业务锚点上下文带给动作接口：
  // - 废止方案携带行上挂的原始申请编号（EP-490 → OFF-281），重试恢复同一笔回执；
  // - 发布方案携带路线当前采用方案编号，供后端核对应急方案废止回执。
  const context: Record<string, string | undefined> = {}
  if (meta.key === 'emergency_plan' && action === '废止方案') {
    context.request_no = row['废止申请编号'] ? String(row['废止申请编号']) : undefined
  }
  if (meta.key === 'patrol_route' && action === '发布方案') {
    context.plan_code = row['采用方案编号'] ? String(row['采用方案编号']) : undefined
  }
  try {
    const result = await applyAction(meta.key, Number(row.id), action, context)
    if (!result.ok) throw new Error(result.message || '操作未成功')
    if (result.receipt) actionReceipt.value = result.receipt
    await reload()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '操作失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(reload)
</script>

<style scoped>
.receipt-banner {
  margin: 12px 0;
  border: 1px solid #b9d8b2;
  background: #f7fbf5;
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 13px;
  color: #23501f;
}
.receipt-banner-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}
.receipt-tag {
  background: #e3f3e0;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
}
.receipt-close {
  margin-left: auto;
  color: #50665e;
  font-size: 12px;
}
.receipt-banner-body {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  line-height: 1.7;
}
.receipt-banner-body .mono {
  font-family: 'IBM Plex Mono', ui-monospace, monospace;
}
.receipt-replay {
  color: #1f4e9e;
  background: #e4edfb;
  border-radius: 6px;
  padding: 0 8px;
}
.receipt-hints {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 10px;
  margin: 12px 0;
}
.receipt-hint-card {
  border: 1px solid #b9d8b2;
  background: #f7fbf5;
  border-radius: 10px;
  padding: 12px 14px;
  font-size: 13px;
  color: #23501f;
}
.receipt-hint-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
  flex-wrap: wrap;
}
.receipt-hint-body {
  display: flex;
  flex-direction: column;
  gap: 4px;
  line-height: 1.7;
}
.receipt-hint-body .mono {
  font-family: 'IBM Plex Mono', ui-monospace, monospace;
}
.receipt-hint-link {
  margin-top: 2px;
}
</style>
