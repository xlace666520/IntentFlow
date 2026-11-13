import {describe,it,expect} from 'vitest'
import {codeRecordView} from './codeRecordPresentation'

describe('code preview and failure history',()=>{
 it('distinguishes empty reference and manual previews without implying execution',()=>{
  for(const mode of ['reference','manual']) {
   const view=codeRecordView({kind:'CODE_PREVIEW',status:'DRAFT',created_at:'2026-11-13T06:12:34Z',content:{mode,files:{'round1_tasks.py':'code'},generation_attempts:[]}})
   expect(view.attempts).toEqual([]);expect(view.empty).toContain(mode==='reference'?'参考方案':'手动修改')
   expect(view.files).toEqual(['round1_tasks.py']);expect(view.application).toBe('未应用')
   expect(view.time).toBe('2026年11月13日 14:12:34');expect(view.status).toBe('已生成预览')
  }
 })
 it('preserves model retry details and recognizes legacy model failure records',()=>{
  const attempts=[{attempt:1,parse_error:'invalid JSON'}]
  const view=codeRecordView({kind:'CODE_GENERATION',status:'ERROR',content:{generation_attempts:attempts}})
  expect(view.source).toBe('模型生成');expect(view.attempts).toEqual(attempts)
  expect(view.status).toBe('生成未通过');expect(view.application).toBe('未应用');expect(view.files).toEqual([])
 })
 it('reports applied state but does not invent missing provenance or files',()=>{
  expect(codeRecordView({status:'APPLIED',content:{mode:'model'}}).application).toBe('已应用并创建本地提交')
  const unknown=codeRecordView({content:{generation_attempts:null}})
  expect(unknown.source).toBe('来源未记录');expect(unknown.files).toEqual([])
  expect(unknown.time).toBe('未记录时间');expect(unknown.application).toBe('应用状态未记录')
  expect(codeRecordView({content:{mode:'model'}}).empty).toBe('本次未记录模型生成过程。')
 })
})
