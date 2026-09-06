# IntentFlow V0.2

独立 FDE / IDE 软件工程工作台。Core 管事实，Skill 管方法，LLM 管建议，Git 管变化，Evidence 管结果。

V0.2 无需 Trae、Spec Kit Runtime 或大模型即可完成：
原始证据 → 人工确认问题 → 提案与规格 → 工程意图 → 外部代码变更 → Git 与测试验证 → 运行证据 → 效果评估 → 下一轮变更。

## 一键启动（Windows）

双击 **start-intentflow.cmd**，浏览器打开 **http://127.0.0.1:8765**。
保持启动窗口运行，Ctrl+C 停止。第一次需要 Python 3.11+、Git、Node.js 20.19+/22.12+ 和网络安装依赖。
当前主机依赖与 Web 构建已准备好。启动器等待 API 健康检查通过后才打开浏览器。

```powershell
.\start-intentflow.cmd -Port 8765
.\start-intentflow.cmd -NoBrowser
```

V0.1 可选 Trae 入口保留为 **start-speckit-trae.ps1**。默认启动器不启动任何 Coding Agent。

## 第一次使用

1. 点击「新建项目」：选择空白项目、已有 Git 仓库，或校园活动半成品案例。
2. 项目页阅读 README、目录与提交历史；「理解项目」提供结构化向导。
3. 「问题与证据」阅读或添加原始材料，点击「分析证据」，逐步填写并人工确认问题。
4. 「需求与规格」选择已确认问题，填写需求、业务规则、成功标准和变更价值。GO 提案才生成正式需求与规格。
5. 「工程意图」对照左侧规格设计合同，确认允许/保护范围、保护行为、不变量、测试命令和现场目标。
6. 「变更与验证」记录 baseline commit，在外部 IDE/终端修改代码并提交，再返回页面提交 final commit 执行真实验证。
7. 「效果评估」录入对应验证的 After 运行证据和指标，完成评估向导，确认 CLOSE / OBSERVE / ADJUST / ROLLBACK。
8. 新问题只保存为候选。在「问题与证据」再次分析、确认，才开始下一轮。

空白项目可以稍后在项目页连接 Git 仓库。所有来源都可以通过「查看追溯链」检查。
工程对象确认后保留为不可变记录；修订通过新的分析/确认形成新记录，旧证据继续保留。

## 验证合同

- allowed_scope / protected_scope：仓库相对 glob，例如 src/**。
- preservation_tests：保护行为回归命令，L2。
- acceptance_tests：不变量/验收测试命令，L3。
- 每条测试为 JSON 参数数组，例如 `["{python}", "-m", "unittest", "discover", "-s", "tests"]`。
- field_target：数值比较，例如 `error_count == 0`、`latency_ms <= 200`。
- L1 真实 Git diff 对比固定 SHA；重命名前后路径均参与校验。
- L2/L3 在 final commit 的隔离副本执行，shell=False，每条命令最多 60 秒。
- 保护范围违规、允许范围外改动、测试失败均 REJECT。未提交工作区文件不影响已提交版本的验证。
- L4 单独比较现场指标。实现 PASS 不等于现场目标达成。
- 人工选择 CLOSE 时，必须实现 PASS、现场目标达成且没有新问题。
- 保护行为/不变量由用户确认的测试覆盖；系统不做任意自然语言约束的形式化证明。
- 执行测试使用当前用户权限；本地原型仅用于可信仓库。页面提交验证前会再次明确执行确认。

## 结构与独立性

| 层 | 目录 | 职责 |
|---|---|---|
| Web | apps/web | Vue 3 + TypeScript + Vite + Element Plus，六个业务入口 |
| API | apps/api | FastAPI / Pydantic，本地 REST API |
| Core | intentflow_core | 领域约束、SQLAlchemy 存储、确认与追溯、共享确定性规则 |
| 方法 | skill_runtime、skills | 六个 schema 驱动 Skill，人工模式默认可用 |
| 基础设施 | adapters/git、adapters/llm | Git 提交验证、可选模型建议 |
| 兼容 | adapters/speckit、extensions/intentflow、presets/intentflow | V0.1 可选兼容层 |
| 案例 | examples/blank-project、examples/campus-activity-half-finished | 空白模板及半成品源代码、测试、原始材料 |

正式对象保存在项目隔离的 Artifact 表，以 kind 区分 Evidence / Problem / Requirement / ChangeProposal / Specification / EngineeringIntent / ChangeRecord / Verification / RuntimeEvidence / EngineeringEvaluation。
JSON Schema 校验业务字段，Core 校验来源类型、所属项目、确认门禁和流程状态。
SkillRun 保存版本、输入快照、候选、人工决定及生成对象 ID。确认接口避免重复生成。

旧 V0.1 已完成演示仅为历史参考，不在 V0.2 案例目录或 API 加载路径中。测试答案只存在测试夹具中，不进入普通数据库和前端。

## 数据与配置

默认 SQLite 数据：`.intentflow-data/intentflow.db`。
导入案例的工作仓库：`.intentflow-data/repositories/<id>`。
新安装数据库为空，不执行工程对象种子初始化。

```powershell
$env:INTENTFLOW_DATA_DIR = 'D:\IntentFlowData'
$env:INTENTFLOW_DATABASE_URL = 'postgresql+psycopg://user:password@localhost/intentflow'
```

不设置 DATABASE_URL 就使用 SQLite。PostgreSQL 驱动和 SQLAlchemy 映射已配置；本次本机验收使用 SQLite。

可选模型：设置 INTENTFLOW_LLM_URL（完整 chat-completions 兼容接口）、INTENTFLOW_LLM_MODEL、INTENTFLOW_LLM_KEY 后重启。
只有用户在向导显式选择 LLM 模式才提交项目上下文与所选来源。返回数据先经 schema 校验，仅保存为候选，必须人工接受/修改/拒绝。
不提供默认密钥，模型不可直接写入正式对象或修改验证结论。

本版本为本地单用户原型，服务绑定 127.0.0.1，并限制 Host/Origin；不作为公网多用户服务部署。

## 开发与测试

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-v02.txt
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8765
# 另一个终端
cd apps\web
npm ci
npm run dev
npm run build
npm test
```

后端独立测试（不安装 Spec Kit、不启动 Trae、不配置 LLM）：

```powershell
.\.venv\Scripts\python.exe -m pytest tests\v02 -q
```

浏览器验收使用独立测试数据库，避免把测试答案写入正式工作区：

```powershell
$env:INTENTFLOW_DATA_DIR = (Join-Path (Get-Location) '.intentflow-data\browser-tests')
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8766
# 另一个终端
cd apps\web
npx playwright install chromium
npm run test:e2e
```

API 文档：http://127.0.0.1:8765/docs。
FastAPI 挂载生产 Web 静态产物，开发环境由 Vite 代理 /api。
参考官方说明：[FastAPI Static Files](https://fastapi.tiangolo.com/tutorial/static-files/)、[Vite Getting Started](https://vite.dev/guide/)。

## 上游与后续

源自 [GitHub Spec Kit](https://github.com/github/spec-kit)，保留 Git 历史与原 MIT License。
Phase 0 迁移清单见 reports/V0.2-migration.md；V0.1 使用说明归档为 reports/V0.1-README.md。
V0.2 不修改 specify_cli 核心。WorkBuddy 与 Spec Kit 双向工件导入导出留待后续适配。
