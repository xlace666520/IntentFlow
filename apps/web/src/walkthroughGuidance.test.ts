import {describe,it,expect} from 'vitest'
import {writingGuide,contractReadingHint} from './walkthroughGuidance'

describe('method-only walkthrough guidance',()=>{
 it('gives evidence structure rather than an example conclusion',()=>{
  const guide=writingGuide('supporting_evidence',{type:'array'})
  expect(guide.structure).toBe('【来源及位置】→【可核对事实】→【支持或限制的判断】')
  expect(guide.check).toContain('尚未验证')
 })
 it('directs explicit contract reading without supplying paths, commands or measured values',()=>{
  for(const key of ['allowed_scope','protected_scope','preservation_tests','acceptance_tests','invariant_tests','field_target']) {
   const hint=contractReadingHint(key)
   expect(hint).toContain('本轮工程设计与验收材料')
   expect(hint).not.toMatch(/round1_tasks\.py|tests\/\*\*|test_permissions\.py|core_closed\s*==/)
   const guide=writingGuide(key,{type:'array'})
   expect(guide.structure).toContain('【');expect(guide.check).toBeTruthy()
  }
  expect(contractReadingHint('supporting_evidence')).toBeUndefined()
 })
 it('distinguishes unknowns, command formats, lists and scalar judgements',()=>{
  expect(writingGuide('unknown_questions',{}).structure).toContain('尚未知的内容')
  expect(writingGuide('custom_commands',{type:'array',items:{type:'array'}}).structure).toContain('参数数组')
  expect(writingGuide('business_objects',{type:'array'}).structure).toContain('逐条事实或规则')
  expect(writingGuide('problem_statement',{type:'string'}).structure).toContain('你的判断及理由')
 })
})
