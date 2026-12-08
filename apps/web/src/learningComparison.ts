import type {Answers, Claim} from './evidenceProtocol'

export function previewLegacyClaims(answers:Answers){
  const fields = ['attempt','evidence','reflection'] as const
  return fields.flatMap(answer_field=>{
    const text = answers[answer_field].trim()
    return text ? [{answer_field,text:text.slice(0,2000)}] : []
  })
}

export function claimsFromPreview(preview:Omit<Claim,'claim_id'>[], nextId:()=>string=()=>crypto.randomUUID()){
  return preview.map(claim=>({...claim,claim_id:nextId()}))
}

export const comparisonLabels:Record<string,string> = {
  baseline_id:'需求基线',generation:'依据版本',case_version:'案例版本',contract_hash:'教学合同',
  decision_revision_id:'方案修订',code_commits:'固定代码提交',rubric_version:'评价规则版本',ruleset_hash:'规则内容',
}
