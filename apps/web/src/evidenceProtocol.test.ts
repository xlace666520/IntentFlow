import {describe, expect, it} from 'vitest'
import {constructSubmission, requestIdentity} from './evidenceProtocol'
import type {Basis, CitationEditor, Claim} from './evidenceProtocol'

const basis:Basis = {project_id:'p',round_no:1,baseline_id:'b',generation:2,case_version:null,
  contract_hash:null,decision_revision_id:null}
const answers = {attempt:'现场记录支持这个判断。',evidence:'第二行',reflection:'需要再次观察。',checked:[]}
const claims:Claim[] = [{claim_id:'c1',answer_field:'attempt',text:'观察对象出现了等待。'}]
const materials = [{id:'e1',title:'现场记录',version:'user-evidence-1',line_count:2,lf_line_count:3}]
const citation:CitationEditor = {citation_id:'m1',claim_id:'c1',source_type:'material',source_id:'e1',
  line_from:3,line_to:3,relation:'SUPPORTS',reason:'这行描述了出现等待的具体情况。'}

describe('evidence submission',()=>{
  it('uses the server line range and exact material version',()=>{
    const result = constructSubmission(basis,answers,claims,[citation],materials,[])
    expect(result.errors).toEqual({})
    expect(result.payload.citations[0]).toMatchObject({source_version:'user-evidence-1',line_from:3,line_to:3})
    const invalid = constructSubmission(basis,answers,claims,[{...citation,line_from:4}],materials,[])
    expect(invalid.errors.m1).toContain('行号')
  })

  it('binds execution references to the fixed commit from the server',()=>{
    const execution = {id:'run',title:'固定版本验证',kind:'Verification',code_commit:'abcdef0123456789abcdef0123456789abcdef01'}
    const result = constructSubmission(basis,answers,claims,[{...citation,source_type:'execution',source_id:'run'}],[],[execution])
    expect(result.errors).toEqual({})
    expect(result.payload.citations[0]).toMatchObject({code_commit:execution.code_commit})
    expect(result.payload.citations[0]).not.toHaveProperty('line_from')
  })

  it('reuses the request id on an identical retry and rotates it on edits',()=>{
    const first = requestIdentity(undefined,{text:'before'},()=> 'first')
    expect(requestIdentity(first,{text:'before'},()=> 'unused')).toBe(first)
    expect(requestIdentity(first,{text:'after'},()=> 'second').id).toBe('second')
  })
})
