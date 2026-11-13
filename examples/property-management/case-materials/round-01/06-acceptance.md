# 首轮验收与测试映射

所属：第1轮；材料版本：property-materials-1.1；来源：教学任务与验收约定。

test_workflow.py：同一工单跨角色闭环、编号唯一、结果保存。test_permissions.py：非居民提交、他人读取、非负责人处理、他人确认和非客服派单均拒绝。
test_invariants.py：输入缺失、空结果、非法状态、只读查询和JSON恢复。起始任务未实现时测试应失败，完成后必须真实执行。
验收标准在实现前可见。可以在learner_tests/新增有意义测试；不删除断言或修改受保护测试。测试通过仅支持已覆盖条件，不能宣称没有缺陷。

## 固定提交检查

官方必需测试必须发现至少一项检查；学生测试按下方登记策略执行。起始脚手架失败是待实现状态；不能在平台中预填PASS，也不能修改官方断言。

## 测试命令与指标口径


保护行为测试，每行一个JSON参数数组：

```json
["{python}","-m","unittest","discover","-s","tests","-p","test_permissions.py"]
```

验收测试，包含本轮与已释放前轮官方检查：

```json
["{python}","-m","unittest","discover","-s","tests","-p","test_*.py"]
```

不变量测试：

```json
["{python}","-m","unittest","discover","-s","tests","-p","test_invariants.py"]
```

学生新增测试使用登记的补充命令：

```json
["{python}","-m","unittest","discover","-s","learner_tests","-p","test_*.py"]
```

官方必需套件不能零测试通过。四轮均登记上述学习测试命令为可选补充；工程设计选择该命令后它就是本次必需项，零测试不得通过。即使设计时未选择，最终提交新增了符合发现规则的学习测试，也由执行计划纳入并留证；没有新增时显示“无新增学习测试”，不填通过、不伪造执行。服务端、表单、原型任务与runner共用此执行策略，不能用省略命令跳过官方测试。

本轮运行目标：core_closed == 1、persistence_ok == 1、round_contract_ok == 1。它们分别来自固定提交闭环断言、本轮增量state保存恢复和全部必需/已登记检查成功，不是满意度或催办率；填写目标不代表已测得1。
