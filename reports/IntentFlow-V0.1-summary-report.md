# IntentFlow V0.1 项目总结报告

**报告日期：** 2026-09-06  
**项目分支：** `intentflow-v0.1`  
**上游项目：** GitHub Spec Kit  
**上游基线：** `4a7341a93d944d6efe153b71da4a1adb9c2b578c`  
**当前提交：** `d5098bcea85c2c44d09f03a01742878cc26f4227`

## 一、执行摘要

IntentFlow V0.1 已在 GitHub 官方 Spec Kit 代码库基础上完成开发，没有另起一套平行的 Web 平台。项目通过 Spec Kit 的 Extension、Preset 和官方 Trae 集成能力，引入了从现场证据到工程意图、代码变更验证和现场结果复盘的闭环工作流。

本阶段已完成五个 IntentFlow 命令、确定性验证引擎、可追溯工件体系、Trae Skill 集成、校园活动报名演示、自动化测试和 Windows 一键启动脚本。专项测试与演示测试共 12 项，当前全部通过。正常变更能够得到 `PASS`，越过受保护范围的变更即使业务测试通过也会被确定性判定为 `REJECT`。

项目当前具备 V0.1 本地开发和演示条件。需要明确的是：IntentFlow Extension/Preset 尚未发布到公共 Catalog；官方完整测试集仍有由 Windows 符号链接权限、Shell 差异和离线环境造成的既有失败；WorkBuddy 集成不在 V0.1 范围内。

## 二、项目目标与定位

IntentFlow 的目标不是替代 Spec Kit，而是在其 Spec-Driven Development 流程外增加两层控制能力：

1. **FDE（Forward Deployed Engineering）层**：记录现场事实、决定为什么要变更，并在实施后判断现场结果是否真正改善。
2. **IDE（Intent-Driven Engineering）层**：将本次工程变更的允许范围、保护范围、不变量和验收要求固化为机器可读的 Engineering Intent。
3. **SDD（Spec-Driven Development）层**：继续使用 Spec Kit 原有的 specification、plan、tasks、implement 和 converge 流程。

完整闭环为：

```text
Field Evidence
    → Field Case
    → Change Proposal
    → Specification
    → Engineering Intent
    → Plan
    → Tasks
    → Agent Implementation
    → Intent Verification
    → Runtime Evidence
    → Outcome Review
    → Next Change
```

## 三、总体设计

### 3.1 Extension

`extensions/intentflow` 是一个符合 Spec Kit Extension schema 1.0 的本地扩展，提供五个命令：

| 命令 | 作用 | 主要产物 |
| --- | --- | --- |
| `speckit.intentflow.field` | 将现场现象整理为正式案例 | `.intentflow/field-cases/FE-NNN/field-case.md` |
| `speckit.intentflow.propose` | 形成带门禁结论的变更提案 | `.intentflow/change-proposals/CP-NNN/change-proposal.md` |
| `speckit.intentflow.intent` | 创建机器可读的工程意图 | `specs/<feature>/intent.yaml` |
| `speckit.intentflow.verify` | 验证变更范围、测试和追溯关系 | `.intentflow/verifications/EI-NNN.md` |
| `speckit.intentflow.outcome` | 对比实现结果与现场结果 | `.intentflow/outcomes/EI-NNN.md` |

### 3.2 Preset

`presets/intentflow` 使用 Spec Kit 官方 `append` 组合策略，在原有 `spec-template`、`plan-template` 和 `tasks-template` 后附加 IntentFlow 追溯引用。Preset 不复制 Engineering Intent，也不替换 Spec Kit 核心模板。

### 3.3 确定性验证引擎

验证引擎位于 `extensions/intentflow/scripts/python/intentflow.py`，核心能力包括：

