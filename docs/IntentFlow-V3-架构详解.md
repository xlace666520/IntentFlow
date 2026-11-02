# IntentFlow V3（3.1.0）架构详解

> 本文基于当前仓库源码静态梳理：`apps/`、`intentflow_core/`、`adapters/`、`skill_runtime/`、`skills/`、`examples/`。
> 代码根目录为 `IntentFlow-V3.1.0/IntentFlow-V3/`。应用版本常量在 `intentflow_core/release.py`（`3.1.0`）。

---

## 0. 一句话概括

IntentFlow 是一个**本地单用户、证据驱动、人工确认、确定性验证**的软件工程教学与实践工作台：

- **AI 只提候选**：模型输出先经过 JSON Schema 校验，落库为 `AISuggestion`，永远不会直接成为正式结论。
- **Core 固化正式事实**：只有人工确认后才生成 `Artifact`（正式产物）。
- **Git 记录真实变化**：所有代码变更以 commit 为锚点，验证基于固定提交的临时副本。
- **确定性证据决定验证结果**：L1–L4 由真实 diff 与真实测试执行判定，AI 只能解释、不能改判定。
- **Human 负责最终确认**：每个阶段的退出闸门都是人工确认清单。

---

## 1. 设计目标

| 目标 | 落地手段 |
|---|---|
| 让工程流程可教、可演示 | 固定 8 阶段 Step Contract（`workflow/steps.py`），输入自动装配 |
| 正式结论可追溯 | `Artifact.sources[]` 溯源 DAG + `TypedRelation` + `EngineeringEvent` |
| 需求变化不污染旧结论 | 迭代（Iteration）+ 基线（Baseline）+ `ArtifactScope` 作用域隔离 |
| 验证不可被 AI 操纵 | 判定逻辑全部在 `adapters/git/verify` 与 `adapters/execution`，输入是 commit 与测试命令 |
| 密钥不外泄 | `SecretStore` 独立目录 + 数据库只存 `credential_ref` 与掩码 |
| 无需 Key 也能走通全流程 | Manual Mode + 内置案例参考草稿（`property_case.reference_draft`） |
| 数据可搬迁、可隔离 | `-DataDirectory` / `INTENTFLOW_DATA_DIR` + 启动时仓库路径修复 |

四条贯穿全局的原则（见 `docs/IntentFlow-V3-功能说明.md`）：候选即草稿、相互可追溯、判定由代码决定、案例数据为虚构教学材料。

---

## 2. 分层架构

```
Web    apps/web              Vue 3 + TypeScript + Element Plus 工作台界面
API    apps/api              FastAPI 本地接口 + Pydantic 严格校验 + 静态托管
Core   intentflow_core       正式事实、工作流、版本、规则、影响分析、案例
Skill  skill_runtime+skills  Schema 驱动的方法包（5 个分析技能）
Adapter adapters             git / execution / llm / speckit 外部边界
Data   .intentflow-data      SQLite + repositories/ + .intentflow-secrets/ + backups/
```

依赖方向自上而下：Web → API → Core →（Skill / Adapter）。**Adapter 不反向依赖 Core 的业务判定**，Core 通过 Adapter 触达外部世界（Git、子进程、模型服务）。

---

## 3. 模块逐一说明

### 3.1 Web 层 · `apps/web`

技术栈：Vue 3 `<script setup>` + TypeScript + Element Plus + Vite；测试用 Vitest + Playwright。

- `src/main.ts`：创建应用、加载样式（`tokens.css` 为设计令牌）、挂载 `App.vue`。
- `src/App.vue`（约 254 行）：**整个工作台的编排中心**。持有 `projectId / activeStep / currentArea / artifacts / workflow / assembled` 等状态；所有后端调用都经过统一的 `api(path, method, body)`；`refresh()` 一次性并行拉取 artifacts/workflow/runs/suggestions。
- `src/journey.ts`：把内部 8 个阶段 ID 映射为教学名称，并定义阶段内的“任务区”（`areas`）。
- `src/EngineeringWorkspace.vue`：工程工作区（规则/原型/架构/变更/验证）。
- `src/PropertyCasePanel.vue`：物业案例交互面板。
- `src/StudentCoach.vue` + `studentGuide.ts`：学习支架（提问、提示、自查）。
- `src/forms.ts` / `naturalData.ts` / `markdown.ts` / `presentation.ts`：表单编解码、自然语言展示、Markdown 渲染、时间格式化。
- `src/session.ts`：把未提交草稿暂存到浏览器标签页，刷新不丢内容。

