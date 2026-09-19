# IntentFlow V3 稳定化验收记录

记录日期：2026-09-19

验证基线：`05c8beed3679983ac225d7f34dd8b79fb1a1faeb`

分支：`feat/intentflow-v1.0`

## 1. 版本口径

| 名称 | 当前值 | 说明 |
|---|---|---|
| IntentFlow 产品代际 | V3 | 当前教学与工程工作台 |
| IntentFlow 应用构建版本 | `3.0.0` | API、前端包与启动器使用的应用版本 |
| IntentFlow 工作流 | 八阶段 | 项目内流程结构，不是独立软件包版本 |
| Specify CLI 软件包 | `1.0.5.dev0` | 仓库保留的上游软件包版本，与 IntentFlow V3 分别维护 |

分支名 `feat/intentflow-v1.0` 不决定产品版本。历史 V1/V2 文档和根目录 `CHANGELOG.md` 保留各自的历史或上游语义。

## 2. 隔离环境

本轮所有可写验证均使用系统临时目录：

`C:\Users\13567\AppData\Local\Temp\intentflow-0g-20260919-05c8beed`

其中分别隔离应用数据、数据库、临时仓库、Python 缓存、pytest 临时目录、Node 缓存、生产构建、Playwright 结果、Playwright 报告、日志和启动器测试环境。浏览器回归使用回环端口 `18771`（API）和 `18772`（生产构建预览）；`18773` 用于启动器空闲端口检查。没有访问外部模型或网络服务，没有安装或升级依赖，也没有在真实数据库上执行迁移。

真实 `.intentflow-data` 在验证前后均为 621 个文件。按“相对路径、文件长度、文件 SHA-256”生成的清单摘要前后均为：

`90EAB7546CDD8F286685F38D595A67CD43C39F9969B9CAE38424CFC0B9A0F960`

## 3. 静态检查

| 检查 | 实际入口 | 结果 |
|---|---|---|
| Python 语法 | 使用 `ast.parse` 遍历仓库 Python 文件 | 387 个文件通过 |
| PowerShell 语法 | PowerShell parser 解析 `*.ps1` | 通过 |
| JSON | 严格解析仓库 JSON 文件 | 45 个通过；`.devcontainer/devcontainer.json` 是合法 JSONC，未按严格 JSON 计入 |
| TypeScript | `apps/web/node_modules/.bin/vue-tsc.cmd --noEmit` | 退出码 0 |
| Git 空白错误 | `git diff --check` | 退出码 0 |
| 冲突与调试内容 | 扫描冲突标记、`debugger`、`pdb.set_trace`、`breakpoint`、`console.log` | 未发现 |

## 4. 后端与数据库验证

### 4.1 完整仓库 pytest

在禁用项目 pytest 缓存、将 Python 缓存和 pytest 临时目录定向到本轮临时目录后运行完整测试收集。pytest 发现 1660 个测试项，但产生 70 个收集错误，退出码非零。错误来自当前 Python 环境缺少已在 `pyproject.toml` 声明的 `typer`，且仓库内 `src/specify_cli` 未安装到当前环境。

这 1660 项不能记为通过；70 个收集错误也不代表 IntentFlow 业务断言失败。本轮没有安装依赖或重建环境，完整上游 Specify CLI 测试记为“受环境限制、未验证”。

### 4.2 IntentFlow 隔离测试

实际入口：

```powershell
.\.venv\Scripts\python.exe -m pytest tests\v10\test_v10_workflow.py tests\v20 tests\v02\test_workbench.py --confcutdir=tests\v20 -p no:cacheprovider
```

运行时设置了临时 `INTENTFLOW_DATA_DIR`、`PYTHONPYCACHEPREFIX` 和 pytest `--basetemp`。最终结果为 66 项通过、0 项失败、0 项跳过，退出码 0；另有 2 条 TestClient/anyio 弃用警告。

覆盖范围包括空库初始化、合成旧库迁移、重复迁移、备份和事务失败、并发版本冲突、旧证据失效、失效仓库路径、API 错误映射、四轮教学计划与真实状态边界、执行适配、Spec Kit 文件边界、物业接口和学习记录隔离。

### 4.3 迁移验证脚本

`python -m scripts.validate_v2_migration` 在人工生成的旧库上运行。验证脚本仅对新建的一次性数据库副本显式允许迁移，源库保持只读并在结束后复核。结果：

```json
{
  "status": "PASS",
  "source_unchanged": true,
  "preserved_rows": {"projects": 1}
}
```

直接以文件路径运行脚本时，当前环境不能解析项目包，因此正式入口采用模块方式；这不影响副本迁移和源库保护结论。

## 5. 前端验证

| 验证 | 实际入口 | 结果 |
|---|---|---|
| Vitest | `npm test` | 7 个文件、23 项通过，退出码 0 |
| 类型检查 | `node_modules/.bin/vue-tsc.cmd --noEmit` | 退出码 0 |
| 生产构建 | `node_modules/.bin/vite.cmd build --outDir <0G临时目录>/build --emptyOutDir` | 通过，退出码 0 |

