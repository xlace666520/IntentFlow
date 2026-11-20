# 第三轮方案准备弹窗实施计划

> For agentic workers: 使用 superpowers:executing-plans 在当前独立 3.3 目录实施；用户已批准本对话中的方案。该界面功能实施时未提交Git；其后用户另行授权按功能整理提交，提交记录见外置交付材料。

**Goal:** 方案比较只在第三轮准备弹窗中进行，八阶段保留简短标记和只读查看入口。

**Architecture:** 复用现有预览、应用、工程依据与副本机制，不改变八阶段顺序及后端前置限制。PropertyCasePanel 管理弹窗与紧凑摘要；property 状态接口返回绑定当前生效 DECISION_APPLIED 记录的只读摘要。

**Tech Stack:** Vue 3、Element Plus、FastAPI、SQLAlchemy、pytest、Playwright。

**Spec:** 本对话已批准的 2026-11-19 方案：第三轮首次准备弹窗；已应用默认只读；八阶段不重复表单；第四轮继承和冻结回看；调整保留旧成果并沿用副本保护。

## 全局约束

- 仅修改独立 IntentFlow-V3.3.0；保留 3.2.0、用户现有修改、课堂数据和历史记录。
- 本段记录界面实施时的约束：当时不暂存、提交、推送、迁移数据库或更改现有工程决策规则；后续Git整理按用户另行批准的提交方案执行。
- 先失败测试，再实现；测试数据独立，pytest basetemp 在应用 Git 外。
- 验证完成后沿用本会话已授权的3.3服务重启方式，仅重启当前目录、原数据目录对应的8879实例；启动器如检测到忙碌任务则不强制中断。不授权数据迁移或路径修复。
- 沿用既有分组测试、引用、候选留空、明确应用和代码保护规则。

## Review Focus

1. 已应用项目重新打开不能弹出编辑表单，不能丢失理由、引文及当前方案。
2. 未选择时关闭弹窗仍可重新打开；切换阶段不反复强制弹窗，接口仍拒绝绕过选择。
3. 第四轮和冻结轮次只读，不能在详情中调整方案或创建副本。
4. 历史记录缺失或指向其他项目时，不暴露其他项目内容，不伪造理由。
5. 弹窗内失败保留填写内容；移动端可阅读、关闭和操作，预览过期仍由后端拒绝。

## Task 1: 方案准备与历史回看

**Files:** 修改 apps/api/property_teaching.py、intentflow_core/decisions.py、apps/web/src/PropertyCasePanel.vue、apps/web/src/property.css；增加 tests/v20/test_decision_summary.py；适配 apps/web/e2e/decisions.spec.ts、evidence-reference.spec.ts、support/property-four-rounds.cjs 与独立浏览器夹具。

**Interfaces:** property 状态增加可空 decision_record：id、option_id、reason、applied_at、evidence_refs（id、version、行范围、title、origin）。仅来自当前项目、当前 decision_selection.decision_revision_id 的 DECISION_APPLIED，历史字段不齐则明确显示不可用。现有 decisions/options、preview、apply、fork、validity 接口保持含义。

- [x] 写 API 测试：应用前为空、应用后理由与引用可核对、切换方案读取新记录、第四轮继承同一记录、越项目引用和记录缺失不泄露、不写入新记录或提交。
- [x] 写浏览器测试：首次弹窗；关闭与重新打开；预览不应用；应用后关闭；八阶段无选择表单；详情只读且理由引用恢复；第四轮与冻结回看；移动端无溢出。
- [x] 运行上述测试，记录 RED；预期旧接口缺少 decision_record、旧页面没有准备弹窗。
- [x] 返回当前方案记录摘要；添加准备/详情弹窗，已应用默认只读，调整在详情内显式触发；完整轮次介绍只在项目理解显示，其他阶段使用紧凑轮次信息。
- [x] 适配现有浏览器四轮入口，复验专项测试、Web 单元测试与构建，以及必要的决策/候选/轮次 API 回归。
- [x] 走一次正常四轮浏览器流程，保留截图与执行证据；这是确认新入口没有阻断原流程所需。
- [x] 按本次修改前文件快照进行独立审阅；处理重要发现，核对原版文件与 Git 状态；保留任务记录，不进行 Git 提交。

**验证命令:** 私有浏览器 runner（端口 8873），`python -m pytest tests/v20/test_decision_summary.py ... -q --basetemp <应用仓库外路径>`，`npm test -- --run`，`npm run build`。预期所有指定检查通过；不以页面点击代替实际代码验证和运行记录。
