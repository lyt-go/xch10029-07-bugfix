import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import RiskDashboard from '@/views/RiskDashboard.vue'
import ScenarioView from '@/views/ScenarioView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/risk', name: 'risk', component: RiskDashboard },
    { path: '/scenario', name: 'scenario', component: ScenarioView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router