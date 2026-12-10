# IntentFlow 工程指引

IntentFlow 是本地软件工程教学工作台。物业案例按四轮演进，每轮包含项目理解、问题与证据、需求与原型、工程设计、代码变更、验证与复验、运行评估、过程复盘。校园报名案例用于已有仓库的并发容量练习。当前应用版本为 3.4.0，归档开发分支为 `3.4`，功能基线为 `618df64`。V3.3.2 源码对照基线为 `435d847e`。以[版本说明](IntentFlow-V3.4.0-Release-Notes.md)中的验收状态和实际 Git 标签为准。

## 恢复上下文

1. 在仓库根目录执行 `git status --short --branch`、`git log -5 --oneline --decorate`，核对分支、工作区和来源提交。解包目录从版本说明取得等价基线。
2. 读[版本说明](IntentFlow-V3.4.0-Release-Notes.md)了解已交付能力、已知问题和验收证据，读[Agent 工程工作流](IntentFlow-Agent-Workflow.md)了解架构、当前任务和交接流程。
3. 从入口找到对应实现、调用方、数据边界与现有测试。涉及教学流程时核对本轮材料、工程合同和历史冻结规则。
4. 涉及上游 Specify 时参考 [Spec Kit Agent 集成维护指引](docs/reference/specify-agent-maintenance.md)。原有集成注册、安装清单、脚本三套实现等约束适用于相应模块。

## 工程地图

| 路径 | 责任 |
| --- | --- |
| `apps/web/` | Vue 3、Element Plus、TypeScript、Vite。入口 `src/main.ts`，导航与任务编排在 `src/App.vue`，浏览器用例在 `e2e/`。 |
| `apps/api/` | FastAPI 应用装配和业务路由。生产式本地运行时同源服务 `apps/web/dist`。 |
| `intentflow_core/` | SQLite 数据与版本迁移、项目和工程阶段、教学状态及证据契约。应用版本在 `release.py`。 |
| `adapters/`、`skills/`、`skill_runtime/` | 模型和工具适配、应用内技能定义及校验。 |
| `examples/` | 可复制的练习仓库、教学模拟数据和分轮材料。 |
| `scripts/`、`start-intentflow.cmd` | Windows 启动、只读探测和实例管理。 |
| `tests/v02/`、`tests/v10/`、`tests/v20/` | 应用 API、教学工程、启动及行为回归。 |
| `src/specify_cli/`、`extensions/`、`presets/`、`templates/`、`workflows/` | 上游 Spec Kit CLI 与可维护的发行资产。 |

## 运行与验证

在 Windows 双击 `start-intentflow.cmd`，或在仓库根执行 `cmd /c start-intentflow.cmd -NoBrowser`。默认地址为 `http://127.0.0.1:8880/`。只读检查用 `cmd /c start-intentflow.cmd -CheckOnly -NoBrowser`。已有实例占用端口时，为新实例指定空闲 `-Port` 和独立 `-DataDirectory`、`-LogDirectory`。

开发时可在根目录的独立 Python 虚拟环境运行 `python -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8765`，在 `apps/web/` 执行 `npm ci`、`npm run dev`。Vite 开发口通常为 5173，`/api` 代理到 8765。Windows 可执行 `npm.cmd`，无需激活虚拟环境即可使用 `.venv/Scripts/python.exe`。

- 前端验证运行 `npm run test`、`npm run build` 和相关 Playwright 用例。Playwright 默认启动 8766 的隔离测试后端，Chrome 路径可通过 `CHROME_EXECUTABLE_PATH` 指定。
- 后端验证使用本项目虚拟环境的 `python -m pip check` 和 `python -m pytest tests/v02 tests/v10 tests/v20`。涉及 Specify、模板或集成时运行相应上游用例或全量 pytest。
- 使用浏览器检查实际入口、桌面和窄屏、焦点、控制台及请求错误。用测试数据库创建项目并记录教学阶段、数据来源和完成判据。
- Chrome DevTools MCP 是外部 Harness 工具。优先使用单独的 Chrome 会话，确认 `list_pages` 和目标页的快照、控制台和截图。连接异常时用 Playwright 或独立浏览器继续验证，并记录证据来源。

## 开发约束与 Skills

- 保留教学材料原文、来源、版本与行号。区分课堂模拟、人工判断、真实代码和运行证据。固定提交的测试和运行结果须与当前轮次匹配。AI 候选经审阅后进入正式成果。
- 模型凭据仅在本机配置。测试使用 mock 或开发者自己的凭据，交接资料仅包含脱敏结果。用独立数据库验证迁移、删除、写入和自动化。
- 沿用 Vue、Element Plus 和现有样式体系，避免因通用技能说明引入无关框架。界面任务先从 `.agents/skills/ui-ux-pro-max/SKILL.md` 和 `.agents/skills/ui-styling/SKILL.md` 查起。品牌、版式和资源生成查看工作流文档的完整技能清单。
- `skills/*/skill.yaml` 是应用内教学能力，按对应输入输出 Schema 与核对清单维护。`.agents/skills/*/SKILL.md` 是开发 Agent 的辅助能力。`.github/skills/` 服务上游目录维护。Superpowers 由各开发者在自己的 Harness 中安装。Claude Code 可通过 `CLAUDE.md` 的 `@AGENTS.md` 引用与按需适配 Skills。详见[工作流](IntentFlow-Agent-Workflow.md)。

## 开发、提交与交接

按需求理解、读取上下文、分析实现、计划和选择 Skills、实现、运行、测试、修正、人工验收、提交、文档与交接的顺序执行。每次交接记录变动范围、证据、失败、待办和恢复入口。

沿用 `feat/<slug>`、`fix/<slug>`、`docs/<slug>`、`chore/<slug>`，已有议题编号时加在短名之前。使用约定式提交，Agent 提交须添加 `Assisted-by:` trailer，并保留工具生成的协作者标识。在现有发布分支归档时保留原提交关系，远程发布与历史修改分别取得明确授权。PR 和评论沿用[上游协作与署名要求](docs/reference/specify-agent-maintenance.md#agent-disclosure-for-prs-comments-and-commits)。

同步受影响的 README、接口/运行文档、版本说明与工作流中的工程状态。提交前检查实际差异和验证结果。正式标签须建立在完成验收的本地提交上。
