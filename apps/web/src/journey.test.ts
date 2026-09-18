import {describe,it,expect} from 'vitest'
import {stages,areas,stageForArea} from './journey'
describe('统一 V2 项目流程',()=>{
 it('仅有八个功能阶段，没有版本切换',()=>{
  expect(Object.keys(stages)).toHaveLength(8)
  expect(Object.values(stages).join(' ')).not.toMatch(/V1|V2/)
 })
 it('所有新增能力都归属已有项目阶段',()=>{
  expect(stageForArea('rules')).toBe('specification')
  expect(stageForArea('prototype')).toBe('specification')
  expect(stageForArea('negotiate')).toBe('specification')
  expect(stageForArea('architecture')).toBe('engineering-intent')
  expect(stageForArea('verify')).toBe('verification')
  expect(stageForArea('outcome')).toBe('runtime-outcome')
  expect(stageForArea('change')).toBe('software-change')
  expect(Object.values(areas).flat()).toContain('training')
 })
})
