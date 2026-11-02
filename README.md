# IntentFlow V3

当前应用为 IntentFlow V3（构建版本 `3.1.0`）。八个项目阶段贯通项目理解、证据分析、需求与原型、工程设计、代码变更、验证与复验、运行评估和过程复盘。

打开首页即可选择已有项目，或创建物业管理完整示例、校园报名、库存扣减和预约冲突案例。所有项目共用一个流程；规则与架构约束进入同一项目的分析上下文，运行观察绑定当前基线和真实复验证据。案例创建独立代码副本，不需要模型密钥；现有项目与密钥配置不会被替换。当前功能与使用边界以 [IntentFlow V3 功能说明](docs/IntentFlow-V3-功能说明.md) 为准。

IntentFlow 是一个本地工程工作台：AI 帮助理解和分析，Core 固化正式工程事实，Git 记录真实变化，确定性证据决定验证结果，Human 负责最终确认。

项目管理：选中项目后，可在左侧点击“删除项目”，核对提示后删除项目数据；关联代码目录保留。详见[删除项目说明](docs/IntentFlow-V3-功能说明.md#24-删除项目)。

## 版本口径

| 名称 | 当前值 | 含义 |
|---|---|---|
| IntentFlow 产品代际 | V3 | 当前教学与工程工作台的产品代际 |
| IntentFlow 应用构建版本 | `3.1.0` | API、前端包和本地启动器共同核对的应用版本 |
| IntentFlow 工作流 | 八阶段 | 项目内流程结构，不是独立的软件包版本号 |
| Specify CLI 软件包 | `1.0.5.dev0` | 仓库保留的上游 Spec Kit / Specify CLI 包版本，与 IntentFlow V3 独立 |

分支名称不决定产品版本。`docs/IntentFlow-V1.0-操作手册.md`、`docs/IntentFlow-V2.0-开发计划.md` 和根 `CHANGELOG.md` 分别保存旧版 IntentFlow 或上游 Spec Kit 的历史语义，不代表当前 IntentFlow 应用版本。

完整流程：

```text
真实项目 / Benchmark Task
→ 项目理解 → 问题与证据 → 需求规格 → 工程意图
→ 外部软件变更 → L1-L4 工程验证 → 运行效果 → 下一轮改进
```

## 一键启动

运行条件与启动方法见 [项目运行要求说明](docs/项目运行要求说明.md)。

新电脑首次使用和后续日常使用统一双击 `start-intentflow.cmd`。首次启动时，它会按需在项目目录创建或修复 `.venv`、安装缺少的 Python/前端依赖、生成前端构建，然后启动应用；下载缺少的依赖时需要网络。使用前请先安装 Python 3.11+ 和受支持的 Node.js。

也可以从终端运行：

```powershell
.\start-intentflow.cmd
.\start-intentflow.cmd -Port 8877
.\start-intentflow.cmd -NoBrowser
.\start-intentflow.cmd -CheckOnly
```

默认地址为 http://127.0.0.1:8765。`start-intentflow.cmd` 会自动授权环境修复、依赖安装、Web 构建，以及项目目录搬迁后的内部仓库路径修复；路径修复只会把已失效的旧路径重新指向当前 `.intentflow-data/repositories` 下确实存在的同名仓库。再次启动时，它会在准备完成后关闭该端口上已确认的 IntentFlow 旧服务，再启动新服务并打开浏览器；其他程序占用端口时会报错，不会结束其进程。`-CheckOnly` 只检查环境、依赖、构建和端口，不修复、停止或启动服务。数据库迁移仍须显式使用 `-AllowDatabaseMigration`。保持新启动窗口运行，按 Ctrl+C 停止。

应用数据默认保存在项目根目录的 `.intentflow-data`。可以使用 `-DataDirectory <目录>` 将应用数据定向到独立目录，并使用 `-LogDirectory <目录>` 单独指定日志目录；这两个参数不会授权迁移、修复、安装或停止进程。首次使用和教学流程请先阅读 [IntentFlow V3 功能说明](docs/IntentFlow-V3-功能说明.md)。V1/V2 文档仅供理解历史演进和维护旧版本。

## 三种项目来源

- 空白项目：名称、说明、可选仓库和原始材料。
- Git 项目：URL 或本地路径、Branch、Base Commit、Problem Statement 和材料；工作副本克隆到 IntentFlow 数据目录。
- Benchmark / 半成品：读取 `BenchmarkProjectManifest`，保留 dataset、instance、repo、commit、language 和 task type。

Benchmark 的 `evaluation_only` 会在导入时剥离到 `.intentflow-data/evaluation-only/`。普通项目 API、Skill 输入、Artifact 和追溯链都不提供 gold patch、hidden tests 或 ground truth。

## AI 辅助与 Key 安全

项目创建时默认使用智谱 BigModel，模型配置为：

- `glm-4-flash-250414`（免费）
- `glm-4-flashx-250414`

`model_id` 可自由修改；默认列表不代表模型永久可用。API Key 写入独立 `.intentflow-data/.intentflow-secrets/`，数据库只保存 provider、model、credential_ref 和掩码。Key 不进入 Artifact、SkillRun 输入、Git、导出或 API 响应。

LLM 输出先经过 JSON Schema 校验并保存为独立 `AI_SUGGESTION`，状态为 GENERATED、ACCEPTED、EDITED 或 REJECTED。只有人工接受或编辑后才会创建正式 Artifact。Manual Mode 无需任何 Key，可走完完整流程。

## 工作流与验证

`intentflow_core/workflow/` 定义 8 个正式 Step Contract，每步包含 Required/Optional Input、Skill、AI Context、Candidate/Confirmed Output、Entry/Exit Gate 和 Next Action。输入由 `input_builder` 自动装配，不需要反复选择上一阶段对象。

验证完全由 Git 和测试决定：

- L1 Change Scope：allowed/protected scope 与真实 Git diff。
- L2 Preservation：保护行为回归测试。
- L3 Invariant：不变量测试。
- L4 Acceptance：验收测试。

Evidence Matrix 将每条 Intent Clause 映射到验证证据与 PASS/REJECT。AI 可以解释结果，但不能修改判定。

## 目录

| 层 | 目录 | 职责 |
|---|---|---|
| Web | `apps/web` | Vue Workflow Workspace |
| API | `apps/api` | FastAPI 本地 API |
| Core | `intentflow_core` | 正式事实、工作流、项目导入、追溯 |
| Skill | `skill_runtime`, `skills` | 五个分析 Skill 与验证检查方法 |
| Adapter | `adapters/git`, `adapters/llm` | 版本控制、测试与智谱兼容接口 |
| Examples | `examples` | 空白项目与 Benchmark 风格半成品 |

## 开发与验收

以下命令只使用已经存在的 Python 和前端依赖；不会自动安装依赖。数据库、缓存、构建、浏览器报告和截图应定向到系统临时目录。完整仓库测试还需要按 `pyproject.toml` 安装 Specify CLI 的测试依赖；当前仅安装 IntentFlow 运行依赖的环境应将其记录为环境限制，不能把未收集的测试算作通过。

```powershell
$testRoot = Join-Path $env:TEMP 'intentflow-verification'
$env:INTENTFLOW_DATA_DIR = Join-Path $testRoot 'data'
$env:PYTHONPYCACHEPREFIX = Join-Path $testRoot 'python-cache'
.\.venv\Scripts\python.exe -m pytest tests\v10\test_v10_workflow.py tests\v20 tests\v02\test_workbench.py --confcutdir=tests\v20 -p no:cacheprovider
cd apps\web
npm test
.\node_modules\.bin\vue-tsc.cmd --noEmit
.\node_modules\.bin\vite.cmd build --outDir (Join-Path $testRoot 'web-dist') --emptyOutDir
$env:PLAYWRIGHT_HTML_OUTPUT_DIR = Join-Path $testRoot 'playwright-report'
.\node_modules\.bin\playwright.cmd test --output (Join-Path $testRoot 'playwright-results')
```

Playwright 包含手工、智能本地模拟、Benchmark、工程工作区、物业案例和学习支架等回归。自动化中的智能结果由本地模拟服务提供，不访问真实模型服务。真实模型调用需用户自己的有效接口密钥，不属于离线验收的一部分。

本项目源自 [GitHub Spec Kit](https://github.com/github/spec-kit)，保留上游历史、Specify CLI 包和 MIT License。IntentFlow 应用版本与 Specify CLI 包版本分别维护。
