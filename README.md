# 地质灾害隐患点管理系统

地质工程师、监测员和应急指挥员共同管理地质灾害隐患点巡查监测，记录变形数据和触发因素，核验预警等级后启动应急响应方案。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 隐患点登记 | `hazard_point` | 隐患点 | 隐患点编号、灾害类型、地理位置 |
| 监测设备 | `monitor_device` | 仪器档案 | 设备编号、设备类型、安装位置 |
| 位移监测 | `displacement_data` | 位移数据 | 关联设备、水平位移、垂直位移 |
| 降雨记录 | `rainfall_record` | 降雨数据 | 监测站点、小时雨量、日累计雨量 |
| 巡查路线 | `patrol_route` | 巡查方案 | 路线名称、途经隐患点、巡查周期 |
| 现场检查 | `site_inspect` | 检查记录 | 检查隐患点、检查项目、检查结果 |
| 应急方案 | `emergency_plan` | 应急预案 | 方案名称、适用灾种、响应级别 |
| 疏散演练 | `evacuation_drill` | 演练记录 | 演练方案、演练区域、参与人数 |
| 预警发布 | `early_warning` | 预警信息 | 预警编号、隐患点、预警等级 |
| 避让搬迁 | `relocate_record` | 搬迁档案 | 隐患点、受威胁户数、受威胁人数 |
| 地质调查 | `geology_survey` | 调查报告 | 调查区域、地层岩性、构造特征 |
| 专家评审 | `expert_review` | 评审意见 | 评审项目、评审专家、评审意见 |
| 工程治理 | `engineering_treat` | 治理工程 | 关联隐患点、工程类型、承建单位 |
| 资金拨付 | `fund_allocate` | 资金台账 | 项目名称、资金来源、申请金额 |
| 无人机巡查 | `drone_survey` | 航拍任务 | 任务区域、飞行路线、拍摄分辨率 |
| 卫星InSAR | `satellite_insar` | 形变分析 | 分析区域、数据源、形变速率 |
| 科普宣传 | `public_education` | 宣传活动 | 活动主题、宣传形式、受众群体 |
| 值班安排 | `duty_schedule` | 值班记录 | 值班人员、值班时段、值班区域 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 废止回执与巡查派车剧本（EP-490 / OFF-281 / PAT-613）

工作台「应急方案 → 废止方案」曾出现“点击报错、刷新后方案却已废止”：动作服务在事务
提交后返回时，路由里写成了 `ActionResult(ok is not None, ...)`，引用了未定义的
`ok`，构造响应时抛 `NameError` → 客户端收到 500，而废止状态已经落库。
现已改为 `ActionResult(ok=entry is not None, ...)`，并让废止动作走
`app/services/abolition.py` 的申请/回执台账：

- 每笔废止申请（`OFF-####`）是独立幂等聚合，拥有独立回执（`RC-OFF-####`）；
  申请编号即幂等键，同一 `OFF-281` 重试只回放它自己的原回执与原生效时间
  `2026-12-04 09:12:05`，不会把第二笔申请 `OFF-282` 的回执当成它的成功回执。
- 巡查路线的「发布方案」动作（`PatrolRouteService`）在流转前核对废止回执：
  采用已废止方案（EP-490 / `RC-OFF-281`）一律拦截并提示仍有效的替代方案 EP-491。
- 废止前已发布的巡查单 PAT-601 保留“当时采用 EP-490 + 办理时间 06:50”的快照。
- PAT-613 取得受理但未出发，废止生效后不能继续用 EP-490；可在调度台明确选择
  EP-491 接续；另一个班组（龙池巡查三班·何安班组，PAT-614）用 EP-491 登记
  当天唯一剩余时段 `2026-12-04 15:00-16:00` 的派车结果 `DSP-20261204-1500`；
  同一时段第二次派车登记被唯一性规则拒绝。

专用接口（固定路径，先于 `/{module}` 注册）：

| 方法与路径 | 作用 |
| --- | --- |
| `GET /api/abolition-requests` | 两笔废止申请与各自回执 |
| `GET /api/abolition-requests/{OFF-281}` | 凭申请编号恢复同一笔废止回执 |
| `POST /api/abolition-requests` | 提交/幂等重试废止申请；`fault:"drop"` 在落库后断开回包，`fault:"hold"` 挂起回包 |
| `GET /api/patrol-publications` / `/{PAT-613}` | 巡查发布单与原依据快照 |
| `POST /api/patrol-publications/{PAT-613}/resume` | 明确选择替代方案接续（`alternative_plan_code=EP-491`） |
| `GET/POST /api/dispatch-records` | 派车结果台账；方案有效性 + 发车时段唯一 |
| `GET /api/scenario/state`、`/api/scenario/answers` | 剧本总览与三问结论 |
| `POST /api/scenario/reset`、`/api/scenario/play` | 重置剧本 / 按指定顺序一键执行处置链 |

前端新增导航页「废止回执·派车调度」（`/scenario`，`frontend/src/views/ScenarioView.vue`），
关键自动化锚点：`recover-OFF-281`、`retry-normal-OFF-281`、`fault-recover-OFF-281`、
`receipt-card-OFF-281`、`alternative-plan-PAT-613`、`resume-PAT-613`、
`dispatch-confirm`、`dispatch-PAT-613-attempt`、`scenario-answers`、`play-script`、`scenario-reset`。

端到端核验（仅标准库，需先启动后端）：

```bash
python3 scripts/verify_scenario_e2e.py
```

该脚本覆盖 64 项断言，含通用动作 200 回传、回执隔离、故障断连后恢复、
发布回执核对、时段唯一派车、替代方案接续、废止前快照与三问结论。
