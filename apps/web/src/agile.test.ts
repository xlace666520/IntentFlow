import {describe,it,expect} from 'vitest'
import {iterationGoals,iterationTitle,requiredIterations} from './agile'

describe('敏捷迭代计划',()=>{
 it('固定包含四轮基础迭代',()=>{
  expect(requiredIterations.map(item=>item.title)).toEqual([
   '最小可用原型','前向部署与用户访谈','从数据中获取需求','运行与维护',
  ])
  expect(iterationGoals(2)).toHaveLength(4)
 })
 it('允许自定义项目扩展并修改目标',()=>{
  expect(iterationGoals(6,['自定义目标'])).toHaveLength(6)
  expect(iterationGoals(6,['自定义目标'])[0]).toBe('自定义目标')
  expect(iterationTitle(4)).toBe('持续改进 5')
 })
})
