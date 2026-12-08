export type Basis = {
  project_id: string
  round_no: number
  baseline_id: string
  generation: number
  case_version: string | null
  contract_hash: string | null
  decision_revision_id: string | null
}

export type Answers = { attempt: string; evidence: string; reflection: string; checked: string[] }
export type Claim = {
  claim_id: string
  answer_field: 'attempt' | 'evidence' | 'reflection'
  text: string
  topic_id?: string | null
  topic_schema_version?: string | null
  conditions?: Condition[]
}

export type Condition = {predicate_id:string; value:boolean|number|null; citation_ids:string[]}
export type Topic = {topic_id:string; title:string; predicates:{predicate_id:string; label:string; type:'bool'|'int'}[]}

export type Material = { id: string; title: string; version: string; lf_line_count?: number; line_count: number }
export type Execution = { id: string; title: string; kind: string; code_commit: string }
export type CitationEditor = {
  citation_id: string
  claim_id: string
  source_type: 'material' | 'execution'
  source_id: string
  line_from: number | string
  line_to: number | string
  relation: 'SUPPORTS' | 'CONFLICTS' | 'LIMITS'
  reason: string
}

type Citation = Pick<CitationEditor, 'citation_id' | 'claim_id' | 'source_id' | 'relation' | 'reason'> & (
  {source_type: 'material'; source_version: string; line_from: number; line_to: number}
  | {source_type: 'execution'; code_commit: string}
)

export function constructSubmission(
  basis: Basis,
  answers: Answers,
  claims: Claim[],
  citations: CitationEditor[],
  materials: Material[],
  executions: Execution[],
) {
  const errors: Record<string, string> = {}
  if (!answers.attempt.trim() || !answers.reflection.trim()) errors.answers = '请先填写判断和反思。'
  if (!claims.length || claims.length > 20) errors.claims = '请添加 1 至 20 条判断。'
  if (!citations.length || citations.length > 30) errors.citations = '请添加 1 至 30 处引用。'
  const claimIds = new Set(claims.map(claim => claim.claim_id))
  for (const claim of claims) {
    if (!claim.text.trim() || claim.text.length > 2000) errors[claim.claim_id] = '请输入 1 至 2000 字的判断。'
    if (claim.conditions?.some(condition=>condition.value===null
        || (typeof condition.value!=='boolean'&&!Number.isInteger(condition.value))
        || !condition.citation_ids.length
        || condition.citation_ids.some(id=>!citations.some(citation=>citation.claim_id===claim.claim_id&&citation.citation_id===id)))) {
      errors[claim.claim_id] = '请填写核对条件，并关联该判断的引用。'
    }
  }
  const normalized = citations.flatMap<Citation>(citation => {
    const {citation_id, claim_id, source_type, source_id, relation} = citation
    const reason = citation.reason.trim()
    if (!claimIds.has(claim_id) || !source_id || reason.length < 10 || reason.length > 3000) {
      errors[citation_id] = '请选择判断和证据，填写 10 至 3000 字的引用理由。'
      return []
    }
    const entry = {citation_id, claim_id, source_id, relation, reason}
    if (source_type === 'execution') {
      const source = executions.find(item => item.id === source_id)
      if (source) return [{...entry, source_type, code_commit: source.code_commit}]
      errors[citation_id] = '当前轮次无法查看该执行证据。'
      return []
    }
    const material = materials.find(item => item.id === source_id)
    const {line_from, line_to} = citation
    if (!material || typeof line_from !== 'number' || typeof line_to !== 'number'
        || !Number.isInteger(line_from) || !Number.isInteger(line_to) || line_from < 1
        || line_from > line_to || line_to > (material.lf_line_count ?? material.line_count)) {
      errors[citation_id] = '请选择当前材料并核对引用行号。'
      return []
    }
    return [{...entry, source_type, source_version: material.version, line_from, line_to}]
  })
  const payload = {expected_basis: basis, answers, claims, citations: normalized}
  return {errors, payload}
}

export function requestIdentity(previous: { fingerprint: string; id: string } | undefined, payload: unknown,
                                nextId: () => string = () => crypto.randomUUID()) {
  const fingerprint = JSON.stringify(payload)
  return previous?.fingerprint === fingerprint ? previous : {fingerprint, id: nextId()}
}