关键实现细节：
- **字段编解码**：`encodeField/decodeField` 在“界面字符串”与“Schema 结构（数组/JSON 数组）”之间转换；`editableFields(schema)` 由 output_schema 动态生成表单。
- **确认窗口**：`beginAnalysis()` 发起运行 → 打开审阅弹窗 → `finish('accept'|'reject')` 提交。`canFinish` 要求“所有必填字段已填 + 全部 checklist 勾选”。
- **状态语义**：前端不推断流程，完全信任后端返回的 `workflow.current_step` 与每步 `status`。

### 3.2 API 层 · `apps/api`

- `main.py`：`create_app()` 组装应用。
  - Pydantic 模型全部 `extra="forbid"`（`Strict`），非法字段直接 422。
  - `LazyApplication`：延迟到 ASGI 真正启动时才建库、建目录。
  - 本地安全中间件：只允许 `localhost/127.0.0.1/testserver` 主机与同源 Origin，跨域 403。
  - 异常映射：`ValueError→400`、`VersionConflict→409 STALE_BASELINE`、`httpx.HTTPError→502`。
  - **事务边界**：`operation(fn)` 每个请求一个 `factory.begin()` 会话；**LLM 调用刻意放在事务之外**（`generate_outside_transaction`），避免长事务占用数据库。
  - 关键路由：`/api/projects`、`/projects/{pid}/workflow`、`/workflow/{step}/input`、`/workflow/{step}/runs`、`/runs/{rid}/review`、`/changes/{cid}/verify`、`/runtime`、`/verification/explain`。
- `engineering.py`：工程工作区路由（`/engineering`）。含 `ExecutionManager` 的 lifespan 挂载、基线确认、代码快照、影响分析、证据状态、异步验证运行与取消、修订历史、候选草稿、原型会话。
- `engineering_extensions.py` / `training.py` / `learning.py` / `property_case.py`：扩展、训练、学习记录、物业案例接口。

### 3.3 Core 层 · `intentflow_core`

#### `models.py` —— 持久化与不可变约束
SQLAlchemy 2.0 声明式模型，SQLite 存储。要点：

- **不可变性**：`Revision / Baseline / Iteration / TypedRelation / EngineeringEvent / ArtifactScope` 注册了 `before_update` / `before_delete` 监听器，任何覆盖或删除都会抛错——历史只能新增，不能改写。
- **显式迁移**：`_schema_gaps()` 检测缺表/缺列；存在缺口时必须显式授权（`INTENTFLOW_ALLOW_DATABASE_MIGRATION=1`），否则抛 `DatabaseMigrationRequired`。迁移前用 `sqlite3.backup()` 做校验备份，失败自动回滚（`_restore_sqlite`）。
- `serialize(obj)`：把 ORM 对象转 dict，是 API 输出的统一出口。

#### `service.py` —— 领域编排（571 行，核心中的核心）
`Service` 类封装了所有领域操作，是 API 与 Core 之间的门面：

- `create_project()`：支持 `blank / git / case / property / benchmark` 五种来源。案例与 Benchmark 会复制/克隆到 `.intentflow-data/repositories/<uuid>` 并 `git init` 建首个提交；Benchmark 的 `evaluation_only` 被剥离到独立目录，**不进入任何 Artifact、Skill 输入或 API 响应**。
- `put()`：写入正式 `Artifact`。对 `SINGLETON_FORMAL_KINDS`（Context/Problem/Specification/EngineeringIntent/…）会在**同一迭代内把旧的 CONFIRMED 版本标记为 SUPERSEDED**，保证“当前有效结论”唯一。
- `start_skill()` / `start_workflow_skill()`：校验来源类型是否满足技能 `requires_sources`，校验来源属于当前迭代（否则 `VersionConflict`），组装 `inputs`，校验 input_schema，创建 `SkillRun`。
- `review()`：**人工确认的唯一入口**。校验 checklist 全勾、output_schema、迭代未变化；对 `intent-design` 额外校验 scope glob 必须是仓库相对路径；对 `outcome-evaluation` 校验 CLOSE 条件。用条件 UPDATE（`WHERE status='DRAFT'`）原子认领，防止重复确认。accept 时按技能类型创建 `ChangeProposal/Requirement/正式 Artifact`，并把 `AISuggestion.status` 标为 `ACCEPTED` 或 `EDITED`。
- `start_change()/prepare_change()/complete_change()`：代码变更合同。`prepare_change` 用条件 UPDATE 把 `OPEN→VERIFYING`（认领），`complete_change` 写回 `VERIFIED` 并生成 `Verification`。
- `evaluation_preview()`：把“验证结果 + 变更后运行证据”与工程意图的 `field_target` 对比，产出 PASS/NOT_MET 与指标缺口；`before_evidence` 通过递归 walk `sources` 收集变更前证据。

