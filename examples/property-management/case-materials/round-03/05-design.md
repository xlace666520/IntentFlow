# 第三轮联系安排设计约束

所属：第3轮；材料版本：property-materials-1.1；来源：教学任务与验收约定。

本轮允许按设计扩展maintenance.py与readmodel.py。负责人在assigned/processing状态执行set_contact；contact_at为操作时间后24小时内整数。
建议约定act增加contact_at可选参数；持久字段expected_contact；居民详情contact_time仅在assigned/processing返回，其他状态为None。旧工单get读取兼容；查询不产生写入。
测试和run_demo.py保持保护；测试test_round03.py在本轮开启时加入，不在前两轮制造不属于其范围的失败。
