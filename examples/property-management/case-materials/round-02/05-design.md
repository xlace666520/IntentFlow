# 第二轮模块与数据边界

所属：第2轮；材料版本：property-materials-1.1；来源：教学任务与验收约定。

候选修改readmodel.py，返回已有assignee对应姓名及result；不新增业务写入，不绕过本人访问限制，不改变首轮状态流转。
实现可在登记接口和范围内变化；若需改变业务规则或白名单，由教师先修订并登记合同，再重新确认需求和设计。允许范围应最小且可实现；保留tests/**、run_demo.py、storage.py及首轮业务保护。
建议新增测试放learner_tests/。开启本轮释放tests/test_round02.py，作为当前轮次的只读验收依据。

## 读取接口与保护

允许readmodel.py、learner_tests/**。详情从已有assignee/result组装，不新增写入或修改状态。读取前后完整工单深比较必须一致，不把内部可变对象直接交给调用者。改变业务规则或白名单需教师登记新合同。