#### `workflow/` —— 8 阶段流程引擎
- `steps.py`：**唯一的流程契约**。`WorkflowStep` 冻结数据类，字段含 required/optional input、skill、ai_context、candidate/confirmed output、entry/exit gate、next_action。8 步：项目理解 → 问题与证据 → 需求规格 → 工程意图 → 软件变更 → 工程验证 → 效果评估 → 下一轮改进。
- `input_builder.py`：**按步骤自动装配输入**，用户无需手动挑选上一阶段对象。每步有专属选择逻辑（如 `specification` 选“尚未被 Specification 使用过的 Problem”并沿 `ancestors` 展开其全部来源），最后计算 `missing[]` 决定 `ready`。
- `readiness.py`：由**当前迭代的正式产物**反推每步 `completed/ready/blocked`，并给出 `current_step`。历史轮次产物不算完成新轮次。
- `transitions.py` / `next_action.py` / `trace.py`：产物类型到下一阶段的映射、下一步人话提示、溯源祖先遍历。

#### `versioning/` —— 身份、修订与基线
- `Versioning.ensure()`：为项目惰性创建 `Baseline` + `Iteration` + `ProjectState`，并把既有 Artifact 补登记为“对象 + 第 1 次修订 + 迭代作用域”。
- `record_artifact()`：Artifact ↔ EngineeringObject 一一对应（同 ID），首次登记生成 `Revision#1`，并写入 `ArtifactScope`（绑定迭代）。
- `current_artifacts()`：返回当前迭代作用域内的产物；`Evidence/Context` 例外——允许作为**显式继承的历史输入**被引用，但历史正式结论不能算作完成。
- `confirm()`：**一次事务发布一整套已审阅变更，或全部失败**。用 `generation` 做乐观并发（compare-and-swap），先认领再写修订号，避免并发确认撞唯一约束。TEST 对象在服务端绑定 `rule_revisions`（规则→修订哈希），保证“改了规则就必须重新确认测试映射”。

#### `behavior/` `architecture/` `impact/`
- `behavior/`：有限、确定性的业务规则模型（`BusinessRule` 域 = campus/inventory/reservation）+ 纯函数 `transition(rule, state, event)`。无生成代码、无任意 DSL；拒绝是**可观察结果**而非崩溃。`validate_object()` 校验 RULE/CODE/TEST/ARCHITECTURE 四类工程对象。
- `architecture/`：基于 `ast` 的**保守**静态检查（禁止导入、必需入口调用）。只把“无条件的前导调用”当作结构证据；动态加载/反射一律降级为 UNKNOWN。例外需同时给理由与到期日。
- `impact/`：把“变更对象”沿类型化关系图（`implements/verifies/depends_on/constrains/...`）传播，得出受影响集合、需复验测试、以及**保守的 unknown 集合**（无测试覆盖 / 代码提交变化 → 建议全量复验）。

#### `projects/` `property_case.py` `property_behavior.py` `training/`
- `projects/benchmark.py`：`BenchmarkProjectManifest` 解析与 `evaluation_only` 剥离。
- `property_case.py`：物业案例的创建、参考草稿、参考修复 diff、以及**修改前后同批工单回放**（在临时快照中跑 `replay.py`）。
- `property_behavior.py`：物业角色权限与业务行为。
- `training/`：训练/教学相关支撑。

### 3.4 Skill 层 · `skill_runtime/` + `skills/`

