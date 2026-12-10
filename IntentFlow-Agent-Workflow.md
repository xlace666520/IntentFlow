# IntentFlow Agent 工程工作流

本文面向维护 IntentFlow 3.4.0 的开发者。工程约定由 [AGENTS.md](AGENTS.md) 维护，当前功能与验收状态见[版本说明](IntentFlow-V3.4.0-Release-Notes.md)。源码包、Git 工作区和新 Harness 可从相同入口恢复。项目分支为 `3.4`，功能提交为 `618df64`。

## 工程环境

| 工具 | 安装与版本 | 工作位置和用途 |
| --- | --- | --- |
| 操作系统与终端 | 当前验收主机为 Windows 11、PowerShell 5.1。Windows 启动器使用 `powershell.exe` 与 `cmd.exe`。macOS/Linux 用双终端方式另行验证。 | 仓库根运行启动器与 Python 命令。 |
| Git | 安装 Git for Windows 或系统包管理器版本并加入 PATH。实测 2.56.1。 | 根目录做分支、差异和版本追溯。案例在数据目录内用 Git 创建、复制和核对自己的教学仓库。 |
| Python、FastAPI 与存储 | Python 3.11+，验收为 3.12.4。以 `requirements-v02.txt` 安装依赖，`requirements-runtime.lock.txt` 锁定版本。当前锁定 FastAPI 0.162.5、Uvicorn 0.54.0、SQLAlchemy 2.1.8、Pydantic 2.14.3、HTTPX 0.28.1。 | 根目录创建本机 `.venv`。FastAPI 装配 API，SQLAlchemy 管理应用数据，默认 SQLite。Specify 可按需在该环境安装 `-e ".[test]"`。 |
| Node.js、npm 与前端 | 启动器支持 Node 20.19+（20.x）、22.12+（22.x）以及后续受支持版本。本机 Node 26.13.1、npm 11.20.0。`npm ci` 使用 `apps/web/package-lock.json`。 | 在 `apps/web` 运行 Vite 7.3.6、Vue 3.5.42、Element Plus 2.14.5、TypeScript 5.9.3、Vitest 3.2.7、Playwright 1.63.0。 |
| 浏览器与验证 | Chrome 或执行 `npx playwright install chromium` 安装测试浏览器。本机 Chrome 159.0.8154.58。 | Playwright 负责可重复断言，Chrome DevTools MCP 负责页面观测与排查。Windows 下 `CHROME_EXECUTABLE_PATH` 可选择系统 Chrome。 |
| 开发 Agent | Codex CLI、Claude Code 或自选 Harness 单独安装、登录。当前 CLI 可确认 Codex 0.172.0。 | 从仓库根启动。IDE、模型、审批、插件与账户设置归开发者个人环境管理。 |

