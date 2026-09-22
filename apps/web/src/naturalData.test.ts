import {describe,it,expect} from 'vitest'
import {naturalEntries,naturalLabel,naturalScalar,visibleField} from './naturalData'

describe('自然语言数据显示',()=>{
 it('隐藏内部编号与提交散列',()=>{
  expect(visibleField('baseline_id')).toBe(false)
  expect(visibleField('final_commit')).toBe(false)
  expect(naturalEntries({id:'x',title:'结果',status:'PASS'})).toEqual([['title','结果'],['status','PASS']])
 })
 it('把字段与状态转换为中文',()=>{
  expect(naturalLabel('problem_statement')).toBe('问题陈述')
  expect(naturalLabel('supporting_evidence')).toBe('支持证据')
  expect(naturalScalar('OBSERVE')).toBe('继续观察')
  expect(naturalScalar(true)).toBe('是')
 })
})
