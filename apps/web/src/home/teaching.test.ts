import { describe, expect, it } from 'vitest'
import { requiredIterations } from '../agile'
import { stages as workflowStages } from '../journey'
import { rounds, stages } from './teaching'

describe('首页教学路线', () => {
  it('按工作台的正式顺序展示八个阶段', () => {
    expect(stages.map(({ id, title }) => [id, title])).toEqual(Object.entries(workflowStages))
    expect(stages.map(({ title }) => title)).toEqual([
      '项目理解', '问题与证据', '需求与原型', '工程设计',
      '代码变更', '验证与复验', '运行评估', '过程复盘',
    ])
  })

  it('按课程原有四轮顺序展示首页的简称', () => {
    expect(rounds.map(({ id }) => id)).toEqual(requiredIterations.map(({ number }) => `round-${number}`))
    expect(rounds.map(({ title }) => title)).toEqual(['原型交付', '试用访谈', '数据分析', '运行维护'])
  })

  it('每个可操作对象都提供学生可以阅读的说明', () => {
    const items = [...rounds, ...stages]
    expect(new Set(items.map(({ id }) => id)).size).toBe(12)
    for (const { summary, input, task, output } of items) {
      expect([summary, input, task, output].every(text => text.trim().length > 0)).toBe(true)
    }
  })
})
