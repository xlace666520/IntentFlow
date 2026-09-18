import {describe,it,expect} from 'vitest'
import {formatClock,formatDateTime} from './presentation'
import {learningTasks} from './learning'
describe('面向学生的时间与流程',()=>{
 it('用时钟区分当日、次日和历史跨日数据',()=>{
  expect(formatClock(540)).toBe('09:00')
  expect(formatClock(1440)).toBe('次日 00:00')
  expect(formatClock(2945)).toBe('第 3 天 01:05')
  expect(formatClock(NaN)).toBe('未设置')
 })
 it('UTC记录转换为北京时间并正确跨日',()=>{
  expect(formatDateTime('2026-09-08T17:05:59+00:00')).toBe('2026年09月09日 01:05')
  expect(formatDateTime('2026-09-09T01:05:59+08:00')).toBe('2026年09月09日 01:05')
  expect(formatDateTime()).toBe('未记录时间')
  expect(formatDateTime('bad')).toBe('时间格式有误')
 })
 it('旧原型和旧观察不能完成新需求的任务',()=>{
  const state={baseline_id:'new',baseline:{code_commit:'new-code'},objects:[{kind:'RULE'}]}
  const drafts=[{kind:'PROTOTYPE',baseline_id:'old',content:{events:[{}]}},{kind:'OUTCOME',baseline_id:'new',content:{code_commit:'old-code',baseline_supported_at_confirmation:true}}]
  const tasks=learningTasks(state,drafts,{baseline_supported:false,runs:[{}]},{test_mapping_gaps:['rule']})
  expect(tasks.find(t=>t.id==='prototype')?.state).toBe('可开始')
  expect(tasks.find(t=>t.id==='verify')?.state).toBe('待复验')
  expect(tasks.find(t=>t.id==='outcome')?.state).toBe('待处理')
 })
 it('候选尚未确认时，规则任务仍需处理',()=>{
  const tasks=learningTasks({objects:[{kind:'RULE'}]},[{kind:'REQUIREMENT',status:'DRAFT'}],{}, {})
  expect(tasks[0].state).toBe('可开始')
  expect(tasks.find(t=>t.id==='change')?.state).toBe('可开始')
 })
 it('即使需求版本未变，当前代码证据失效后也要重新评估',()=>{
  const state={baseline_id:'base',baseline:{code_commit:'code'},objects:[{kind:'RULE'}]}
  const drafts=[{kind:'OUTCOME',baseline_id:'base',content:{code_commit:'code',baseline_supported_at_confirmation:true}}]
  expect(learningTasks(state,drafts,{baseline_supported:true},{}).find(t=>t.id==='outcome')?.state).toBe('已完成')
  expect(learningTasks(state,drafts,{baseline_supported:false},{}).find(t=>t.id==='outcome')?.state).toBe('待处理')
 })
})
