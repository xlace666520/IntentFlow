# 第四轮变更单 E4-B1：改约原因受控分类与历史兼容规范

所属：第4轮（方案B）；材料版本：property-events-1.0；来源：教学维护变更约定。

## 变更要求
1. 物业维护复盘要求将新建改约（`reschedule`）的原因纳入三类受控枚举 `category`：
   - `resident_time_change`（居民临时调整方便时段）
   - `parts_preparation`（配件调拨或工具准备）
   - `urgent_dispatch`（突发抢修任务协调）
2. 每次 `reschedule` 仍须同时填写非空文本说明 `reason`；传入未知 `category` 或空 `reason` 必须在写入前拒绝，不得污染 `contact_history`。
3. 旧数据兼容铁律：第三轮或升级前已落盘的 `contact_history` 条目没有 `category` 字段，读取与保存恢复时必须保留原记录顺序与原文，缺省标记为 `legacy_unclassified`，严禁拒载旧存档或编造具体业务分类。
