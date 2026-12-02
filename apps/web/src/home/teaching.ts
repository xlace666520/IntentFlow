import { requiredIterations } from '../agile'
import { stages as workflowStages } from '../journey'

export interface TeachingItem {
  readonly id: string
  readonly title: string
  readonly summary: string
  readonly input: string
  readonly task: string
  readonly output: string
}

type TeachingDetails = Omit<TeachingItem, 'id' | 'title'>

const roundDetails = [
  {
    title: '原型交付',
    summary: '先跑通最重要的业务，交付一个能演示、能验证的版本。',
    input: '业务背景和最初的需求',
    task: '选出核心流程，做成可运行原型',
    output: '可演示的首版和验收记录',
  },
  {
    title: '试用访谈',
    summary: '请目标用户试用原型，听他们说哪些步骤不顺。',
    input: '上轮原型和试用反馈',
    task: '访谈用户，找出最值得改的地方',
    output: '访谈记录和有优先级的改进需求',
  },
  {
    title: '数据分析',
    summary: '从业务数据和运行记录里找规律，为下一次修改提供依据。',
    input: '业务记录、指标或异常样本',
    task: '检查数据质量，找出支持需求的证据',
    output: '数据分析结论与验证目标',
  },
  {
    title: '运行维护',
    summary: '软件上线后仍会遇到新需求、故障和旧数据，继续修订并验证。',
    input: '现有版本和新增维护问题',
    task: '处理变更，检查原有功能和旧数据',
    output: '维护版本和回归检查记录',
  },
] as const

const stageDetails: Record<string, TeachingDetails> = {
  'project-context': {
    summary: '先弄清谁在用软件、他们怎样做事，以及本轮要解决什么。',
    input: '项目说明、已有材料或代码仓库',
    task: '整理主要用户、业务流程和本轮范围',
    output: '经过核对的项目说明',
  },
  'problem-evidence': {
    summary: '把听到的抱怨和看到的事实分开，找出确实存在的问题。',
    input: '项目说明、访谈、日志或数据',
    task: '找出受影响的用户、事实与待验证的原因',
    output: '有证据支持的问题描述',
  },
  specification: {
    summary: '写清软件应该怎么做，再用原型试走一遍用户流程。',
    input: '已确认的问题和支持证据',
    task: '写需求和验收条件，按角色体验原型',
    output: '需求规格、原型反馈和验收标准',
  },
  'engineering-intent': {
    summary: '在开始写代码前，确定改哪里、保护什么、怎样验收。',
    input: '需求规格和已有仓库',
    task: '对应模块、修改范围和测试方法',
    output: '清楚的修改与验收约定',
  },
  'software-change': {
    summary: '把约定变成代码，留下可以对照查看的修改前后版本。',
    input: '工程设计、原始提交和代码仓库',
    task: '实现并提交代码，登记最终版本',
    output: '最终提交与可复核的代码差异',
  },
  verification: {
    summary: '运行检查和测试。需要修复时，再验证修复后的版本。',
    input: '最终提交、版本差异和验收标准',
    task: '检查修改范围、原有行为、约束和新需求',
    output: '逐项验证结果及复验记录',
  },
  'runtime-outcome': {
    summary: '运行改过的软件，对照修改前后，看看实际问题解决了多少。',
    input: '验证结果与修改前后的观察记录',
    task: '比较结果，记录证据能支持到哪一步',
    output: '有运行依据的评估结论',
  },
  'next-change': {
    summary: '回顾从问题到结果的整条线索，找出下一轮最值得做的事。',
    input: '正式评估与本轮过程记录',
    task: '回看关键判断、证据和未解决的问题',
    output: '复盘总结和下一轮改进计划',
  },
}

export const rounds: readonly TeachingItem[] = requiredIterations.map(({ number }, index) => ({
  id: `round-${number}`, ...roundDetails[index],
}))

export const stages: readonly TeachingItem[] = Object.entries(workflowStages).map(([id, title]) => ({
  id, title, ...stageDetails[id],
}))