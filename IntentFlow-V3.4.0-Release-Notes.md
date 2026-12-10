# IntentFlow V3.4.0 版本说明

## 版本定位

V3.4.0 是本地软件工程教学工作台的交接版本。它沿用物业项目的四轮八阶段课程，将首页导览、实践任务、材料阅读、AI 配置和工程记录串联起来。教学成果由学生或开发者确认，可据提交、材料和运行记录复查。

归档日期为 2026-12-10。工作分支为 `3.4`，功能提交 `618df64`（`feat: IntentFlow V3.4.0`）。原 V3.3.2 压缩包与 Git 直接父提交 `435d847e` 的 673 个应用、依赖、示例、测试及上游源码文件逐项匹配，比较时允许 Git 换行规范化。V3.3.2 包内 API 显示 3.3.0，前端包显示 3.3.1。本文使用 V3.3.2 指代该交付包。

本次归档统一应用、API、Vite 展示、npm 元数据和启动输出为 `3.4.0`，Windows 默认端口为 `8880`。上游 `specify-cli` 的 `1.0.5.dev0`、教学材料版本和 `property-contract-3` 独立管理。正式发布状态以[验收结果](#测试及验收结果)和 Git 标签为准。

## V3.3.2 到 V3.4.0 的实际变化

| 范围 | 变化及用途 |
| --- | --- |
| 首页与导航 | 延续原有教学首页，完善真实背景与课堂任务入口。工作台入口展示项目卡片、教学全过程和 AI 接口，项目选择显示类别、更新时间和同名项目的区分信息。 |
| 教学工作台 | 以当前轮次、阶段和下一步操作组织内容。缩短顶栏，在侧栏学习指南附近放入 AI 入口。工作台欢迎区复用标志的多层立方体结构，节点沿三个旋转轨道运动，支持指针视差与低动态效果设置。可交互卡片提供细微缩放。 |
| 学习与操作指南 | 保留八章导览，把四轮路线、八阶段、证据链和验证过程呈现为可切换的步骤、时间线与核对清单。章节切换、窄屏、键盘与关闭交互由浏览器用例覆盖。 |
| 材料、审阅与复盘 | 共用材料阅读组件集中展示轮次、来源、版本。Markdown 保留换行并生成语义表格，代码和宽表在自身区域滚动。轮次回看、审阅面板、工程记录和 AI 候选的长字段按空间编排。 |
| AI 接入 | 项目可保存手工或模型模式、服务商及模型 ID，以及对应凭据引用。项目可测试已保存凭据或当前输入；启用后仍通过阶段任务生成候选并人工审阅。 |
| 项目管理 | 保留空白项目、物业、校园练习及已有本地仓库入口。工作台优化最近项目、当前轮次标识及新建表单。项目级 AI 配置可在新建后调整。 |
| 工程行为 | 八阶段任务与分轮合同沿用基线，V3.4.0 的主要差异是入口、阅读与模型配置。现有代码差异预览、显式应用、验证、运行和历史冻结可从新工作台进入。 |

`435d847e..618df64` 涉及 207 个文件，其中应用、启动和测试目录直接发生变化的文件共 32 个，其余主要为共享开发 Skills 及设计参考。归档阶段补充版本一致性、启动和交接材料。前端运行库声明与锁住的依赖图沿用基线，前端包元数据随版本更新。后端没有新增第三方运行依赖。

## 教学流程与实践案例

| 轮次 | 物业项目的主要任务 |
| --- | --- |
| 1 · 最小可用原型 | 补全报修、人工派单和完成处理，以同一工单验证居民、客服、维修角色及状态。 |
| 2 · 试用访谈 | 沿用首轮交付，基于教学反馈展示已有负责人及维修结果，验证权限和只读行为。 |
| 3 · 从数据中获取需求 | 使用模拟数据对比预计联系时间、改约记录和逾期复核方案，经人工确认后进入对应原型、代码、测试和材料。 |
| 4 · 运行与维护 | 在所选方案上增加合法取消、带原因返修及维修历史，验证兼容读取和保存恢复。 |

在各轮按顺序使用项目理解、问题与证据、需求与原型、工程设计、代码变更、验证与复验、运行评估、过程复盘。已结束轮次保存代码、验证、方案和成果的只读快照，开启下一轮后释放其材料。

物业案例的首页背景参考上海奉贤智慧物业的公开报修报道。青禾社区的教学内容及工单数据按其证据性质标注。校园报名案例背景参考中国科学技术大学艺术工作坊报名须知，容量、请求数和超额结果来自教学模拟。该案例从已有代码仓库进入，练习并发容量与身份校验保护。 [奉贤智慧物业报修](https://zjw.sh.gov.cn/gqdt/20241213/5e555858504f4761b01ce9a8d981cfc6.html) · [中国科大工作坊活动须知](https://arts.ustc.edu.cn/2024/0923/c31153a654309/page.htm)

## AI、项目读取与代码变更

| 能力 | 源码和验证状态 |
| --- | --- |
| 手工与模型模式 | 已实现手工填写及应用内模型候选。服务商当前为智谱和硅基流动。模型 ID 可填写，具体服务范围由已配置服务商决定。 |
| 连接测试及凭据 | `GET /api/ai/providers` 读取目录，`POST /api/ai/test` 用于临时测试。新增 `GET/PUT /api/projects/{pid}/ai`、`POST /api/projects/{pid}/ai/test`。对外返回启用、服务商、模型及是否有密钥。真实凭据存入数据目录下的 `.intentflow-secrets`，数据库保存引用。自动化覆盖模拟供应商，真实凭据验证由接手者按需完成。 |
| 项目上下文 | `GET /api/projects/{pid}/context` 和阶段输入组装项目说明、材料、仓库 README 与文件清单、相关工程对象。支持连接受控本地 Git 仓库。项目数据迁移到另一台机器后，路径重连和修复需核对。 |
| 代码预览和应用 | 沿用参考、模型和手工候选；先检查差异与路径，明确应用后形成项目仓库本地提交。应用、复验及运行各有自己的记录。候选与真实修改、实际运行是独立状态。 |
| 固定提交验证 | 执行保护、约束与验收组，保留真实变更、测试及业务运行记录。各流程验证范围见验收表。 |
| 待开发 | 模型服务监测与密钥完整生命周期、跨机可移动项目路径、可重现的全量验收环境、生产化认证和多用户部署。 |

## 架构和文件索引

```mermaid
flowchart LR
    W[Vue 工作台] --> A[FastAPI 路由]
    A --> C[教学流程与工程证据]
    C --> D[(SQLite 与案例仓库)]
    A --> R[技能 Schema 和人工审阅]
    R --> L[OpenAI 兼容服务商适配]
```

| 文件或目录 | 职责 |
| --- | --- |
| `apps/web/src/App.vue`、`home/HomeLanding.vue`、`workspace-experience.css` | 首页与工作台切换、导航、项目卡片、响应式、交互主题。后两项位于 `apps/web/src/`。 |
| `apps/web/src/WorkspaceCoreVisual.vue`、`LearningGuide.vue` | 工作台标志和轨道动画、学习章节与步骤联动。 |
| `apps/web/src/PracticeCaseShowcase.vue`、`practiceCases.ts` | 公开案例背景、教学场景与案例入口。 |
| `apps/web/src/MaterialDocument.vue`、`MarkdownContent.vue`、`MarkdownText.vue`、`markdown.ts`、`NaturalData.vue`、`detail-reading.css` | 资料 metadata、Markdown/JSON、安全内联文本、结构化成果与响应式阅读。 |
| `apps/web/src/AISettings.vue`、`apps/api/main.py`、`adapters/llm/secrets.py` | 连接配置、项目级 AI API、密钥引用及失败清理。 |
| `apps/api/code_changes.py`、`intentflow_core/` | 工程阶段、教学合同、候选和 Git 证据、业务与版本数据。 |
| `intentflow_core/release.py`、`apps/web/vite.config.ts`、`scripts/start-intentflow.ps1` | 统一版本读取、API 代理、本机准备与启动。 |
| `apps/web/e2e/`、`apps/web/src/markdown.test.ts`、`tests/v20/test_project_ai_settings.py` | 页面交互、Markdown 表格与项目 AI 配置回归。 |
| `.agents/skills/`、`AGENTS.md`、`IntentFlow-Agent-Workflow.md` | 开发技能、仓库入口和跨 Harness 的工程交接。 |

## 安装与启动

Windows 先安装 Git、Python 3.11+（含 pip 和 venv）与 Node.js/npm。Node 版本采用启动器支持的 20.19+（20.x）、22.12+（22.x）或更高受支持版本。装包时使用依赖声明和锁文件，从解压后的根目录双击 `start-intentflow.cmd`，或执行以下命令。

```powershell
cmd /c start-intentflow.cmd -NoBrowser
cmd /c start-intentflow.cmd -CheckOnly -NoBrowser
```

默认浏览 `http://127.0.0.1:8880/`。端口已有实例时，可用下面的命令启动独立实例。Windows 启动器负责创建本机虚拟环境、安装依赖及构建前端。执行已有数据的迁移前备份目录并核对源码版本，迁移使用 `-AllowDatabaseMigration`，内部仓库路径修复使用 `-AllowRepositoryPathRepair`。

```powershell
$intentFlowSmoke = Join-Path $env:TEMP ('intentflow-340-' + [guid]::NewGuid())
cmd /c start-intentflow.cmd -Port 18936 -NoBrowser -DataDirectory "$intentFlowSmoke/data" -LogDirectory "$intentFlowSmoke/logs"

# 在另一终端确认启动结果。
Invoke-RestMethod http://127.0.0.1:18936/api/health
```

双终端开发可使用以下命令。环境示例 `.env.example` 供参考，应用直接读取进程环境。Python 示例由仓库根执行，npm 示例从 `apps/web` 执行。

```powershell
# 终端一，项目根目录
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-v02.txt
$env:INTENTFLOW_DATA_DIR = '.intentflow-data-dev'
.venv/Scripts/python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8765

# 终端二，项目根目录
Set-Location apps/web
npm.cmd ci
npm.cmd run dev
```

macOS/Linux 对应使用 `python3 -m venv .venv`、`.venv/bin/python`、`export INTENTFLOW_DATA_DIR=.intentflow-data-dev` 和 `npm`。Vite 使用 5173，开发代理指向 8765。用 `npm run build` 生成 `apps/web/dist` 后重载后端即可从 FastAPI 打开同源界面。完整 Playwright 配置默认按 Windows 方式启动测试服务器。其他系统可从根目录用 `python -m uvicorn tests.v10.mock_ai_server:app --host 127.0.0.1 --port 8766` 启动测试服务器，在 `apps/web` 执行 `INTENTFLOW_TEST_URL=http://127.0.0.1:8766 npm run test:e2e`。

## 测试及验收结果

本次使用 Windows 11、Python 3.12.4、Node 26.13.1、npm 11.20.0、Chrome 159.0.8154.58 和项目锁文件。测试用模拟供应商及独立数据环境。以下记录按验证命令更新。

| 项目 | 实际结果 |
| --- | --- |
| 前端 `npm run test` | 17 组，67 项通过。 |
| 前端 `npm run build` | 类型检查与构建通过。Vite 提示 JS 主包超过 500 kB。 |
| 后端 `python -m pip check` | 安装环境依赖检查通过。 |
| 应用回归 `python -m pytest -q tests/v02 tests/v10 tests/v20` | 首轮 220 通过、3 失败。修正前端构建测试夹具后，三个历史失败和项目 AI 测试已定向复验通过；完整应用套件使用首轮统计。 |
| 全仓 `python -m pytest -q` | 7,238 通过、143 失败、566 跳过。这次诊断在版本与测试夹具调整前启动，运行期间有归档改动。按最终源码执行的应用定向检查另列。 |
| Chrome DevTools MCP 和项目工作流 | 隔离实例首页快照、控制台检查通过；浏览器新建物业项目、八阶段导航、材料表格、窄屏、人工确认及进入问题与证据通过。项目上下文与 AI 配置摘要 API 正常。 |
| Playwright 默认浏览器回归 | 50 项中 30 通过、13 失败、7 因未启用第三轮专用夹具跳过。通过项包括校园项目创建、资料表格、草稿恢复和模拟智谱的完整工作流。专用夹具结果见下文。 |
| Windows 启动器和 ZIP 解包 | 检查模式与独立启动通过。在无原仓库 `.git`、`.venv` 和 `node_modules` 的临时解包目录，从锁文件重装两端依赖，构建并返回 `/api/health` 3.4.0。解包实例创建物业项目返回 HTTP 201，并读到八个阶段。 |

本机核对时，原 8880 实例仍报告 3.3.0，开发预览 18934 初始报告 3.4.0-dev.1。使用 18936 的新启动器实例与 18938 的独立解包实例验证 3.4.0。开发端口 5173 和 8765 在初始检查时未监听。

**归档状态** 已形成 V3.4.0 本地源码和交接候选包。全量验收仍有失败，正式标签 `v3.4.0` 待复验通过后建立。

### 失败范围与复验入口

| 范围 | 本次观察 | 下一次复验 |
| --- | --- | --- |
| `tests/v20/test_launcher_repair.py` | 旧夹具缺少 Vite 版本来源 `release.py`，导致 `Test-WebBuildNeeded` 触发文件不存在。已补夹具和版本变更触发重建的断言，定向通过。 | 用完整应用套件复验启动器与应用组合。 |
| `tests/v20/test_execution_safety.py` | 批量运行时，子进程超时测试未采集到预期输出，继承环境下的启动只读检查超过 30 秒。两项单独复验通过。 | 在空闲 Windows 主机顺序跑全套，保留进程输出和加载时间以判断是否仍可复现。 |
| `e2e/property.spec.ts` | 四轮流程等待加载遮罩消失时超时。已有独立首阶段、轮次 API 和资料回看覆盖。 | 复现等待遮罩的步骤并与接口耗时对照，重跑 32 阶段和轮末冻结。 |
| `e2e/home-motion.spec.ts`、`phase3.spec.ts` | 悬停保持断言失败，首页播放检查预期 `if-home-enter`，实际为 `none`。 | 用新浏览器上下文和明确动效设置核对状态，再比较时间相关断言。 |
| `e2e/phase2.spec.ts`、`phase4.spec.ts`、`interaction.spec.ts` | 正式规则标题未出现，指南跳转后面包屑未到项目理解，移动首阶段按钮在断言时保持禁用。 | 对照项目装载响应、阶段导航条件和浏览器宽度，逐项复跑。 |
| `e2e/engineering.spec.ts`、`student.spec.ts`、`teaching.spec.ts` | 工程决定与修订标题未出现，原型体验停在 2/8，预约提交超时，库存候选的「普通：3」单元格未出现。 | 用独立项目逐次检查保存、确认、状态刷新与加载遮罩。 |
| `e2e/workflow-v10.spec.ts` | 手工和校园基准流程在确认弹窗等待超时。模拟智谱流程通过。 | 从真实 API 响应与当前任务入口定位手工和基准分支。 |
| 上游 Specify 的集成、脚本和工作流 | 代表性复现 `test_shared_infra_buckets_symlinked_script_destination` 因 Windows 返回 `WinError 1314` 无法创建符号链接。整仓还记录 PowerShell 路径、脚本三套实现和工作流断言失败。 | 在具备符号链接能力的验证环境复跑，分别定位路径差异和剩余断言。 |
| 全仓诊断中的 IntentFlow 应用用例 | 只读启动、构建新鲜度、材料数据版本三个失败项涉及启动或材料测试。定向应用运行中材料用例组通过，启动与构建夹具按本节复验。 | 在同一最终提交和独立工作区执行全仓或分组回归，避免运行中切换源码和版本。 |

默认运行中跳过的 7 项使用第三轮专用夹具补跑，2 通过、5 失败。通过项为已选方案及第四轮只读回看，以及未选方案时进入副本恢复。失败项涉及确认后方案弹窗未关闭、复核勾选或比较标题未出现，以及现场证据分析弹窗未出现。复现命令见 [Agent 工程工作流](IntentFlow-Agent-Workflow.md#工程环境)。复验从方案应用与刷新响应入手，同时检查浏览器选择器和等待条件。

## 已知问题及下一阶段

- 真实供应商需用接手者的凭据验证。自动化当前证明模拟连接、候选结构及人工确认。FastAPI 测试客户端在当前 Starlette 版本下报告 HTTPX 使用方式弃用提示。
- Vite 构建提示入口包偏大。V4.0 可先依据真实加载成本拆分工作台、案例和辅助弹窗，继续使用当前断点和动效限制。
- AI 适配仍以固定服务商为主。当前密钥写入失败时会清理新文件，替换或切换服务商后的旧凭据回收、最小权限管理和实时服务健康检查是后续工作。
- V4.0 优先形成稳定的真机发布门禁，补齐四轮回归与迁移用例。然后基于固定提交与证据 Schema 改进 AI 执行记录、重试恢复和人工确认，将多机开发和共享部署分开验收。
- 接手者应在自己的机器配置 Harness、模型和可选 MCP。已有项目数据迁移需要备份、确认版本和重连仓库。团队确认正式验收后再使用本地发布标签。

本地源码包由 Git 提交中的可维护源码、测试、共享技能和归档文档生成。独立的设计参考截图、依赖目录、构建输出、真实数据、实例状态和凭据不进入软件包。教学仓库样例在新数据目录重新生成。交接入口见 [Agent 工程工作流](IntentFlow-Agent-Workflow.md) 和 [AGENTS.md](AGENTS.md)。