- `skill_runtime/__init__.py`：`load(skill_id)` 读取 `skill.yaml`（元数据）、`instructions.md`（提示词）、`input.schema.json`、`output.schema.json`、`checklist.yaml`；`validate(schema, data)` 用 `jsonschema.Draft202012Validator` 校验并抛出可读错误。
- `skills/` 六个方法包：`project-understanding`、`evidence-analysis`、`requirement-engineering`、`intent-design`、`change-verification`、`outcome-evaluation`。
- 技能元数据含 `requires_sources`（声明必需来源类型）与 `outputs`（声明的正式产物类型），把“方法”与“流程契约”解耦。

### 3.5 Adapter 层 · `adapters/`

- `git/`：`git()` 无 shell 调用；`clone_repository()` 克隆并 pin 到指定 base commit；`context()` 抽取 README、语言、测试结构、历史；**`verify()` 是 L1–L4 判定引擎**（见第 5 节）。
- `execution/`：固定提交快照（`snapshot()` 用 `git archive` 解包，拒绝符号链接与越界路径，限制 20 MB）、有界执行（`bounded_run()`：参数白名单、超时/输出上限、Windows Job Object 保证子进程树随父退出、非 Windows 用进程组 kill）。**明确声明 native 模式不是安全沙箱**；docker 模式要求预配置带 `@sha256` 摘要的镜像，不自动拉取。
- `llm/`：`SuggestionProvider` 抽象（`identity / test_connection / suggest`）；`OpenAICompatibleProvider` 走 OpenAI 兼容接口，`response_format=json_object`，**最多 3 次带错误反馈的重试**，剥离 `_rationale` 与多余字段；`providers.py` 注册智谱 BigModel 与 SiliconFlow；`secrets.py` 的 `SecretStore` 把 Key 存到独立目录并 `chmod 600`，数据库只存 UUID 引用与掩码。
- `speckit/`：与上游 Spec Kit 的可选桥接。

### 3.6 Examples 与数据目录

- `examples/property-management/`：完整物业案例（`readmodel.py` 留有 `CONTACT_DISPLAY` 待实现标记，对应两项故意失败的测试作为红灯基线）。
- `examples/v2/`：校园报名、库存扣减、预约冲突等小型案例。
- `.intentflow-data/`：`intentflow.db`、`repositories/<uuid>`、`.intentflow-secrets/`、`backups/`、`evaluation-only/`。

---

## 4. 关键数据结构

| 结构 | 职责 | 关键字段 |
|---|---|---|
| `Project` | 项目根 | `source_type`、`details`(JSON：ai/agile/benchmark 元数据) |
| `Artifact` | **正式产物**（Evidence/Context/Problem/…/EngineeringEvaluation） | `kind`、`data`、`sources[]`、`status`、`workflow_step` |
| `SkillRun` | 一次分析运行 | `skill_id`、`mode`、`status`(DRAFT/GENERATING/ACCEPTED/REJECTED/ERROR)、`inputs`、`suggestion`、`result_ids` |
| `AISuggestion` | 模型候选（与正式结果分离） | `input_snapshot_hash`、`provider/model`、`output`、`rationale`、`status` |
| `EngineeringObject` / `Revision` | 稳定身份 + 不可变修订 | `current_revision`、`number`、`parent_id`、`content_hash` |
| `Baseline` / `Iteration` / `ProjectState` | 版本与迭代状态 | `members{obj→rev}`、`code_commit`、`generation` |
| `ArtifactScope` | 产物↔迭代作用域 | `iteration_id`、`baseline_id` |
| `TypedRelation` | 类型化关系图 | `source_id/target_id/kind`（implements/verifies/…） |
| `EngineeringRun` / `EngineeringEvent` / `EngineeringDraft` | 验证作业 / 事件流 / 候选草稿 | `status`、`inputs`、`result` |

**核心区分**：`SkillRun`（一次运行）≠ `AISuggestion`（模型候选）≠ `Artifact`（正式结论）。三者分表保存，是“AI 不越权”的结构性保证。

---

## 5. 模块协作关系

### 5.1 一次分析（以“项目理解”为例）

```
App.vue beginAnalysis()
 → POST /projects/{pid}/workflow/project-context/runs
 → main.workflow_run → Service.start_workflow_skill
 → input_builder.build() 自动装配来源并判 ready
 → skill_runtime.load()/validate() 读技能、校验输入
 → manual：案例参考草稿 / llm：provider.suggest()（事务外）
 → 写 SkillRun(+AISuggestion)，返回前端审阅
App.vue finish('accept')
 → POST /runs/{rid}/review → Service.review()
 → 校验 checklist/schema/迭代 → 条件 UPDATE 认领 → put() 生成 Artifact
 → versioning.record_artifact() 记录修订与迭代作用域
```

