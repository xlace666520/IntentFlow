# IntentFlow V1.0 使用说明

完整的新手操作步骤、中文示例项目演练和常见问题请参阅 [`IntentFlow-V1.0-操作手册.md`](./IntentFlow-V1.0-操作手册.md)。

1. 双击仓库根目录的 `start-intentflow.cmd`，浏览器打开后点击“新建项目”。
2. 选择空白、Git、Benchmark 或内置案例。Git 来源会克隆到 IntentFlow 数据目录；Benchmark 填本地 manifest 路径。
3. 智能辅助可不启用。启用时填写智谱接口密钥并选择模型，先“测试连接”；密钥只保存在 `.intentflow-data/.intentflow-secrets`，页面只显示掩码。
4. 按顶部八步进度条操作。每一步的输入由系统自动装配；分析结果必须完成 Human Gate 后才成为正式 Artifact。
5. “软件变更”只记录 baseline。在外部 IDE 完成修改并 Git commit，回到“工程验证”提交 SHA 或 `HEAD`。
6. 验证由 Git 和真实测试确定 L1 范围、L2 保护行为、L3 不变量和 L4 验收，AI 只能解释结果。
7. 录入 After Runtime Evidence 后评估效果，人工选择 CLOSE、OBSERVE、ADJUST 或 ROLLBACK；ADJUST 只能产生下一轮候选问题。

若端口被占用，可运行 `start-intentflow.cmd -Port 8877`。首次启动若缺依赖，会在仓库 `.venv` 中安装。
