# 4.0 / V3.4 界面对齐执行结果

执行日期：2026-12-11（Asia/Shanghai）。应用源码候选固定为 `6fbe5aa63573bdd509be704c392d2535c5442f5d`，版本 4.0.0，默认端口 8879。
目标原始基线：`9974919496b7f58e9e5c9026d1d8e2ab2e0c5e1c`。
来源固定为 `babc70cc13f3266c20b2df09a406609c85f57e35`（3.4.0）。开发分支 `feat/v40-v34-ui-parity`，未推送。

## 材料完整性

| 内置案例 | 资源数 | 原始不匹配 | 实际修复 |
| --- | --- | --- | --- |
| property-management | 45 | 17 | 17 项仅 CRLF 转 LF |
| campus-enrollment | 44 | 0 | 0 |

17 项为物业 `case-materials/catalog.json` 和 `round-03`、`round-04` 各 8 个 Markdown 材料。
正文、JSON 语义、末尾换行、清单声明和引文行号均未改写；对应 HEAD blob 本来已正确，故不制造正文 diff。
原有 `.gitattributes` 的 `text=auto eol=lf` 正确，未更改。
原始字节、实际/清单/HEAD blob SHA、CRLF 数量和完整路径见 `tmp/v40-v34-parity/material-before.json`，修复清单见 `material-fix.txt`。

新增 `scripts/check_case_materials.py` 默认只读。显式 `--fix-line-endings` 仅接受 CRLF 转 LF 后精确匹配原清单的资源；全体预检并在副本运行 `read_directory` 后才写入。
正文变化、缺文件、BOM 或正文与换行同时变化都拒绝且不写任何待修文件。目录/ZIP 加载器保持原始字节严格校验，不自动修复上传资料或冻结记录。
新测试首次 2 failed / 5 passed；工具实现与修复后阶段专项 38 passed。从 `cb412fda` 独立干净 clone 检查也通过，见 `material-clean.txt`。
真实独立后端创建物业、校园项目各一个，均返回八阶段。

## 三项移植与 4.0 保留范围

| 改进 | 来源文件与表现 | 目标接线与保留 |
| --- | --- | --- |
| 材料阅读 | MarkdownText、MarkdownContent、MaterialDocument、markdown.ts、detail-reading.css、NaturalData 的阅读 DOM | App、StageReviewDialog、EngineeringWorkspace、TeachingCasePanel；共享面板覆盖物业与校园；历史与冻结 Evidence 同样接入。保留 naturalData.ts 的 4.0 语义、LearningWorkspace 与时间线的规范化原文/行号协议 |
| 已有项目 AI | AISettings.vue、LearningGuide.vue 与 workspace-experience.css 中共同布局 | 新增 GET/PUT/test API；App 项目与新建草稿接线；ProjectCreateDialog 保留校园、案例包和仓库字段。智谱/硅基流动按来源，自定义远程地址为额外字段 |
| 项目选择与阶段入口 | App 相关函数/模板、WorkspaceCoreVisual、workspace-experience.css、practiceCases、PracticeCaseShowcase 的物业背景 | 同名 ID、created_at 摘要、欢迎区、轨道、视差、AI 卡片及指南导航；保留校园完整四轮入口、M/Q、物业 A/B/C、前置条件、已有草稿、人工确认、事件、冻结、时间线和独立排障 |

主文件按语义区域修改，未整文件替换 App.vue/main.py/providers.py/业务流程组件。样式加载顺序为 review-reading → workspace-experience → detail-reading。

## AI 连接与凭据

- 删除本地模型示例、免密元数据和应用连接成功路径。拒绝 localhost、localhost.、127/8、::1 和映射回环地址；本机工作台、FastAPI 和测试传输替身照常运行。
- 启用/测试都需至少 8 字符的 API Key，或合法复用同项目、同服务商、同规范化远程地址的已有密钥。更改地址或服务商要求新密钥。
- 暂停保留合法配置与原引用；旧本地配置可读取和暂停，不能继续测试/启用。改配：打开“AI 接口”，选择远程服务商或填写远程 HTTP/HTTPS 地址，重新填写 API Key，测试后保存。
- 配置响应不返回密钥、引用或文件路径；请求验证失败也不回显原始请求体。测试输入不保存，不产生教学成果；保存本身不调用模型。提交失败只清理本次新凭据。
- 弹窗请求代次与捕获的项目 ID 防止异步响应串项目，关闭清空本次输入；未写浏览器持久存储。

## 双版本视觉与行为

来源在 `tmp/v40-v34-parity/reference` 独立 clone，detached HEAD、独立 venv/npm 构建；原目录只读。
启动器独立数据端口 18940/18941，真实 health 分别为 3.4.0 / 4.0.0。
同一 Chromium、zh-CN、Asia/Shanghai、DPR=1，四视口 1440×1000、1280×800、768×1024、390×844。
静态图两端相同禁用过渡并使用 `--disable-lcd-text` 消除不同合成层的 LCD 彩边；阈值始终为 0.1 / 0.001，未提高。
来源审阅面板的完整溢出元素截图会拍到弹窗下方不同业务页面，故逐个比较可见标题、展开资料和收起资料，未遮罩或隐藏共同内容。

