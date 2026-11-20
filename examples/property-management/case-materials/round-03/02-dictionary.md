# 第三轮工单数据字典

所属：第3轮；材料版本：property-materials-1.2；来源：教学任务与验收约定。

orders.json为本轮独立模拟样本，12条。字段：id编号；status状态；has_schedule是否有明确安排；repeat_calls模拟重复咨询次数；contact_text拟提供的联系安排。
这些是需求分析样本，不是应用已成功输出。at与contact_at为同一业务时间轴上的整数分钟值，at <= contact_at <= at + 1440（含两个端点，排除bool）；expected_contact保存contact_at值；contact_time为居民详情返回字段。
样本无抽样代表性，repeat_calls不能证明安排展示的因果效果。

## 时间与数据质量

at默认540代表教学时间轴540分钟；contact_at=630保存为expected_contact=630，并非“再过630分钟”。合法区间含at和at+1440。bool、浮点数、None、过去与超上界值不合法。
contact_text只用于教学分析，不能直接转存为程序contact_at。has_schedule=false配contact_text=null表示该快照未提供安排，不代表历史从未安排。repeat_calls不包含首次询问。

## 3.3方案衔接

本文件描述共同联系安排基线。新建3.3项目须先比较并明确应用A/B/C；B已有安排的更新使用reschedule并填写理由，C增加客服只读复核。方案比较卡是新增教学约定，模拟样本不能证明这些需求的真实频率。
