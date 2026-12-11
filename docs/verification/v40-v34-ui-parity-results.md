# 4.0 / V3.4 界面对齐执行记录

执行日期：2026-12-11（Asia/Shanghai）。此文随执行更新；未列明通过的项目均未验收。

目标基线：`9974919496b7f58e9e5c9026d1d8e2ab2e0c5e1c`，版本 4.0.0。
来源：`babc70cc13f3266c20b2df09a406609c85f57e35`，版本 3.4.0。
开发分支：`feat/v40-v34-ui-parity`。
原有 `README.zh-CN.md` 删除和未跟踪方案原样保留。

## 材料完整性

原工作区只读审计：物业 45 项中 17 项原始哈希不符，全部仅 CRLF 转 LF 后精确匹配；校园 44 项全部匹配。
对应 HEAD blob 已是正确 LF，已有 `.gitattributes` 的 `text=auto eol=lf` 正确，无须更改清单和属性。
原始审计、Git blob SHA、字节数保存在 `tmp/v40-v34-parity/material-before.json`。
实际修复仅包括物业 `case-materials/catalog.json` 和 `round-03/01-task.md` 至 `08-summary.md`、`round-04/01-task.md` 至 `08-summary.md` 共 17 项（以修复日志逐项路径为准）。无正文或清单更改，Git 可能不产生内容差异。

新增检查默认只读；显式修复须全体预检、临时副本通过 `read_directory`，且字节仅换行不同。缺文件、BOM、正文变化均拒绝并保持所有待修资源不变。目录/ZIP 加载器未改。

失败证据：新增测试首次运行 2 failed、5 passed（物业原始哈希不符，修复工具尚不存在）。
修复后：`pytest tests/v36/test_builtin_material_integrity.py tests/v36/test_case_packages_and_sandbox.py tests/v20/test_ai_providers.py tests/v20/test_version_consistency.py -q`，退出 0，38 passed。另有一条依赖弃用警告。
日志：`tmp/v40-v34-parity/material-{red,fix,green}.txt`。
干净检出验证和真实 API 两案例创建：待验证。

## 隔离运行

来源独立本地 clone：`tmp/v40-v34-parity/reference`，detached HEAD，独立 `.venv`、npm ci 和 build 已成功。
来源 18940、候选 18941，通过各自启动器启动，独立临时数据库与日志，无真实课堂数据。
两端 `/api/health` 分别实测报告 3.4.0 / 4.0.0。
来源初始 Git 工作区干净；候选保留用户原有状态。

## 后续验收

阅读组件、AI API、AI 弹窗、工作台入口、R01–R10 对照矩阵、全量回归、独立任务及四轮路线：待执行，不能据此文声称完成。

## 阅读组件阶段

从固定来源复制 MarkdownText、MarkdownContent、MaterialDocument、markdown.ts、detail-reading.css、NaturalData 的阅读结构；保留目标 naturalData.ts 的 4.0 字段语义。按区域接入 App、StageReviewDialog、TeachingCasePanel（物业与校园共用）、EngineeringWorkspace；LearningWorkspace 与时间线保留原始行号协议。未整文件覆盖业务组件。

前端来源表格测试移入后先观察 2 failed、3 passed；实现后全部 19 文件 / 71 tests 通过，build 退出 0（既有大包警告）。阅读、结构化引文、反馈修订、时间线浏览器专项 4 项通过；真实材料展示前后 API 原始对象及 lf-v1 行列表完全相等。截图完整视觉矩阵仍待任务 6。

材料阶段补充：从 cb412fda 新建独立干净 clone 后 --check 退出 0；候选真实 API 创建物业和 campus-enrollment 两项目，workflow 均为 8 阶段。

## 已有项目 AI API

新增 GET/PUT/POST test 项目配置路由，公开响应仅摘要，不返回密钥和引用；共享 providers 校验。密钥最少 8 字符；拒绝 localhost、localhost.、127/8、::1 和 IPv4 mapped loopback；自定义远程地址规范化后才允许复用同项目同服务商密钥。暂停保留引用，旧本地地址可读取/暂停但不得测试/启用。新密钥提交失败只清理新建引用文件。

失败测试首次 10 failed；修复后项目配置、供应商和模型失败专项 26 passed（退出 0）。涵盖切换、地址变更、缺失密钥文件、临时测试不保存、项目隔离、失败清理及旧配置。使用 MockTransport，无真实密钥或上游请求。真实隔离实例端到端设置留待前端阶段。

## AI 弹窗与入口

从固定来源移入 AISettings.vue、LearningGuide.vue、workspace-experience.css，App 按语义区域接线，新建弹窗保留校园/案例包/仓库字段。共同控件按来源；自定义远程服务额外地址字段。加载/保存使用请求代次和捕获的项目 ID，切项目关闭弹窗，关闭清空输入密钥，保存不触发模型调用。指南冻结回看按 teachingMode 适配两案例。

真实隔离后端上的 Playwright 项目设置 2 passed（退出 0），覆盖保存、清空输入、暂停恢复、跨项目隔离，以及新项目带入远程配置和本地地址禁用。首轮观察缺入口失败，之后修正测试使用来源实际可见的侧栏入口（桌面顶栏 AI 按来源 CSS 隐藏）。构建成功，前端单测 71 passed。更多失败/异步状态和共同区域截图仍纳入对照矩阵。

## 项目选择与阶段入口

移入固定来源 WorkspaceCoreVisual 与 practiceCases，按区域移植 App 欢迎区、项目摘要与同名 ID、立方体指针事件和阶段 AI 卡片；来源物业案例公开背景与任务移入 PracticeCaseShowcase，校园完整四轮描述及创建逻辑保留。项目摘要日期来自 created_at。4.0 时间线、前置条件、草稿恢复、冻结和独立任务事件保持原接线。阶段卡片的手工入口只影响本次生成方式。

浏览器工作台专项 1 passed，核对同名身份、搜索、正确项目选择、来源立方体及校园完整案例入口；加上前阶段项目 AI 2 项均已通过。项目选择测试须点击展开后输入并等待过滤结果，避免把 Element Plus 的搜索框值当作选中标签。71 前端单测与构建通过。
