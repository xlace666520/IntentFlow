# 第三轮联系安排设计约束

所属：第3轮；材料版本：property-materials-1.2；来源：教学任务与验收约定。

本轮允许按设计扩展maintenance.py与readmodel.py。负责人在assigned/processing状态执行set_contact；contact_at为同一业务时间轴上的整数分钟值，at <= contact_at <= at + 1440（含端点，排除bool）。
建议约定act增加contact_at可选参数；持久字段expected_contact；居民详情contact_time仅在assigned/processing返回，其他状态为None。旧工单get读取兼容；查询不产生写入。
测试和run_demo.py保持保护；测试test_round03.py在本轮开启时加入，不在前两轮制造不属于其范围的失败。

## 状态、类型与端点

负责人仅在assigned/processing填写或更新；居民本人仅在这两状态读取contact_time。其余状态或旧记录缺expected_contact返回None。
at/contact_at为同一教学时间轴整数分钟，at<=contact_at<=at+1440，两端合法且type必须为int（排除bool）。拒绝不改变任何state和历史。新参数应为可选contact_at，其他原有接口保持。

## 3.3方案衔接

本文件描述共同联系安排基线。新建3.3项目须先比较并明确应用A/B/C；B已有安排的更新使用reschedule并填写理由，C增加客服只读复核。方案比较卡是新增教学约定，模拟样本不能证明这些需求的真实频率。
