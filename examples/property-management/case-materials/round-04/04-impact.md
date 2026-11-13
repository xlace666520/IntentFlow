# 第四轮影响分析与方案比较

所属：第4轮；材料版本：property-materials-1.1；来源：待填写模板，非执行记录。

对维护请求逐项映射：maintenance.py状态与权限、readmodel.py终态展示、storage.py兼容、回归测试、运行任务。
比较原地兼容读取与一次性迁移：教学样例优先get读取兼容，若需要迁移必须给出备份、试运行、失败恢复和审计。
不能为一个状态例外放开所有权限，也不能静默丢弃无法解析的保存文件。

## 兼容测试输入

使用测试中提交、受理、派单、维修得到的有效state，删除可选expected_contact即得到缺字段旧记录；保留owner/id/status/assignee/result/history/next_number。
损坏夹具为无法解析的JSON（例如截断的{"tickets":）或错误结构；仅在临时副本构造，另存损坏原件并准备有效备份。默认选择兼容读取，不批量改写历史。