安装与启动命令见[版本说明](IntentFlow-V3.4.0-Release-Notes.md#安装与启动)。开发端口为 Vite 5173 与 Uvicorn 8765，Windows 启动器默认同源端口 8880，Playwright 的测试后端默认 8766。测试中使用隔离数据库。当前仓库含上游 Specify 源码及测试，应用与 Specify 包分别维护版本。

第三轮方案界面与证据引用用例使用专项夹具。在仓库根设置 `INTENTFLOW_DATA_DIR=.intentflow-data-decision-qa`，将 `INTENTFLOW_DECISION_QA_DATA` 指向新建临时目录，运行 `python -m uvicorn tests.v20.decision_browser_server:app --host 127.0.0.1 --port 18937`。另开终端设置 `INTENTFLOW_TEST_URL=http://127.0.0.1:18937` 和 `INTENTFLOW_DECISION_UI_FIXTURE=1`，从 `apps/web` 运行 `npx playwright test e2e/decision-dialog.spec.ts e2e/decision-recovery.spec.ts e2e/decisions.spec.ts e2e/evidence-reference.spec.ts`。该服务器只处理测试数据，并提供测试种子路由。

## Harness 如何工作

| 层次 | 职责 | 共享与个人配置 |
| --- | --- | --- |
| 模型层 | 推理、生成内容与代码。记录任务所用模型以及输出对工程行为的影响。 | 开发者在 Harness 选择模型和凭据。IntentFlow 的智谱、硅基流动配置服务于应用内教学任务，使用独立凭据。 |
| Agent 执行层 | 界定需求和权限，读取上下文、拆任务、调用工具、判断是否验收。 | 工程规则共享。执行模式、审批、Agent 编排和历史会话由开发者管理。 |
| 工具层 | Git、Shell、浏览器、MCP、编辑器等执行具体操作。 | 可提交命令示例和工具用途。MCP 服务配置、认证、浏览器调试端口和个人路径保留在个人环境。 |
| 项目上下文层 | 为新会话提供架构、设计取舍、仓库事实、工作进度和证据。 | `AGENTS.md`、README、版本说明、本文、测试、Schema 和共享 Skills 纳入 Git。 |
| 开发环境层 | 安装锁定依赖、启动各端、隔离项目数据与实例。 | 提交锁文件、脚本及 `.env.example`。实际虚拟环境、数据库、模型密钥和实例状态由本机生成。 |
| 验证层 | 前后端检查、接口合约、渲染与交互、人工验收。 | 测试源码和可复查结果摘要共享。完整日志、临时截图、追踪包保留在隔离测试目录，需要交接时先脱敏。 |

## Skills 清单

下列目录均相对于仓库根。开发用 Skill 可由 Harness 加载，也可直接读其入口并在所列目录运行脚本。授权范围以当前任务为准。

| Skill 与入口 | 适用场景和调用 | 依赖、输入、输出与协作 |
| --- | --- | --- |
| `.agents/skills/ui-ux-pro-max/SKILL.md` | 设计、审查界面与交互。读入口后运行 `python .agents/skills/ui-ux-pro-max/scripts/search.py "focus" --domain ux`。 | Python 标准库和随包 CSV。输入关键词、产品或栈，输出 UX、布局、动效、色彩建议。已实测关键词检索。与 UI Styling、浏览器验收配合。 |
| `.agents/skills/ui-styling/SKILL.md` | 响应式、键盘交互、组件样式或可访问性。按入口选对应参考页或运行 `scripts/tailwind_config_gen.py --help`。 | 独立生成器使用 Python；shadcn 相关步骤需相应 Node 项目。输入组件/样式需求，输出建议、配置或组件。已验证 CLI 入口。IntentFlow 保持 Vue 与 Element Plus。 |
| `.agents/skills/brand/SKILL.md` | 品牌、资产与色彩核对。按入口调用 `scripts/validate-asset.cjs` 等。 | Node、相应品牌指南和资产。输入徽标或标识规则，输出校验与待办。脚本语法已检查，与 Design 和 Design System 协作。 |
| `.agents/skills/design-system/SKILL.md` | 三层设计令牌、组件规格与版式。`python .agents/skills/design-system/scripts/search-slides.py "pitch"` 已运行。 | Node 令牌脚本、Python 搜索脚本与本地 CSV。输入令牌或演示目的，输出规范、CSS 或幻灯片结构。与 Brand、Slides 协作。 |
| `.agents/skills/design/SKILL.md` | 按需求路由品牌、图标、Banner、演示与视觉资产。依据目标选择入口章节。 | 输入设计简报与既有资产，输出规范或静态资源。Gemini 图像脚本另需 `google-genai`、`pillow` 和开发者凭据。在线生成路径未验证。 |
| `.agents/skills/banner-design/SKILL.md` | 用于首屏和横幅构图。按入口选平台、尺寸与风格。 | 输入画幅、文案和资产，输出版式、HTML/CSS 或图片。完整生成路径还引用 `frontend-design`、`ai-artist`、`ai-multimodal`，仓库没有捆绑这些依赖。可先使用本地设计参考。 |
| `.agents/skills/slides/SKILL.md` | 战略叙事和 HTML 幻灯片。按入口和模板准备页面。 | 输入叙事和数据，输出 HTML 与 Chart.js 图表。调用 Design System 的令牌或版式搜索，渲染时使用浏览器。 |
| `.github/skills/add-community-extension/SKILL.md` | 上游 Spec Kit 社区目录维护。输入提交议题或 URL，依指引核验目录条目。 | 需要 GitHub、网络及相应权限。输出目录与文档改动，外部 PR 或评论需取得授权。IntentFlow 应用开发无需加载。 |

应用内教学技能是另一套资产。`skill_runtime/__init__.py` 枚举目录，每个技能使用 `skill.yaml`、`input.schema.json`、`output.schema.json`、`instructions.md` 和 `checklist.yaml`。通过 `GET /api/skills`、工作台当前任务以及应用 API 调用。

| 目录 `skills/<id>/` | 输入与输出 |
| --- | --- |
| `project-understanding` | 项目说明、目录和相关材料 → 项目上下文与待确认项。 |
| `evidence-analysis` | 证据和项目上下文 → 问题、影响和证据关联。 |
| `requirement-engineering` | 已确认问题和材料 → 需求规格及验收条件。 |
| `intent-design` | 规格、证据与约束 → 修改范围、保护行为与验证约定。 |
| `change-verification` | 工程意图与固定代码版本 → 测试证据和验证判断。 |
| `outcome-evaluation` | 已验证的当前提交与运行材料 → 效果评估及下一步决定。 |

### 跨 Harness 适配

- **Codex** 从项目根读取 `AGENTS.md` 并查找 `.agents/skills`。显式指定时使用 `$ui-ux-pro-max` 等名称。宿主未加载技能时可以从相对路径读取完整目录。 [Codex 项目指引](https://learn.chatgpt.com/docs/agent-configuration/agents-md) · [Codex Skills](https://learn.chatgpt.com/docs/build-skills)
- **Claude Code** 的新版可通过 Project instructions 直接读取 `AGENTS.md`。旧版或显式使用 Claude 指令文件时，可在本地项目根的 `CLAUDE.md` 写 `@AGENTS.md`。把所需技能的完整目录适配到 `.claude/skills/<name>/`，保留 `scripts/`、`references/` 和数据。可在本机创建目录链接，或复制后按版本同步。在新会话用 `/context all` 核对指令，确认 `/<name>` 能列出或调用。用户级安装适合多项目复用。 [Claude Code 上下文](https://code.claude.com/docs/en/memory) · [Claude Code Skills](https://code.claude.com/docs/en/skills)
- **其他 Harness** 按其文档设置项目指令与技能查找目录。把入口文件和相对资源放在同一技能目录。没有技能发现功能时，明确要求 Agent 读取 `AGENTS.md` 和指定 `SKILL.md`。上游 Specify 的各 Agent 命令安装位置见[集成目录](docs/reference/integrations.md)。
- **Superpowers** 在本次 Codex 宿主的插件缓存中确认版本 7.0.1，已读取计划和完成前验证技能。它作为个人 Harness 插件安装，按官方说明启用并验证技能列表。仓库 `docs/superpowers/` 保存部分项目规格和计划。 [Superpowers 安装](https://github.com/obra/superpowers)
- **Frontend Design** 仅在共享设计技能中看到引用，在项目技能和本机插件缓存中未找到独立入口。Claude Code 可按需从官方插件目录安装，其他客户端按支持的技能目录适配并检查 `SKILL.md`。当前应用视觉可凭现有 CSS、UI/UX Pro Max 和浏览器完成验证。 [Anthropic Frontend Design 插件](https://claude.com/plugins/frontend-design)

## MCP 与浏览器验证

本项目的本地运行由 Git、PowerShell、npm 和 Python 支持。Chrome DevTools MCP 在这次归档实际连接到本机预览并读取了 DOM 快照与控制台。Git 和 Playwright 通过命令行调用。应用构建、模型调用与源码分发没有 MCP 运行依赖。个人配置保留在 Harness 内。

| 客户端 | 独立 Chrome 会话示例 | 验证 |
| --- | --- | --- |
| Codex CLI | `codex mcp add chrome-devtools -- npx -y chrome-devtools-mcp@latest --isolated` | `codex mcp list`，然后在新会话调用 `list_pages`。 |
| Claude Code | `claude mcp add --scope local chrome-devtools -- npx -y chrome-devtools-mcp@latest --isolated` | `claude mcp list`，或用 `/mcp` 查看运行状态。 |
| 其他客户端 | 在其本地 MCP 配置中设 stdio 命令 `npx`，参数为 `-y chrome-devtools-mcp@latest --isolated`。Windows 如果宿主无法直接解析 npm shim，按其文档使用 `npx.cmd` 或 `cmd.exe /d /c npx …`。 | 检查工具列表，再打开本地应用。 |

登记个人环境使用的 MCP 发行版本，跨机复验时用明确版本重现。需要已启动的专用 Chrome 时，使用独立 profile 并传入 `--browser-url=http://127.0.0.1:9222`。Chrome 144+ 自动连接使用 `--autoConnect` 并在 Chrome 允许调试连接。优先在同一台机器或同一个隔离执行环境运行应用和浏览器。 [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) · [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Chrome DevTools MCP 配置](https://developer.chrome.com/docs/devtools/agents/get-started/configuration/)

1. 核对目标 `/api/health`、页面 URL 和版本，再通过 `list_pages`、`new_page`、`take_snapshot` 定位真实页面。
2. 在桌面和窄屏截取前后对照，检查输入、键盘焦点、弹窗滚动、表格和失败提示。用 `list_console_messages` 检查错误，需要时查看网络请求状态。
3. 若页面连接失败，先在浏览器所在环境请求 `/api/health`，确认端口、Vite 代理、进程归属和回环可见性。工具列表为空时检查 Node/npx、启动参数、宿主批准和 MCP 日志。CDP 模式可请求 `http://127.0.0.1:9222/json/version` 验证调试端口。
4. 把现象缩成可复现步骤，再修改对应组件并重新构建。以相同窗口宽度与项目状态重复操作。MCP 套接字、网络或宿主连接异常时继续用 Playwright 验证，记录限制和实际证据。
5. 验收截图保存到独立测试输出。排除非目标标签页、账号、模型凭据和真实数据。 [Chrome DevTools MCP 排查](https://github.com/ChromeDevTools/chrome-devtools-mcp/blob/main/docs/troubleshooting.md)

## 标准开发工作流

```mermaid
flowchart TD
    A[理解需求] --> B[读取工程上下文]
    B --> C[分析现有代码与测试]
    C --> D[规划任务与验收条件]
    D --> E[选择 Skills]
    E --> F[修改代码]
    F --> G[运行前后端]
    G --> H[浏览器和自动化测试]
    H --> I{满足验收条件}
    I -- 继续修正 --> F
    I -- 进入验收 --> J[人工核对]
    J -- 需要修正 --> F
    J -- 确认 --> K[Git 提交]
    K --> L[更新文档]
    L --> M[交接]
```

| 阶段 | 输入及执行 | 输出与完成判据 |
| --- | --- | --- |
| 理解需求 | 读任务、参考材料与现状，确定行为和影响范围。 | 可观察的验收条件，分清必要变更与可选改进。 |
| 读上下文、分析代码 | 查看 Git 状态、AGENTS、版本说明、入口、服务和旧测试。 | 确定基线、真实调用链、数据与兼容边界。 |
| 规划、选 Skills | 列出最小改动、分步验证和回退点，加载相关技能。 | 每项修改可指向文件与验收证据。 |
| 修改代码 | 沿用已有组件和数据契约，针对遗漏的回归补充测试。 | 最小可维护差异，老项目或材料仍可读取。 |
| 启动前后端 | 使用独立环境与数据目录，核对版本及端口。 | 后端健康，浏览器可进入本次目标页面。 |
| 浏览器与自动化 | 跑相关单测、API 和 E2E，观察焦点、宽度、控制台和请求。 | 留存命令、结果、环境及截图范围。 |
| 修正 | 根据失败证据修改实现或测试同步条件，复验原步骤。 | 对应断言复验通过，范围外问题有记录。 |
| 人工验收 | 围绕用户任务逐步检查，复核测试的真实覆盖范围。 | 确认交付行为，注明阻断项及人工事项。 |
| Git 提交 | 审查暂存区，按约定式提交与 Agent 署名。 | 可定位的提交，工作区状态清晰。 |
| 更新文档 | 更新运行方式、约定、结果和已知问题，需要时提交文档。 | 文件与实际代码一致，链接有效。 |
| 交接 | 交付版本、路径、验证范围、待办和继续开发入口。 | 新开发者可在自己的机器恢复开发。 |

### 示例 · 资料室原始动作表显示为一段文字

1. 通过物业示例的第 1 轮资料室进入「首轮字段状态与角色约定」。核对 `examples/property-management/case-materials/round-01/03-rules.md` 原文与行号，再从 `PropertyCasePanel.vue`、审阅和历史回看追到共用渲染。
2. 验收条件为动作、身份、前置状态、结果四列，表头加七条记录，轮次来源和版本只展示一次。桌面完整可读，340 像素宽度时横向滚动限制在表格内部。
3. 用 UI/UX Pro Max 检索可读性和焦点建议。修改 `apps/web/src/markdown.ts` 和 `MarkdownContent.vue`，使用 `MaterialDocument.vue` 服务多个入口，在 `detail-reading.css` 设置局部滚动。
4. 在 `apps/web` 执行 `npm run test -- src/markdown.test.ts` 与 `npm run build`，再运行 `npx playwright test e2e/interaction.spec.ts`。窗口调整至窄屏，确认资料面板、审阅、键盘关闭和控制台表现。
5. 在已进入后续轮次的独立项目中打开第 1 轮只读材料，核对表格与冻结成果。把测试范围和结果记入版本说明。提交时带上工程背景和验证方法即可交给没有旧聊天记录的 Agent。

## 工程状态与恢复

| 项目 | 本次交接记录 |
| --- | --- |
| 架构 | Vue/Vite 页面调用同源 FastAPI 或 Vite 代理；SQLite 持久化版本与证据，工程合同约束教学成果。入口见 AGENTS。 |
| 已完成 | 3.4 首页与教学工作台改版、学习指南可视化、案例阅读与项目 AI 设置。详细实现与覆盖范围见版本说明。 |
| 当前任务 | 分支 `3.4` 本地归档、验收及跨 Harness 交接，以本文件和版本说明记录结果。 |
| 设计决策 | 应用版本从 `intentflow_core/release.py` 供 API、前端显示和启动器读取。资料共用安全的 Markdown 渲染。项目 AI 凭据独立于应用 SQLite 和开发 Harness。 |
| 待办与限制 | 查看版本说明中的验收阻断项。优先复验四轮完整流程、真实供应商连通性和待维护的依赖或测试覆盖。 |
| 测试证据 | 版本说明记录命令、环境和结果。再次运行后记录日期、提交、输入、失败位置和结论，并同步此表。 |
| 最近提交 | 功能基线 `618df64`。归档提交及标签以 `git log -5 --oneline --decorate` 和 `git tag --list v3.4.0` 为准。 |
| 下一步入口 | 开发新功能先写清可验收范围，从 `App.vue`、`apps/api/main.py` 和对应工程模块追踪；发布阻断先按版本说明复现。 |

每次暂停或交接保留一条可恢复记录，至少写下日期、分支、基线提交、完成项、进行中的文件、已经尝试的命令、结果、阻断项与下一条操作。临时记录可以个人保存，影响团队的结论更新本节或版本说明并提交。

## Git 协作与发布

- `3.4` 是当前本地归档分支，归档开始时没有上游跟踪。已有 `3.3.1`、`3.3.9`、`feat/intentflow-3.2.0`、`feat/intentflow-3.3.0` 及旧标签和远程跟踪引用。开始时用 `git branch -avv`、`git status --short --branch` 和 `git log --oneline --decorate` 核查实际引用。查看旧版本优先用 `git show <ref>:<path>` 或 `git diff <old>..<new>`。
- 日常按议题从确认的基线切分支。分支使用 `feat/`、`fix/`、`docs/`、`chore/`，已有问题单时带编号。需并行派生时可以另建临时 worktree，避免覆盖别人的工作区。用 `git diff --cached --check`、`git diff --cached` 审查暂存内容，提交采用 `feat:`、`fix:`、`docs:`、`chore:` 等类型。
- Agent 提交增加 `Assisted-by: <agent> (model: <model>, autonomous)` trailer。人工逐行审阅或共同编写时按实际标识。PR 审阅和评论遵循 [Spec Kit 维护规则](docs/reference/specify-agent-maintenance.md#agent-disclosure-for-prs-comments-and-commits)。
- 正式版本在验收通过的提交上使用 `git tag -a v3.4.0 -m "IntentFlow V3.4.0"`，随后用 `git show --no-patch v3.4.0` 核对指向与版本。仓库的上游 `.github/workflows/release.yml` 订阅 `v*` 标签，团队获准远程发布时应先确认上游 CLI 和 IntentFlow 发布流程的分工。此次仅在本地交付。
- 从交接提交导出源码，按发布说明的范围筛除本地状态与设计参考截图。ZIP 注释保存提交 SHA。用 `python -m zipfile -t IntentFlow-V3.4.0.zip` 检查压缩包，再到独立位置解包，按锁文件重装依赖并运行健康检查和项目创建。
