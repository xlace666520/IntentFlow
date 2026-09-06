# IntentFlow V1.0 开发与验收报告

## 结论

V1.0 已将 V0.2 的六个功能入口整合为一条 8 步 Workflow Workspace，支持空白、Git 和 Benchmark 项目，支持 Manual 与项目级 SiliconFlow 候选建议，并通过真实 Git/Test 形成 L1-L4 Evidence Matrix。

## 已实现

- 8 个统一 Workflow Contract、Readiness、Transition、Next Action、Trace 和自动 Skill Input Builder。
- Project、Artifact、SkillRun 的 V1 字段与独立 `AI_SUGGESTION` 生命周期。
- SiliconFlow OpenAI-compatible JSON Provider、可配置 Model ID、连接测试与本地 Secret Store。
- BenchmarkProjectManifest 与 VISIBLE_CONTEXT / EVALUATION_ONLY 物理隔离。
- Git/本地路径克隆、README/目录/语言/测试/Git History 上下文读取。
- 软件变更 baseline/final commit、真实 diff、L1 范围、L2 保护、L3 不变量、L4 验收。
- Before/After Runtime Evidence、确定性指标比较与 CLOSE/OBSERVE/ADJUST/ROLLBACK。
- 统一四面板浏览器工作区、Gate 缺失提示、单一主动作和全过程追溯。

## 验收证据

- Python：`14 passed`（V1 专项 4 项 + V0.2 回归 10 项）。
- Web 单元测试：`3 passed`。
- TypeScript + Vite production build：通过。
- Playwright：`3 passed`，覆盖 Manual、SiliconFlow-compatible AI mock、Benchmark；三条均完成 Git commit、真实测试、Runtime Evidence 和 Outcome。
- `git diff --check`：通过。

## 安全与边界

专项测试验证 API Key 不进入 API 响应、Artifact、SkillRun 输入或 SQLite；只有独立 secret 文件保存明文。Benchmark gold/hidden data 不出现在项目详情、上下文和 Artifact API，只保存于 evaluation-only 目录。Verification 的判定路径不调用 LLM。

## 未能在本机完成的外部验收

本机没有 `SILICONFLOW_API_KEY` 或 `INTENTFLOW_SILICONFLOW_API_KEY`，因此没有执行真实 SiliconFlow 在线请求。连接协议、JSON Schema、候选状态和完整 AI 工作流已通过本地 OpenAI-compatible mock 验证；真实在线验收仍需用户在创建项目时提供有效 Key。此项不应被描述为已通过。
