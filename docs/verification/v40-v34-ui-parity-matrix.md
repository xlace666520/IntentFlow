# V3.4 / 4.0 公共区域对照索引

来源：`babc70cc13f3266c20b2df09a406609c85f57e35`。候选：本分支视觉验收提交（具体 SHA 见结果报告）。
同机 Chromium，zh-CN，Asia/Shanghai，DPR=1；两端均使用 `--disable-lcd-text`，避免不同合成层造成 LCD 字体彩边。静态 reduced-motion；正常动画另有双端运行用例。
视觉阈值固定 threshold=0.1 / maxDiffPixelRatio=0.001；比较 DOM 计算样式及位置/宽高（共同区域误差上限 1 CSS px），完整坐标记录于 measurements.json。
每行目录中保留 `场景-reference.png`、`场景-candidate.png`、`场景-diff.png`。差异图红色表示原始字节像素差异，实际通过判定使用 Playwright 既定阈值。
合成确定性数据仅用于界面对照，不代表真实持久化或真实模型效果。真实后端专项与四轮路线见结果报告。

| 场景 | 视口 | 视觉结果 | 行为 | 产物目录 |
| --- | --- | --- | --- | --- |
| R01-welcome | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R01-recent | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R03-brand | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R03-collapsed | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R02-options | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R02-empty | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R04-reading-settings | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R04-ai-new | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R05-ai-key | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R05-test-pending | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R05-ai-error | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R05-provider-switch | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R09-guide | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R08-stage-ai | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R08-stage-ai-enabled | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R04-existing-no-key | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R04-saving-settings | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R04-existing-saved-key | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R05-test-success | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R04-paused | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R06-material | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R06-json | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R07-review-heading | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R07-review-open-material | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R07-review-closed-material | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R08-draft-primary | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R08-completed-result | 1280×800 | 来源缺陷，保留目标深色，不判完全一致 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R07-history-material | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R07-frozen-evidence | 1280×800 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1280x800` |
| R01-welcome | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R01-recent | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R03-brand | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R03-collapsed | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R02-options | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R02-empty | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R04-reading-settings | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R04-ai-new | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R05-ai-key | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R05-test-pending | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R05-ai-error | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R05-provider-switch | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R09-guide | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R08-stage-ai | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R08-stage-ai-enabled | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R04-existing-no-key | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R04-saving-settings | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R04-existing-saved-key | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R05-test-success | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R04-paused | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R06-material | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R06-json | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R07-review-heading | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R07-review-open-material | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R07-review-closed-material | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R08-draft-primary | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R08-completed-result | 1440×1000 | 来源缺陷，保留目标深色，不判完全一致 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R07-history-material | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R07-frozen-evidence | 1440×1000 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-1440x1000` |
| R01-welcome | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R01-recent | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R03-brand | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R02-options | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R02-empty | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R04-reading-settings | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R04-ai-new | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R05-ai-key | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R05-test-pending | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R05-ai-error | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R05-provider-switch | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R09-guide | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R08-stage-ai | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R08-stage-ai-enabled | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R04-existing-no-key | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R04-saving-settings | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R04-existing-saved-key | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R05-test-success | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R04-paused | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R06-material | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R06-json | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R07-review-heading | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R07-review-open-material | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R07-review-closed-material | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R08-draft-primary | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R08-completed-result | 390×844 | 来源缺陷，保留目标深色，不判完全一致 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R07-history-material | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R07-frozen-evidence | 390×844 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-390x844` |
| R01-welcome | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R01-recent | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R03-brand | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R03-collapsed | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R02-options | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R02-empty | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R04-reading-settings | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R04-ai-new | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R05-ai-key | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R05-test-pending | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R05-ai-error | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R05-provider-switch | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R09-guide | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R08-stage-ai | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R08-stage-ai-enabled | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R04-existing-no-key | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R04-saving-settings | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R04-existing-saved-key | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R05-test-success | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R04-paused | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R06-material | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R06-json | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R07-review-heading | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R07-review-open-material | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R07-review-closed-material | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R08-draft-primary | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R08-completed-result | 768×1024 | 来源缺陷，保留目标深色，不判完全一致 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R07-history-material | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |
| R07-frozen-evidence | 768×1024 | 通过既定阈值 | 用例断言通过 | `tmp/v40-v34-parity/matrix-results/v34-parity-V3-4-公共区域-768x1024` |

共 115 组截图，其中 4 组记录来源已完成成果的白底浅字缺陷；其余共同区域执行像素对照。
来源缺陷处理依据方案任务 0：不能把来源自身失败带入 4.0。截图完整保留；这是一项明确差异，不能据此声称所有状态完全一致。
方案三类正常允许差异仍为 4.0 专有业务内容、自定义远程地址字段、版本号；来源可读性缺陷另外单列。
未执行真实模型上游连接、真实课堂数据库迁移或学生仓库写入。