### 5.2 确定性验证（L1–L4）

`adapters/git.verify(root, baseline, final, contract)`：

1. **L1 变更范围**：`git diff --no-renames --name-only` 得到真实变更文件集（`--no-renames` 让改名无法绕过范围检查）；对 `protected_scope` 命中即 REJECT，对不在 `allowed_scope` 内即 REJECT。
2. **快照**：克隆仓库到临时目录并 `checkout --detach final`，**只执行已提交内容**。
3. **L2 保护行为 / L3 不变量 / L4 验收**：分别跑 `preservation_tests / invariant_tests / acceptance_tests`，`{python}` 占位符替换为当前解释器；空测试集（`Ran 0 tests`）视为无效证据。
4. **Evidence Matrix**：把每条 Intent Clause 映射到验证证据与 PASS/REJECT。
5. **总判定**：L1 无违规且 L2–L4 全部 exit_code==0 才 PASS，否则 REJECT，并给出 findings 列表。

异步验证走 `impact/runtime.py` 的 `ExecutionManager`：文件锁保证单实例、线程池执行、短事务、可取消；`evidence_state()` 只有在“规则修订 + 测试修订 + 代码提交 + 环境指纹”全部一致时才允许复用旧结果，否则标 `STALE`。

---

## 6. 贯穿全局的设计取舍

- **候选与正式分离**：任何模型输出都要经过 Schema 校验 + 人工确认才能落库。
- **不可变历史**：修订/基线/事件只增不改，靠新建修订表达变化。
- **乐观并发**：用 `generation` 做 compare-and-swap，冲突返回 409 让用户刷新重来。
- **迭代隔离**：`ArtifactScope` 让旧轮次结论无法“自动完成”新轮次；`Evidence/Context` 例外可继承。
- **判定与解释分离**：`verify()` 决定 PASS/REJECT，`explain_verification()` 只做解释且明确“Never change the verdict”。
- **安全边界诚实**：native 执行明确不是沙箱，docker 需预配置；密钥独立目录、只存引用。

---

## 7. 与上游 Spec Kit 的关系

仓库同时保留 GitHub Spec Kit / Specify CLI（`src/specify_cli/`、`templates/`、`workflows/`、`extensions/`、`presets/`、`bundles/`、`integrations/`，见 `AGENTS.md`）。两条主线**版本与职责独立**：IntentFlow 应用版本 `3.1.0` 由 `intentflow_core/release.py` 决定；`pyproject.toml` 的版本属于 Specify CLI。学习 IntentFlow 应先看 `docs/IntentFlow-V3-功能说明.md` 与本文，Spec Kit 部分后看。

---

## 8. AI 使用点与边界

IntentFlow 里的「AI」是一条**可选的、受限的候选生成通道**，不是系统主干。它只在 6 个位置被调用，且任何输出都必须经过人工确认。

### 8.1 接入层 · `adapters/llm/`

