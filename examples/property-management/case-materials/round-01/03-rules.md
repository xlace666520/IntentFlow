# 首轮字段状态与角色约定

所属：第1轮；材料版本：property-materials-1.1；来源：教学任务与验收约定。

居民可以提交、查看本人工单、确认本人待确认工单；客服受理和派单；维修人员只处理分给自己的工单。
状态：submitted→accepted→assigned→processing→completed→closed。工单编号不能重复；title/location非空；complete要求非空result。
查询不改变业务状态；拒绝操作不产生成功状态变更。教学身份切换不等同于生产账号认证。
首轮数据字段：id、owner、title、location、status、assignee、result、history；next_number用于编号。JSON保存不是并发数据库。

## 动作表

|动作|身份|前置状态|结果|
|---|---|---|---|
|submit|居民|无|submitted|
|accept|客服|submitted|accepted|
|assign|客服|accepted|assigned|
|start|本单负责人|assigned|processing|
|complete|本单负责人|processing且非空结果|completed（待居民确认）|
|close|报修本人|completed|closed（已关闭）|
|view|按本人/负责人/客服权限|已有工单|返回独立副本，不写历史|

拒绝操作必须保持完整state、next_number及history不变。本人查看工单属于首轮，不延后第二轮。
