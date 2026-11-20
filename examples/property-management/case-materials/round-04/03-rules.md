# 第四轮取消返修与权限规则

所属：第4轮；材料版本：property-materials-1.2；来源：教学任务与验收约定。

cancel：仅本人，submitted或accepted；转cancelled。reopen：仅本人，completed且result含原因；转processing，保留负责人并记录原因。
completed、closed、cancelled等非联系展示状态（completed仍可申请返修）不得对居民显示未来联系承诺；返修时清理过期安排。查询缺少expected_contact的旧记录正常返回。
基本本人访问、负责人处理、非空结果等保护不削弱。其他状态取消、无原因返修、其他居民操作必须拒绝且不改变状态。

reopen(result=返修原因)只复用入参名称，不覆盖原维修结果；追加history.reason和history.previous_result，保留既有history。每次complete须在历史留存当次result。

## 维修历史

reopen(result=原因)只复用参数名称，不覆盖工单原result；追加history.reason和history.previous_result，已有历史不变。每次complete历史保存当次result；多次返修仍可追溯每次原因与结果。cancel/reopen清空expected_contact。非法角色、状态或空原因拒绝时完整state和history不变。

## 3.3方案衔接

本轮继续承接第三轮所选方案及全部公共保护。B取消、返修与恢复后仍保留改约历史；C终态移出复核名单、恢复后按相同时点重新计算。不得用通用参考覆盖已选方案的增量。
