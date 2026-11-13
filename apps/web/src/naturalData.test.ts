import {describe,it,expect} from 'vitest'
import {naturalEntries,naturalLabel,naturalScalar,visibleField,commandDisplay,orderedCandidateEntries} from './naturalData'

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
  expect(naturalLabel('preservation_tests')).toBe('保护行为测试（每行 JSON 参数数组）')
  expect(naturalLabel('acceptance_tests')).toBe('验收测试（每行 JSON 参数数组）')
  expect(naturalLabel('invariant_tests')).toBe('不变量测试（每行 JSON 参数数组）')
  expect(naturalLabel('issue_scope')).toBe('新问题归属')
  expect(naturalScalar('BLOCKING')).toBe('本轮阻断问题')
  expect(naturalScalar('BACKLOG')).toBe('后续积压事项')
  expect(naturalScalar('OBSERVATION')).toBe('待观察事项')
 })
 it('按每行一个JSON参数数组展示命令并完整保留参数和顺序',()=>{
  const commands=[['{python}','-m','unittest','a b'],['tool','中文','a"b','C:\\space path\\file.py']]
  const before=JSON.stringify(commands)
  for(const key of ['preservation_tests','acceptance_tests','invariant_tests']) {
   const text=commandDisplay(key,commands)!
   expect(text.split('\n').map(line=>JSON.parse(line))).toEqual(commands)
  }
  expect(JSON.stringify(commands)).toBe(before)
 })
 it('普通业务列表不转成命令，空值和旧命令字符串不被误拆分',()=>{
  expect(commandDisplay('stakeholders',['居民','客服'])).toBeUndefined()
  expect(commandDisplay(undefined,[])).toBeUndefined()
  expect(commandDisplay('acceptance_tests',[])).toBe('暂无测试命令')
  expect(commandDisplay('acceptance_tests','legacy command')).toBe('legacy command')
 })
 it('候选测试顺序与填写框一致，保持原始对象和其他字段顺序',()=>{
  const value={title:'工程设计',preservation_tests:[['permissions']],invariant_tests:[['invariants']],acceptance_tests:[['acceptance']],unknown_questions:['待确认']}
  const before=JSON.stringify(value)
  expect(orderedCandidateEntries(value).map(([key])=>key)).toEqual(['title','preservation_tests','acceptance_tests','invariant_tests','unknown_questions'])
  expect(JSON.stringify(value)).toBe(before)
 })
})