生产构建仍报告约 1.19 MB JavaScript chunk 的体积警告。它不阻断当前功能，但应在后续性能优化中处理；本轮没有为消除警告而重构或引入依赖。

## 6. 教学案例验证

物业示例原始目录测试共 14 项：12 项通过，2 项失败。失败项为：

- `test_assigned_contact_visible`
- `test_processing_uses_updated_time`

这两项是修改前实现刻意保留的教学红灯，要求学生补充 `contact_time` 后再验证，不是尚未解决的产品回归。参考修改后的完整 API 和浏览器流程已在隔离环境中验证通过。不得将修改前的 2 项失败描述为测试通过。

## 7. 浏览器回归

Playwright 使用临时生产构建、临时应用数据和本地模拟 API，截图、trace、HTML 报告和测试结果均写入0G临时目录。结果为 12 项通过、0 项失败、0 项跳过，退出码 0，耗时约 5.4 分钟。

实际覆盖：

- 首页入口和项目创建/选择；
- Manual 八阶段关键路径；
- 智能辅助的本地模拟流程；
- Benchmark 模式；
- 工程工作区完整闭环、规则候选与过期预览；
- 草稿刷新、阶段切换和状态恢复；
- 错误提示、重试和移动端横向溢出；
- 物业完整案例和 11 步角色带练；
- 自建项目学习支架和学习记录隔离；
- 预约与库存教学流程。

浏览器自动化没有调用真实模型，因此不能证明真实模型、账号、密钥或外部网络可用。

## 8. 启动器与副作用验证

- 对真实项目执行 `start-intentflow.ps1 -CheckOnly` 时，启动器因项目内构建过期而安全拒绝；没有自动构建、安装依赖、迁移数据库或写入应用数据。
- 在临时健康环境中，端口 `18772` 被本轮预览占用时，启动器识别占用但没有停止进程，退出码 0。
- 在临时健康环境中，端口 `18773` 空闲时检查通过。
- 两次临时检查均未创建请求的数据目录或默认 `.intentflow-data`。
- 高副作用行为只验证参数解析和隔离环境行为；没有对真实 `.venv`、真实数据库或真实仓库执行修复。

## 9. Git 与产物审计

稳定化提交链连续：

| 批次 | 提交 | 范围 |
|---|---|---|
| 0A | `6b0ad33572f68b1c29578569ca4b44e0acced437` | 稳定化前 WIP 安全检查点 |
| 0C | `eed83402ac2703c9f3369e013fe098990545030a` | API、数据库模型、服务与基础测试，共 4 个文件 |
| 0D | `893fd1f75b11dddcb1097478cd4af6b682608dc6` | 执行适配、Spec Kit、启动器、README 与安全测试，共 5 个文件 |
| 0E | `afd7039cdad912eb4f402fb353b6ea4e5f71fda8` | 首页、工作流与工程工作区 E2E，共 4 个文件 |
| 0F | `05c8beed3679983ac225d7f34dd8b79fb1a1faeb` | 物业、学习记录及其测试，共 8 个文件 |

`pre-stabilization-wip` 解引用后仍指向0A提交。已审计各阶段提交的文件清单和增删统计；除0A按批准纳入的院系 Logo 二进制资源外，没有提交日志、缓存、数据库、测试报告、截图、构建产物或临时仓库。敏感模式扫描发现 `tests/v10/test_v10_workflow.py` 含一个专用于验证“密钥不得进入 API 响应或正式数据”的合成测试令牌；结合测试上下文复核后未发现需要报告的真实密钥或账号信息。

本轮结束时，项目目录未产生新的 `.pyc`、`__pycache__`、pytest/Vitest/Playwright结果、日志、数据库或生产构建。端口 `18771`、`18772`、`18773` 均已释放，本轮创建的 API 和预览进程均已停止。

## 10. 已知限制与0H准入判断

当前功能稳定化证据满足 IntentFlow 自身的静态检查、隔离后端测试、前端测试、生产构建、关键浏览器流程、数据库副本迁移和启动器安全检查要求。但仍有两项需要在0H前由用户明确决定：

1. 是否接受“当前环境未完整安装 Specify CLI 测试依赖，完整仓库 pytest 在收集阶段受限”作为已记录的环境限制。若不接受，需要另行批准依赖环境准备后重新验证；0G不能自行安装依赖。
2. 原有12项受保护排除内容是否继续留在工作区、另行处理，或在0H前采用其他明确方案。它们没有混入0G差异，但会使工作区在创建正式基线时仍然非干净。

在这两项决定完成前，不应把0H或 `pre-ui-upgrade` 视为已获批准。本记录本身不创建提交或标签，也不授权进入界面升级阶段。
