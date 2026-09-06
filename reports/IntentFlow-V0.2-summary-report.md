# IntentFlow V0.2 开发与验收报告

日期：2026-09-06。分支：feat/intentflow-v0.2。开发基线：a73f6633。
本报告记录本地单用户原型的实现和验收边界。

## 结果

V0.2 已建立独立 Vue Web、FastAPI API、SQLAlchemy Core 和六个 Skill Runtime。
不启动 Trae、不调用 Spec Kit 工作流、不配置大模型，即可从空白/半成品项目完成工程闭环。
默认数据库为空；浏览器验收写入独立测试数据库，测试结论不预装到正常项目。

## Phase 0–8

| 阶段 | 交付 |
|---|---|
| Phase 0 | V0.2-migration.md，逐项审查 V0.1 依赖与迁移路径 |
| Phase 1 | Core rules 从 V0.1 抽离，旧脚本通过兼容委托复用，独立 Git adapter |
| Phase 2 | Project、Artifact、SkillRun 存储；JSON Schema + Core 类型/项目/状态约束；正式对象与输入快照 |
| Phase 3 | 六个 Skill 包，每包具备元数据、指令、输入/输出 schema、checklist、示例说明 |
| Phase 4 | FastAPI REST API，OpenAPI 文档；数据库事务与跨项目来源拒绝 |
| Phase 5 | 六个业务页面，结构化逐步向导、人工确认、来源查看、追溯链 |
| Phase 6 | baseline/final SHA、可选创建分支、外部开发、真实 Git diff、隔离副本测试 |
| Phase 7 | 可选通用 LLM JSON 建议 provider；schema 验证；人工接受/修改/拒绝门禁 |
| Phase 8 | 保留 Spec Kit Extension/Preset 和旧 Trae 启动入口；默认入口切换到 Web |

## 15 项验收对应证据

| 要求 | 验证 |
|---|---|
| 不启动 Trae | V0.2 启动器仅运行 Uvicorn；验收仅启动 Chromium |
| 不运行 Spec Kit 工作流 | Core/API 测试直接调用 Service/FastAPI；独立导入检查无 specify_cli |
| 无大模型 | health 显示 llm_enabled=false，浏览器选择 manual |
| 空白或半成品项目 | 三种创建入口；案例导入创建真实 Git 仓库 |
| 无预制 Problem | 导入后断言所有初始对象均为 Evidence |
| 无预制 Requirement | 同上；只有确认需求向导且提案 GO 后创建 |
| 无预制 Engineering Intent | 同上；合同必须人工核对后确认 |
| Skills 辅助分析 | 六个向导均在 Playwright 流程执行 |
| 正式 Engineering Intent | schema 与 checklist 校验后写入不可变正式记录 |
| 真实 Git Diff | 外部测试夹具修改源码并 Git commit，API 对比 SHA |
| 确定性验证 | 正常修复 PASS；保护路径/重命名/测试失败 REJECT |
| 新 Runtime Evidence | 页面录入观察与数值指标，关联 Verification |
| Outcome Evaluation | 实现结果、现场结果分开，Core 计算数值目标，人工确认下一动作 |
| 下一轮 Change | 新问题先为 Candidate；经确认规格/意图后创建第二个 ChangeRecord |
| Traceability | 所有对象保留来源 ID、时间与 SkillRun；页面可追溯至原始材料 |

## 测试

- pytest：22 passed（V0.2 10 项 + V0.1 Extension 8 项 + 历史演示业务 4 项）。
- Vitest：3 passed，检查数组/命令参数往返、格式错误和空白初始输出。
- Playwright Chromium：完整无 LLM 浏览器闭环通过，含六个 Skill 和第二轮变更。
- Vue TypeScript 检查与 Vite production build：通过。
- 启动器实际健康检查：status=ok、version=0.2.0、llm_enabled=false。
- 默认 /api/projects 返回 []。
- git diff --check：通过。

后端附加覆盖：跨项目引用、重复人工确认、提案 OBSERVE 不生成规格、缺少人工清单、模型建议不产生正式事实、已提交版本与未提交工作区隔离、受保护文件重命名、错误 CLOSE 拒绝、数据库重启持久化。
测试夹具的修复代码和工程答案只在测试进程中使用，不由案例加载器读取。

测试环境有 Starlette/httpx 的两条弃用警告；不影响通过结果。
Vite 提示 Element Plus 依赖包体积较大；本地原型构建正常，后续可按需拆包。
未重新运行约 7700 项完整上游测试；本次聚焦改变的 Core/API、V0.1 兼容接口及 Web。

## 数据、启动和使用

双击仓库根目录 start-intentflow.cmd，访问 http://127.0.0.1:8765。
启动器等待后端健康检查后才打开浏览器；保持窗口运行，Ctrl+C 停止。
默认持久数据位于 .intentflow-data，导入案例的可编辑仓库位于其中 repositories。
新用户点击「新建项目 → 教学案例」即可从原始材料开始。

六个一级页面：
项目 / 问题与证据 / 需求与规格 / 工程意图 / 变更与验证 / 效果评估。

## 实现边界

- 本地开发验收使用 SQLite；PostgreSQL URL、SQLAlchemy JSON 模型及 psycopg 驱动已支持，但本机未运行 PostgreSQL 服务验收。
- Optional LLM 已通过替身 provider 验证候选门禁；未配置密钥，也未对外调用付费模型。
- 不变量和保护行为依靠人工选择并确认的测试证明；不提供任意自然语言合同的形式化证明。
- 每条测试在 final commit 副本中执行，默认 60 秒超时，保留命令、退出码和尾部输出。测试具有当前用户权限，面向可信本地仓库。
- 当前没有多用户身份管理或公网部署能力；默认绑定 loopback，并拒绝外部 Origin/Host。
- 支持创建分支，不自动切换工作区；worktree 创建不是本次默认实现。
- Spec Kit 双向导入/导出及 WorkBuddy 实际适配留待后续。已有 V0.1 工件保留作历史参考，不加载进 V0.2 案例。

## 主要文件

- intentflow_core/models.py：项目、工程工件与 SkillRun 持久化
- intentflow_core/service.py：业务门禁、人工确认和闭环事务
- intentflow_core/rules.py：V0.1 抽离的确定性规则
- adapters/git/__init__.py：真实提交差异与隔离测试
- skill_runtime/__init__.py、skills/：知识包加载与 schema 校验
- apps/api/main.py：独立 REST API
- apps/web/src/App.vue：六个页面、向导和审阅操作
- tests/v02/test_workbench.py、apps/web/e2e/workbench.spec.ts：验收测试
- start-intentflow.ps1：独立 Web 启动
- start-speckit-trae.ps1：V0.1 可选兼容入口

上游 GitHub Spec Kit 历史及原 MIT License 保留，specify_cli 核心未修改。