逐项截图、差异图、计算样式和尺寸见 [对照矩阵](v40-v34-ui-parity-matrix.md)，所有输出保存在 `tmp/v40-v34-parity/`。
覆盖欢迎/最近项目、同名搜索与空态、折叠、AI 新建/已有/读取中/测试中/保存中/保存密钥/暂停/服务商切换/连接成功失败、Markdown 表格/代码与 JSON、审阅/AI 关闭及启用卡片/草稿/完成/冻结回看、指南、移动和低动态。正常动画、指针交互及低动态静止另有双端用例。

**明确差异：来源“已完成成果”区域白底配浅色字，可读性失败。依据方案任务 0 不复制来源失败，目标保留深色可读背景；四视口均保存 reference/candidate/diff，不标为完全一致。**
正常允许差异仍为 4.0 专有业务内容、自定义远程地址字段、版本号。

## 本次最终验证

| 单独检查 | 本次结果 | 日志 |
| --- | --- | --- |
| 材料 --check | 89 个资源严格通过 | full-material.txt |
| pip check | No broken requirements found | pip-check.txt |
| Python 全量 tests/v02 v10 v20 v34 v35 v36 v40 | 448 passed，退出 0 | full-backend.txt |
| 前端 Vitest | 71 passed，退出 0 | full-unit.txt |
| 前端生产构建 | 退出 0；保留 >500 kB 分块警告 | full-build.txt |
| 默认浏览器 | 54 项最终通过覆盖；7 个专用环境项在下行补跑 | full-browser.txt |
| 方案专用浏览器 | 7 passed，退出 0 | full-decision-browser.txt |
| 双版本四视口与动态 | 5 passed；上述来源缺陷单列，退出 0 | matrix-report.json |
| 历史数据库副本 | 12 项目读取成功，health 4.0.0；禁止迁移和路径修复，原 DB 前后 SHA 一致 | historical-copy/read-result.json |

物业与校园 Q 均在浏览器完成同一项目四轮 32 阶段；校园 M/Q、物业 A/B/C、固定提交验证、两条事件与冻结由后端全量覆盖。
独立排障首答、主动分级求助、修订、固定提交复验、跨项目/案例隔离、结构化引文、时间线原文原答和 10 类合成兼容副本纳入本次回归。
默认浏览器首次整批为 51 passed / 3 个旧界面断言失败 / 7 skipped；按来源语义更新断言后，受影响两文件 20 passed。随后两独立数据分片为 41 passed + 7 skipped、12 passed + 1 运行指标同步等待失败；运行记录实际已保存，修正测试等待真实 replay 响应与加载结束后，整条物业四轮重新运行 1 passed。合并覆盖最终 54 项全部通过；各批次原始退出码、失败截图与同步诊断均保留，不把失败批次写成整批成功。应用实现始终与 6fbe5aa6 相同；后续提交仅修改测试。

来源白底浅字还通过真实源版项目的创建、手工审阅确认和页面查看复现（未使用请求拦截），见 source-completed-live.json/png。

模型调用通过明确的 MockTransport/浏览器拦截构造；未使用真实 API Key，不把替身成功解释为真实上游可用。真实课堂学习效果不在本次软件验收范围。

## 独立审查

一次只读独立审查发现三项 Important，已逐项先复现失败再修复：验证错误回显密钥、MouseEvent 导致新修订误走手工模式、历史阅读漏接线。
修复后的后端专项 29 passed，相关浏览器专项 5 passed；全量结果见上表。另对齐端点末尾路径规则并增加旧本地改配提示。

## 本地提交

所有提交使用 `xlace666 <16017944+xlace666@user.noreply.gitee.com>`，附 `Assisted-by: Codex (autonomous)`。仅提交任务文件，无推送、重写历史或迁移真实课堂库。

| SHA | 最小功能 |
| --- | --- |
| cb412fda | fix(materials): 增加内置材料字节检查与显式换行修复 |
| fce924f7 | feat(reading): 移植 V3.4 材料阅读组件并保留引文原文 |
| 701b590a | feat(ai): 支持已有项目配置并移除本地免密模型连接 |
| cdb8bbdf | feat(ai-ui): 移植项目 AI 设置弹窗与指南入口 |
| 4c61b6f9 | feat(workspace): 移植项目选择与阶段入口并保留双案例流程 |
| 1572b93a | fix(ai): 防止请求验证错误回显接口密钥 |
| 93802705 | fix(ai-ui): 保持已完成阶段新修订的 AI 生成模式 |
| 4813609d | fix(reading): 补齐历史材料和冻结证据的阅读接线 |
| 7ff17b64 | fix(ai-ui): 对齐远程地址规范化并提示旧本地配置改配 |
| 1da94f4a | fix(reading): 对齐资料份数与历史阅读区域尺寸 |
| 6fbe5aa6 | test(ui): 增加固定来源的四视口视觉与交互对照 |
| bf91e29e | test(ui): 按来源资料结构和工作台文案更新回归定位 |
| f06b3244 | test(property): 等待真实运行响应和界面刷新后核对指标 |
| 47eb8237 | test(ui): 补齐公共区域坐标与四视口正常动效验证 |
| 6b7369d7 | test(ai-ui): 覆盖加载保存及启用卡片的双版本状态 |

原有 README.zh-CN.md 删除与未跟踪方案保持原状。执行记录、截图与隔离数据保留用于复查；仅关闭本次启动的对照和专用实例。
