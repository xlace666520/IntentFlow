# IntentFlow V1.0 开发与验收报告

## 结论

V1.0 已将 V0.2 的六个功能入口整合为一条 8 步工作流空间，支持空白、Git 和基准案例项目，支持手工模式与项目级智谱 BigModel 候选建议，并通过真实版本控制与测试形成 L1-L4 证据矩阵。

## 已实现

- 8 个统一 Workflow Contract、Readiness、Transition、Next Action、Trace 和自动 Skill Input Builder。
- Project、Artifact、SkillRun 的 V1 字段与独立 `AI_SUGGESTION` 生命周期。
- 智谱 BigModel 对话补全接口、结构化 JSON 输出、可配置模型、连接测试与本地密钥存储。
- BenchmarkProjectManifest 与 VISIBLE_CONTEXT / EVALUATION_ONLY 物理隔离。
- Git/本地路径克隆、README/目录/语言/测试/Git History 上下文读取。
- 软件变更 baseline/final commit、真实 diff、L1 范围、L2 保护、L3 不变量、L4 验收。
- Before/After Runtime Evidence、确定性指标比较与 CLOSE/OBSERVE/ADJUST/ROLLBACK。
- 统一四面板浏览器工作区、Gate 缺失提示、单一主动作和全过程追溯。

## 验收证据

- Python：`14 passed`（V1 专项 4 项 + V0.2 回归 10 项）。
- Web 单元测试：`3 passed`。
- TypeScript + Vite production build：通过。
- Playwright：`3 passed`，覆盖手工模式、智谱兼容智能模拟、基准案例；三条均完成版本提交、真实测试、运行证据和效果评估。
- `git diff --check`：通过。

## 安全与边界

专项测试验证 API Key 不进入 API 响应、Artifact、SkillRun 输入或 SQLite；只有独立 secret 文件保存明文。Benchmark gold/hidden data 不出现在项目详情、上下文和 Artifact API，只保存于 evaluation-only 目录。Verification 的判定路径不调用 LLM。

## 外部接口验收

默认服务已切换为智谱 BigModel，使用官方 `https://open.bigmodel.cn/api/paas/v4/chat/completions` 对话补全接口、Bearer 鉴权和 `json_object` 结构化输出。已使用本机安全存储中的示例项目密钥完成真实 `glm-4-flash-250414` 连接测试。页面创建项目时要求输入接口密钥，密钥不会写入数据库、代码仓库或导出内容。
