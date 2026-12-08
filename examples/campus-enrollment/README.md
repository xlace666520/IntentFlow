# 校园活动报名与候补递补

这个案例使用 Python 标准库和模拟角色。每轮在固定的范围内完成代码变更，并运行当前目录 `tests/` 下已发布的官方测试。可在 `learner_tests/` 中补充自测。

```text
python -m unittest discover -s tests -v
python run_demo.py
```

| 轮次 | 任务 | 业务模块 |
| --- | --- | --- |
| 1 | 完成容量校验、本人报名和取消 | `round1_enrollment.py` |
| 2 | 展示本人报名状态和组织者汇总 | `readmodel.py` |
| 3 | 实现满额候补与所选 M 或 Q 递补方案 | `waitlist.py`、`readmodel.py` |
| 4 | 支持容量调整、重报留痕和旧存档恢复 | `waitlist.py`、`readmodel.py`、`storage.py` |

初始版本已提供模拟角色、活动创建和本地存储，可根据第 1 轮测试完成待实现的报名和取消函数。`models.new_state()` 创建空状态，`state["activities"]` 通过活动编号索引活动，每个活动的 `enrollments` 按学生编号记录当前状态，`enrollment_history` 保存历次变化。已发布的测试随轮次累积。

在 `enroll_student` 和 `_cancel_student` 中补齐首轮业务规则。`cancel_enrollment` 在正式名额释放后调用已有的 `after_cancellation` 接口，第三轮通过此接口运行所选递补方案。候补退出只移除自己的候补记录。