| 文件 | 职责 |
|---|---|
| `base.py` | `SuggestionProvider` 抽象基类（`identity` / `test_connection` / `suggest`）+ `ProviderIdentity`。文件头写明 "Providers return candidates and never write Core objects" |
| `openai_compatible.py` | `OpenAICompatibleProvider`：OpenAI 兼容 `chat/completions`，`response_format=json_object`，`temperature=0.2`；剥离 ```json 围栏；**最多 3 次**带错误反馈重试；丢弃多余字段并把「已忽略字段」写进 rationale；抽取 `_rationale` |
| `providers.py` | 注册智谱 BigModel（`glm-4-flash-250414` / `glm-4-flashx-250414`）与 SiliconFlow；`public_catalog()` 对外隐藏 endpoint |
| `secrets.py` | `SecretStore`：密钥存独立目录、文件名 UUID、`chmod 600`、读取时校验父目录（防路径穿越）、`masked()` 只返回 `********` |
| `mock.py` | `MockSuggestionProvider`：确定性输出，**仅供自动化测试** |

### 8.2 项目级配置与密钥

`Service.create_project()`：`ai.enabled` 为真时校验 provider ∈ {bigmodel, siliconflow}、model 非空且 ≤200 字符，把密钥交给 `SecretStore`，`details["ai"]` 只保存 `provider / model / credential_ref / masked`。为假时 `details["ai"] = {"enabled": False}`，全流程走 Manual Mode（无需任何密钥）。

### 8.3 六个模型调用位置

`workflow/steps.py` 中 5 个阶段挂了技能：项目理解、问题与证据、需求规格、工程意图、效果评估；第 6 个是独立触发的「验证结果解释」。**软件变更 / 工程验证 / 下一轮改进三步没有技能**（`skill=None`）。

### 8.4 候选落库与人工确认

`Service.start_skill(mode="llm")` → `provider.suggest()` → `_normalize_output()` → `output_schema` 校验 → 写 `SkillRun`(DRAFT) + `AISuggestion`(GENERATED，含 `input_snapshot_hash`)。`Service.review()` 是唯一出口：拒绝 → `REJECTED`；接受 → `ACCEPTED`（原样）或 `EDITED`（人工改过）。Manual 模式在物业案例下会走 `property_case.reference_draft()` 提供**内置参考草稿，明确不是模型输出**。

### 8.5 验证结果解释

`Service.explain_verification()` 用一个伪技能 `verification-explanation`，指令是 "Explain the deterministic result and cite the evidence matrix. **Never change the verdict**"。结果直接写为 `ACCEPTED` 的 SkillRun + AISuggestion，只做解释。

### 8.6 前端

`App.vue`：创建表单含 `ai_enabled / ai_provider / ai_model / api_key`，`testAI()` 调 `/api/ai/test`；`beginAnalysis()` 在启用时用 `llm` 模式；`agentPending` 驱动「正在请求智能模型…」提示。`AgentRunTrace.vue` 展示 5 步运行记录（收到任务 / 读取资料 / 生成候选 / 人工审阅 / 正式结果），含 provider、model、`input_snapshot_hash` 前缀与依据摘要。

### 8.7 测试中的模拟 AI

- `tests/v10/mock_ai_server.py`：用 `httpx.MockTransport` 包装 `create_app(provider_client=...)`，提供一个**本地确定性 OpenAI 兼容服务**给浏览器 E2E 使用（README 所说的「本地模拟服务」）。
- `tests/v10/test_v10_workflow.py`：验证多余字段忽略与失败重试。
- `tests/v02/test_workbench.py` 的 `FakeProvider`、`tests/v20/test_engineering.py` 的 `MockTransport`。
- `apps/web/e2e/workflow-v10.spec.ts` 用假密钥 `test-key-local-only` 走通「测试连接 → 智能模式 → 人工确认」。

### 8.8 AI 明确不参与的部分

- **L1–L4 判定**：由 `adapters/git.verify()` 与真实测试执行决定。
- **正式事实**：必须人工确认才生成 `Artifact`。
- **密钥**：只在 `SecretStore`，数据库仅存引用与掩码，不进 Artifact / SkillRun 输入 / Git / 导出 / API 响应。
- **修改范围**：`review()` 校验 scope glob 必须是仓库相对路径；`intent-design` 提示词写明「不得让模型自行扩大范围」。
- **指标计算**：`outcome-evaluation` 声明「指标计算由 Core 完成」。
- **Benchmark 的 gold patch / hidden tests**：导入时剥离到 `.intentflow-data/evaluation-only/`。
- `change-verification` 技能明确写「PASS/REJECT 必须由确定性引擎计算，任何人或模型不得覆盖」。

> 观察：`skills/change-verification/` 作为技能包存在，但当前**未接入任何 workflow 步骤**（`verification` 步的 `skill=None`），只出现在 `/api/skills` 目录中。

---

## 附：推荐阅读顺序

1. `intentflow_core/workflow/steps.py` —— 先建立流程骨架。
2. `intentflow_core/models.py` —— 认识数据结构与不可变约束。
3. `intentflow_core/service.py` —— 看领域如何编排。
4. `intentflow_core/workflow/input_builder.py` → `readiness.py` —— 输入如何自动装配。
5. `intentflow_core/versioning/__init__.py` —— 版本与迭代如何隔离。
6. `adapters/git/__init__.py` 的 `verify()` —— 判定引擎。
7. `skills/intent-design/` 与 `skill_runtime/__init__.py` —— 技能契约。
8. `apps/web/src/App.vue` —— 前端如何编排（带着问题跳读）。