- 校验 FE、CP、EI 和 RE 标识符；
- 通过 `git diff --name-only <baseline>` 获取实际变更文件；
- 检查 `allowed_paths` 和 `protected_paths`；
- 拒绝越界路径和符号链接路径；
- 使用参数数组并通过 `shell=False` 执行验收命令；
- 检查 Field Case、Change Proposal、Specification 和 Tasks 的追溯关系；
- 输出 `PASS`、`PASS_WITH_WARNING` 或 `REJECT`；
- 将 Implementation Result 与 Field Outcome 分开判断；
- 发现新现场问题后生成下一份 Change Proposal。

这套验证不依赖语言模型主观判断。受保护路径被修改时，即使所有行为测试都通过，结果仍为 `REJECT`。

## 四、主要交付物

### 4.1 代码与配置

- `extensions/intentflow/extension.yml`
- `extensions/intentflow/commands/` 下的五个工作流命令
- `extensions/intentflow/scripts/python/intentflow.py`
- `presets/intentflow/preset.yml`
- `presets/intentflow/templates/` 下的三个追加模板

### 4.2 测试

- `tests/extensions/intentflow/test_intentflow_extension.py`
- Extension 和 Preset manifest 校验
- Extension/Preset 实际安装测试
- 官方 Trae 初始化及五个 Skill 生成测试
- Field、Proposal、Intent、Verify、Outcome 工件测试
- 正常通过和受保护范围拒绝测试

### 4.3 演示

`examples/intentflow-campus-activity` 提供校园活动报名演示，包含：

- 并发报名容量控制；
- 认证模块保护；
- FE-001、CP-001 和 EI-001；
- 正常实现验证报告；
- 受保护路径违规报告；
- RE-001 运行证据；
- Outcome Review；
- 由新现场问题生成的 CP-002。

### 4.4 一键启动

Windows 用户可双击根目录的 `start-intentflow.cmd`。启动器会：

1. 创建或复用 Python 虚拟环境；
2. 安装或复用本地 Spec Kit CLI；
3. 创建或复用 `Desktop\IntentFlowWorkspace`；
4. 初始化官方 Trae 集成；
5. 安装 IntentFlow Extension 和 Preset；
6. 验证五个 IntentFlow Trae Skill；
7. 自动识别国际版 Trae 或 Trae CN 并打开工作区。

启动器也支持自定义工作区和 Trae 路径：

```powershell
.\start-intentflow.cmd -ProjectPath "D:\projects\my-project"
.\start-intentflow.cmd -ProjectPath "D:\projects\my-project" -NoLaunch
.\start-intentflow.cmd -TraePath "C:\path\to\Trae.exe"
```

在当前主机上已识别并成功启动：

```text
C:\Users\Administrator\AppData\Local\Programs\Trae CN\Trae CN.exe
```

## 五、标准使用流程

在 Trae Agent 对话框中依次运行：

```text
/speckit-intentflow-field
/speckit-intentflow-propose
/speckit-specify
/speckit-intentflow-intent
/speckit-clarify                 可选
/speckit-plan
/speckit-tasks
/speckit-analyze                 可选
/speckit-implement
/speckit-converge                可选
/speckit-intentflow-verify
/speckit-intentflow-outcome
```

最小可用流程为：

```text
field → propose → specify → intent → plan → tasks
      → implement → verify → outcome
```

## 六、测试与验证结果

### 6.1 IntentFlow 专项测试

最近一次实际执行结果：

```text
12 passed in 2.44s
```

其中 IntentFlow 正式测试 8 项，校园活动业务测试 4 项。

### 6.2 正常变更验证

受控 Git 演示中，只修改允许范围内的：

```text
backend/enrollment/service.py
```

结果：

```text
Status: PASS
Allowed-scope exceptions: 0
Protected-scope violations: 0
Test return code: 0
Tests: 4 passed
Missing traceability artifacts: None
```

### 6.3 受保护路径验证

受控违规场景额外修改：

```text
backend/auth/service.py
```

虽然业务测试仍为 `4 passed`，但该文件属于保护范围，最终结果为：

```text
Status: REJECT
Finding: PROTECTED_SCOPE_VIOLATION
```

这证明验证结果由机器可读 Intent 和真实 Git 差异决定，而不是由测试是否通过单独决定。

### 6.4 现场结果验证

