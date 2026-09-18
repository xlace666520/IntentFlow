# IntentFlow V3

当前应用为 IntentFlow V3（构建版本 `3.0.0`）。八个项目阶段贯通项目理解、证据分析、需求与原型、工程设计、代码变更、验证与复验、运行评估和过程复盘。

打开首页即可选择已有项目，或创建校园报名、库存扣减、预约冲突案例。所有项目共用一个流程；规则与架构约束进入同一项目的分析上下文，运行观察绑定当前基线和真实复验证据。案例创建独立代码副本，不需要模型密钥；现有项目与密钥配置不会被替换。新版操作步骤、实施状态和后续里程碑统一记录在下面的学生指南中。

IntentFlow 是一个本地工程工作台：AI 帮助理解和分析，Core 固化正式工程事实，Git 记录真实变化，确定性证据决定验证结果，Human 负责最终确认。

完整流程：

```text
真实项目 / Benchmark Task
→ 项目理解 → 问题与证据 → 需求规格 → 工程意图
→ 外部软件变更 → L1-L4 工程验证 → 运行效果 → 下一轮改进
```

## 一键启动

Windows 双击 `start-intentflow.cmd`，或运行：

```powershell
.\start-intentflow.cmd
.\start-intentflow.cmd -Port 8877
.\start-intentflow.cmd -NoBrowser
.\start-intentflow.cmd -CheckOnly
```

默认地址为 http://127.0.0.1:8765。`-CheckOnly` 只检查环境、依赖、构建和端口，不修复或启动服务。默认启动不会删除或重建 `.venv`、安装依赖、构建 Web、迁移数据库、修复仓库路径或停止已有进程；需要这些操作时，须按提示显式使用 `-AllowEnvironmentRepair`、`-AllowDependencyInstall`、`-AllowWebBuild`、`-AllowDatabaseMigration`、`-AllowRepositoryPathRepair` 或 `-AllowStopExisting`。未知程序占用端口时始终拒绝终止。保持启动窗口运行，按 Ctrl+C 停止。

学生从理解 V1.0 到开发 V2.0，只需从这份 [学生指南（含逐步提示词、小版本与里程碑）](docs/IntentFlow-V2.0-开发计划.md) 开始。项目介绍、操作要点及原有 37 项开发任务已合并其中，每步都有可复制的 ChatGPT 提示词；不安排学习练习、考核或固定工期。日常使用的完整按钮说明仍保留在 [V1.0 中文操作手册](docs/IntentFlow-V1.0-操作手册.md)。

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

第一次使用请参阅 [`docs/IntentFlow-V1.0-操作手册.md`](docs/IntentFlow-V1.0-操作手册.md)，其中包含中文示例项目的完整七阶段演练和常见问题。

```powershell
.\.venv\Scripts\python.exe -m pytest tests\v10 tests\v02 -q
cd apps\web
npm ci
npm run build
npm test
npm run test:e2e
```

Playwright 包含手工、智能模拟和基准案例三条完整闭环；智能模拟只用于可重复的自动化测试。真实智谱调用需用户自己的有效接口密钥。

本项目源自 [GitHub Spec Kit](https://github.com/github/spec-kit)，保留上游历史与 MIT License。V1.0 不修改 `specify_cli` 核心。
