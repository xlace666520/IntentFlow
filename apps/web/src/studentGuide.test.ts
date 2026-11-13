import {describe,it,expect} from 'vitest'
import {prototypeProgress,prototypeSteps} from './prototypeGuide'
import {gradeLearningRecord,learningAnswerGuide,learningSample,reflectionFeedback,studentLessons} from './studentGuide'
import {stages} from './journey'

describe('student learning boundaries',()=>{
 it('provides support for every journey stage',()=>{
  const guides:string[]=[]
  for(const stage of Object.keys(stages)){
   const lesson=studentLessons[stage]
   expect(lesson.ownSteps.length).toBeGreaterThan(1)
   expect(lesson.hints.length).toBeGreaterThan(1)
   expect(lesson.checks.length).toBeGreaterThan(1)
   const guide=learningAnswerGuide(stage)
   expect(guide.attempt).toHaveLength(3)
   expect(guide.evidence).toHaveLength(3)
   expect(guide.reflection).toHaveLength(3)
   guides.push(JSON.stringify(guide))
   const sample=learningSample(stage)
   for(const answer of [sample.attempt,sample.evidence,sample.reflection]){
    expect(answer).toMatch(/^1\./)
    expect(answer).toContain('\n2.')
    expect(answer).toContain('\n3.')
   }
   expect(sample.evidence.split('\n')[1]).toMatch(/事实|规则|结果/)
  }
  expect(new Set(guides).size).toBe(Object.keys(stages).length)
 })
 it('requires ordered role experiments for the same ticket including rejected actions',()=>{
  const events=prototypeSteps.map(step=>({...step,ticket_id:'BX-001'}))
  expect(prototypeProgress(events,'BX-001')).toBe(8)
  expect(prototypeSteps.map(step=>step.event)).not.toContain('set_contact')
  expect(prototypeSteps.map(step=>step.event)).not.toContain('cancel')
  expect(prototypeSteps.map(step=>step.event)).not.toContain('reopen')
  expect(prototypeProgress(events.slice(0,1),'BX-001')).toBe(1)
  expect(prototypeProgress(events,'BX-002')).toBe(1)
  expect(prototypeProgress(events.filter(e=>e.accepted),'BX-001')).toBe(3)
 })
 it('asks for observable criteria and evidence without awarding mastery',()=>{
  expect(reflectionFeedback('提升体验','','').join('')).toContain('条件、操作和可观察结果')
  expect(reflectionFeedback('显示预计时间','访谈记录','需进一步观察').join('')).toContain('不自动判定答案正确')
 })
 it('grades example notes with a transparent four-part rubric',()=>{
  const result=gradeLearningRecord('project-context','本轮范围是让居民本人查看已派单工单时，系统应显示预计联系时间；系统不负责线下履约，也不增加短信，真实催办是否减少仍待确认。','项目背景和居民访谈说明居民看不到联系时间；客服与维修人员记录表明该时间已经填写。','因为材料说明问题在信息展示，因此下一步需要验证居民详情并观察真实催办率。',3,3)
  expect(result.score).toBeGreaterThanOrEqual(85)
  expect(result.questions).toHaveLength(3)
  expect(result.questions.map(item=>item.maximum)).toEqual([35,30,35])
  expect(result.dimensions).toHaveLength(4)
  expect(result.dimensions.map(item=>item.name)).toEqual(['证据一致性','推理完整性','范围控制','可验证性'])
  expect(result.next).toContain('待验证问题')
 })
 it('directs weak answers to evidence without revealing reference points in the score text',()=>{
  const result=gradeLearningRecord('problem-evidence','体验不好','','',0,3)
  expect(result.score).toBeLessThan(55)
  expect(result.questions[0].status).toBe('需要补充')
  expect(result.sourceHint).toContain('问题单与复现步骤')
  expect(result.next).toContain('自查')
 })
})