RE-001 记录：

```text
overbooking_count = 0
overbooking_rate = 0
```

Outcome Review 结论：

- Implementation Result：`PASS`
- Original Field Outcome：`PASS`
- 原超额报名问题已解决
- 新问题：满员后用户无法区分“活动已满”和普通报名失败
- 下一决策：`ADJUST → CP-002`

### 6.5 官方完整测试集

完整测试执行结果：

```text
7156 passed, 497 skipped, 71 failed
```

IntentFlow 的 8 个正式测试在完整测试集中全部通过。71 个失败均位于官方既有测试路径，主要由 Windows 符号链接权限 `WinError 1314`、PowerShell/Bash 差异及离线 Catalog 条件造成。修改前的基线测试已存在同类失败，没有发现由 IntentFlow 引入的核心回归。

## 七、上游兼容性与变更边界

IntentFlow 保留了官方 Git 历史，并将原远程命名为 `upstream`。当前相对 `upstream/main` 的差异为：

```text
36 files changed
1509 insertions(+)
456 deletions(-)
```

Spec Kit 核心路径 `src/`、`templates/`、`scripts/` 和 `integrations/` 没有修改。现有修改集中在：

- 根 README；
- IntentFlow Extension；
- IntentFlow Preset；
- IntentFlow 测试；
- IntentFlow 演示；
- 根目录 Windows 启动器。

原 MIT License 未修改。

## 八、当前限制

1. Extension 和 Preset 目前通过官方 `--dev` 机制进行本地安装，尚未发布至公共 Catalog。
2. 全新机器首次创建虚拟环境时，需要网络连接以安装 Spec Kit 的 Python 依赖；已经安装完成的环境可以离线复用。
3. Trae 的真实代码实施质量仍取决于具体模型、上下文和任务描述；IntentFlow V0.1 负责约束、验证和追溯，不保证 Agent 自动生成的每次实现都正确。
4. V0.1 未定义 WorkBuddy API 或适配器。
5. Outcome 的数值目标解析目前面向简单表达式，例如 `metric == number`；复杂指标和统计口径需要后续扩展。

## 九、后续建议

### P0：产品化准备

- 为 Extension/Preset 增加版本升级与迁移策略；
- 构建可发布安装包并接入 Catalog；
- 在独立 Windows、macOS 和 Linux 环境执行发布级测试；
- 为一键启动器增加 Python 版本预检和依赖下载提示。

### P1：验证能力增强

- 支持更丰富的指标表达式、时间窗口和阈值比较；
- 增加 JSON Schema 对 `intent.yaml` 的严格校验；
- 增加测试覆盖率、安全扫描和构建产物作为 acceptance evidence；
- 支持多仓库和多服务变更范围。

### P2：现场闭环与协作

- 设计 WorkBuddy 适配接口；
- 接入真实监控、日志、工单或用户反馈作为 Runtime Evidence；
- 增加 Field Case、Change Proposal 和 Outcome 的可视化索引；
- 建立审批、签名和审计导出机制。

## 十、结论

IntentFlow V0.1 已完成从概念到可运行原型的主要建设目标。它成功复用了 GitHub Spec Kit 的核心工作流和 Trae 集成机制，并以独立 Extension、Preset 和确定性验证引擎的形式补齐了“为什么变更、允许如何变更、如何验证变更、现场是否改善”的闭环。

现有版本适合用于内部演示、受控试点和后续产品验证。专项功能和演示已经通过实际测试；进入公开发布或生产使用前，建议优先完成跨平台发布测试、公共安装分发、复杂指标验证和真实运行证据接入。

---

## 附录：主要提交

```text
3cfba56f feat: add IntentFlow FDE and IDE workflow
6216c32c feat: add one-click IntentFlow launcher
d5098bce fix: detect Trae CN in launcher
```

## 附录：关键路径

```text
extensions/intentflow/
presets/intentflow/
tests/extensions/intentflow/
examples/intentflow-campus-activity/
start-intentflow.cmd
start-intentflow.ps1
```
