<script setup lang="ts">
import {onMounted, ref, watch} from 'vue'
import {readApiResponse} from './apiResponse'
import {constructSubmission, requestIdentity} from './evidenceProtocol'
import type {Answers, Basis, CitationEditor, Claim, Execution, Material, Topic} from './evidenceProtocol'
import EvidenceFeedback from './EvidenceFeedback.vue'
import {claimsFromPreview, comparisonLabels, previewLegacyClaims} from './learningComparison'
import NaturalData from './NaturalData.vue'
import {readSession, writeSession} from './session'

const props = defineProps<{
  projectId:string; stage:string; basis:Basis; answers:Answers; closed:boolean
  materials:Material[]; executions:Execution[]; legacyDraft:boolean
}>()
const emit = defineEmits<{refresh:[]; material:[id:string]}>()
const storageKey = `learning-v2:${props.projectId}:${props.basis.round_no}:${props.stage}`
const local = readSession<{claims:Claim[]; citations:CitationEditor[]; identity?:ReturnType<typeof requestIdentity>; parent?:string}>(storageKey)
const claims = ref<Claim[]>(local?.claims ?? [])
const citations = ref<CitationEditor[]>(local?.citations ?? [])
const identity = ref(local?.identity)
const parent = ref(local?.parent??'')
const preview = ref<ReturnType<typeof previewLegacyClaims>>([])
const compareFrom = ref(''), compareTo = ref(''), comparison = ref<any>(null)
const busy = ref(false)
const error = ref('')
const message = ref('')
const errors = ref<Record<string,string>>({})
const records = ref<any[]>([])
const historyRound = ref(props.basis.round_no)
const topics = ref<Topic[]>([])
const topicVersion = ref('')
const topicError = ref('')
const cursor = ref<string | null>(null)
const path = `/api/projects/${props.projectId}/learning/v2/submissions/${props.stage}`
const fieldNames = {attempt:'我的判断', evidence:'证据与判断的对应关系', reflection:'我的反思与下一步'}

watch([claims, citations, identity, parent], () => {
  writeSession(storageKey, {claims:claims.value, citations:citations.value, identity:identity.value, parent:parent.value})
}, {deep:true})

onMounted(async()=>{
  try {
    const value = await readApiResponse(await fetch(`/api/projects/${props.projectId}/learning/v2/topics?round_no=${props.basis.round_no}`))
    topics.value = value.topics
    topicVersion.value = value.topic_schema_version
  } catch(cause) {
    topicError.value = cause instanceof Error ? cause.message : '主题目录读取失败'
  }
})

function topicFor(claim:Claim){
  return topics.value.find(topic=>topic.topic_id===claim.topic_id)
}

function changeTopic(claim:Claim){
  const topic = topicFor(claim)
  claim.topic_id = topic?.topic_id ?? null
  claim.topic_schema_version = topic ? topicVersion.value : null
  claim.conditions = []
}

function addCondition(claim:Claim, predicate:Topic['predicates'][number]){
  if(claim.conditions?.some(condition=>condition.predicate_id===predicate.predicate_id))return
  const condition = {predicate_id:predicate.predicate_id, value:null, citation_ids:[]}
  claim.conditions = [...(claim.conditions??[]),condition]
}

function removeCitation(id:string){
  citations.value = citations.value.filter(citation=>citation.citation_id!==id)
  for(const claim of claims.value){
    for(const condition of claim.conditions??[])condition.citation_ids = condition.citation_ids.filter(ref=>ref!==id)
  }
}

function addClaim(){
  claims.value.push({claim_id:crypto.randomUUID(), answer_field:'attempt', text:''})
}

function removeClaim(id:string){
  claims.value = claims.value.filter(claim => claim.claim_id !== id)
  citations.value = citations.value.filter(citation => citation.claim_id !== id)
}

function addCitation(){
  citations.value.push({citation_id:crypto.randomUUID(), claim_id:claims.value[0].claim_id, source_type:'material',
    source_id:'', line_from:1, line_to:1, relation:'SUPPORTS', reason:''})
}

function chooseRevision(record:any){
  parent.value = record.id
  if(claims.value.length){
    message.value = '已关联所选历史提交，正在编辑的判断与引用已保留。'
    return
  }
  claims.value = JSON.parse(JSON.stringify(record.content.claims))
  citations.value = record.content.citations.map(({citation_id,claim_id,source_type,source_id,line_from,line_to,relation,reason}:any)=>
    ({citation_id,claim_id,source_type,source_id,line_from:line_from??1,line_to:line_to??1,relation,reason}))
  message.value = '已将所选提交的判断与引用载入修订草稿，请核对当前材料。'
}

async function compare(){
  if(busy.value||!compareFrom.value||!compareTo.value||compareFrom.value===compareTo.value)return
  busy.value = true; error.value = ''; comparison.value = null
  try {
    const query = new URLSearchParams({left_id:compareFrom.value,right_id:compareTo.value})
    comparison.value = await readApiResponse(await fetch(`/api/projects/${props.projectId}/learning/v2/comparisons?${query}`))
  } catch(cause) {
    error.value = cause instanceof Error ? cause.message : '读取提交对照失败'
  } finally {busy.value = false}
}

async function readHistory(append = false){
  if(busy.value)return
  busy.value = true
  error.value = ''
  if(!append){records.value=[];cursor.value=null;compareFrom.value='';compareTo.value='';comparison.value=null}
  try {
    const query = new URLSearchParams({round_no:String(historyRound.value)})
    if(append && cursor.value)query.set('cursor',cursor.value)
    const response = await readApiResponse(await fetch(`${path}?${query}`))
    records.value = append ? [...records.value, ...response.items] : response.items
    cursor.value = response.next_cursor
  } catch(cause) {
    error.value = cause instanceof Error ? cause.message : '提交历史读取失败'
  } finally {
    busy.value = false
  }
}

async function submit(){
  if(busy.value || props.closed)return
  error.value = ''; message.value = ''
  const result = constructSubmission(props.basis, props.answers, claims.value, citations.value, props.materials, props.executions)
  errors.value = result.errors
  if(Object.keys(errors.value).length)return
  const payload = {...result.payload, parent_submission_id:parent.value||null}
  identity.value = requestIdentity(identity.value, payload)
  busy.value = true
  try {
    const response = await fetch(path, {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({...payload, request_id:identity.value.id})})
    if(response.status === 409)emit('refresh')
    const saved = await readApiResponse(response)
    records.value = [saved, ...records.value.filter(record => record.id !== saved.id)]
    if(parent.value){compareFrom.value=parent.value;compareTo.value=saved.id}
    message.value = '判断、引用和对应版本已保存。'
  } catch(cause) {
    error.value = cause instanceof Error ? cause.message : '证据提交失败'
  } finally {
    busy.value = false
  }
}

const retryIds = new Map<string,string>()
async function retry(recordId:string, attempt:number){
  if(busy.value)return
  busy.value = true; error.value = ''
  const key = `${recordId}:${attempt}`
  const requestId = retryIds.get(key)??crypto.randomUUID()
  retryIds.set(key,requestId)
  try {
    const url = `/api/projects/${props.projectId}/learning/v2/submissions/${recordId}/feedback-retries`
    const feedback = await readApiResponse(await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({request_id:requestId,expected_feedback_attempt:attempt})}))
    records.value = records.value.map(record=>record.id===recordId?{...record,feedback}:record)
  } catch(cause) {
    error.value = cause instanceof Error ? cause.message : '重新请求模型建议失败'
  } finally {busy.value = false}
}
</script>

<template>
  <details class="structured-evidence">
    <summary>结构化判断与证据关联（V2）</summary>
    <fieldset :disabled="closed||busy||historyRound!==basis.round_no">
      <legend>逐条记录判断及其证据</legend>
      <p v-if="topicError" role="alert">{{topicError}}</p>
      <p v-if="parent">正在修订已保存的结构化提交。</p>
      <el-button v-if="legacyDraft&&!claims.length" @click="preview=previewLegacyClaims(answers)">预览转换为新版判断草稿</el-button>
      <div v-if="preview.length" class="evidence-entry">
        <p>请核对从旧答案提取的文字。需要根据原始材料添加引用。</p>
        <ul><li v-for="item in preview" :key="item.answer_field">{{item.text}}</li></ul>
        <el-button @click="claims=claimsFromPreview(preview);preview=[]">确认带入判断草稿</el-button>
        <el-button @click="preview=[]">取消预览</el-button>
      </div>
      <article v-for="(claim, index) in claims" :key="claim.claim_id" class="evidence-entry">
        <label>判断 {{index+1}} 对应的回答
          <select v-model="claim.answer_field"><option v-for="(label,key) in fieldNames" :key="key" :value="key">{{label}}</option></select>
        </label>
        <label>判断 {{index+1}}<textarea v-model="claim.text" rows="3" maxlength="2000" :aria-invalid="!!errors[claim.claim_id]"/></label>
        <label v-if="topics.length">核对主题
          <select v-model="claim.topic_id" @change="changeTopic(claim)">
            <option :value="null">自由判断，需人工检视</option>
            <option v-for="topic in topics" :key="topic.topic_id" :value="topic.topic_id">{{topic.title}}</option>
          </select>
        </label>
        <template v-for="predicate in topicFor(claim)?.predicates" :key="predicate.predicate_id">
          <el-button v-if="!claim.conditions?.some(condition=>condition.predicate_id===predicate.predicate_id)"
            @click="addCondition(claim,predicate)">添加条件：{{predicate.label}}</el-button>
          <template v-else>
            <div v-for="condition in claim.conditions?.filter(item=>item.predicate_id===predicate.predicate_id)" :key="condition.predicate_id">
              <label>{{predicate.label}}
                <select v-if="predicate.type==='bool'" v-model="condition.value"><option :value="null" disabled>请选择</option><option :value="true">是</option><option :value="false">否</option></select>
                <input v-else type="number" step="1" v-model.number="condition.value"/>
              </label>
              <el-button @click="claim.conditions=claim.conditions?.filter(item=>item.predicate_id!==predicate.predicate_id)">移除条件</el-button>
              <label>条件使用的引用
                <select v-model="condition.citation_ids" multiple>
                  <option v-for="(reference,i) in citations.filter(item=>item.claim_id===claim.claim_id)" :key="reference.citation_id"
                    :value="reference.citation_id">引用 {{i+1}} {{reference.reason.slice(0,20)}}</option>
                </select>
              </label>
            </div>
          </template>
        </template>
        <p v-if="errors[claim.claim_id]" role="alert">{{errors[claim.claim_id]}}</p>
        <el-button @click="removeClaim(claim.claim_id)">移除判断及其引用</el-button>
      </article>
      <el-button :disabled="claims.length>=20" @click="addClaim">添加判断</el-button>
      <p v-if="errors.claims" role="alert">{{errors.claims}}</p>

      <article v-for="(citation, index) in citations" :key="citation.citation_id" class="evidence-entry">
        <label>引用 {{index+1}} 对应的判断
          <select v-model="citation.claim_id"><option v-for="(claim, claimIndex) in claims" :key="claim.claim_id" :value="claim.claim_id">判断 {{claimIndex+1}} {{claim.text.slice(0,30)}}</option></select>
        </label>
        <label>证据类型
          <select v-model="citation.source_type" @change="citation.source_id=''">
            <option value="material">原始材料</option><option value="execution" :disabled="!executions.length">固定提交执行记录</option>
          </select>
        </label>
        <label>证据来源
          <select v-model="citation.source_id" :aria-invalid="!!errors[citation.citation_id]">
            <option value="" disabled>选择来源</option>
            <option v-for="source in citation.source_type==='material'?materials:executions" :key="source.id" :value="source.id">{{source.title}}</option>
          </select>
        </label>
        <div v-if="citation.source_type==='material'" class="citation-lines">
          <label>起始行<input type="number" min="1" v-model.number="citation.line_from"/></label>
          <label>结束行<input type="number" min="1" v-model.number="citation.line_to"/></label>
        </div>
        <el-button v-if="citation.source_type==='material'&&citation.source_id" @click="emit('material',citation.source_id)">查看原文和行号</el-button>
        <label>证据关系<select v-model="citation.relation"><option value="SUPPORTS">支持</option><option value="CONFLICTS">冲突</option><option value="LIMITS">限制</option></select></label>
        <label>引用理由<textarea v-model="citation.reason" rows="2" maxlength="3000"/></label>
        <p v-if="errors[citation.citation_id]" role="alert">{{errors[citation.citation_id]}}</p>
        <el-button @click="removeCitation(citation.citation_id)">移除引用</el-button>
      </article>
      <el-button :disabled="!claims.length||citations.length>=30" @click="addCitation">添加关联引用</el-button>
      <p v-if="errors.citations" role="alert">{{errors.citations}}</p>
      <p v-if="errors.answers" role="alert">{{errors.answers}}</p>
      <el-button type="primary" :loading="busy" @click="submit">提交结构化作答</el-button>
    </fieldset>
    <p v-if="error" role="alert">{{error}}</p><p v-if="message" role="status">{{message}}</p>
    <label v-if="basis.round_no>1">结构化提交所属轮次
      <select v-model.number="historyRound" :disabled="busy" @change="readHistory()">
        <option v-for="number in basis.round_no" :key="number" :value="number">第 {{number}} 轮</option>
      </select>
    </label>
    <el-button :disabled="busy" @click="readHistory()">读取结构化提交</el-button>
    <article v-for="record in records" :key="record.id" class="evidence-entry">
      <b>{{record.created_at}}</b>
      <el-button v-if="!closed&&historyRound===basis.round_no" :disabled="busy" @click="chooseRevision(record)">以此提交建立修订草稿</el-button>
      <ul><li v-for="claim in record.content.claims" :key="claim.claim_id">{{claim.text}}</li></ul>
      <ul><li v-for="citation in record.content.citations" :key="citation.citation_id">{{citation.title}} · {{citation.excerpt??citation.code_commit}}</li></ul>
      <EvidenceFeedback v-if="record.feedback" :content="record.feedback.content" :citations="record.content.citations"
        :busy="busy" @retry="retry(record.id,$event)"/>
    </article>
    <section v-if="records.length>1" class="evidence-entry" aria-label="两次结构化提交对照">
      <label>较早提交<select v-model="compareFrom"><option value="" disabled>请选择</option><option v-for="record in records" :key="record.id" :value="record.id">{{record.created_at}}</option></select></label>
      <label>修订提交<select v-model="compareTo"><option value="" disabled>请选择</option><option v-for="record in records" :key="record.id" :value="record.id">{{record.created_at}}</option></select></label>
      <el-button :disabled="busy||!compareFrom||!compareTo||compareFrom===compareTo" @click="compare">对照两次提交</el-button>
      <div v-if="comparison" aria-live="polite">
        <p v-if="comparison.comparable">两次提交的案例、合同及规则口径一致。</p>
        <p v-else>评价口径发生变化：{{comparison.incomparable_reasons.map((key:string)=>comparisonLabels[key]).join('、')}}。仅对照文字与引用。</p>
        <details v-for="(change,key) in comparison.basis_diff" :key="key"><summary>{{comparisonLabels[String(key)]||key}}发生变化</summary><NaturalData :value="change"/></details>
        <details v-for="(label,key) in {changed_claims:'判断改动',changed_citations:'引用改动',changed_reasons:'引用理由改动',changed_verdicts:'同口径判定改动'}" v-show="comparison[key]" :key="key">
          <summary>{{label}} · {{comparison[key]?.length??0}} 项</summary><NaturalData :value="comparison[key]"/>
        </details>
      </div>
    </section>
    <el-button v-if="cursor" :disabled="busy" @click="readHistory(true)">加载更多提交</el-button>
  </details>
</template>

<style scoped>
.structured-evidence{margin-block:var(--if-space-4);overflow-wrap:anywhere}
.structured-evidence fieldset{margin-block:var(--if-space-3);padding:var(--if-space-3);min-width:0;border:1px solid var(--if-border-default);border-radius:var(--if-radius-md)}
.evidence-entry{padding:var(--if-space-3);margin-block:var(--if-space-3);border:1px solid var(--if-border-subtle);border-radius:var(--if-radius-sm)}
.evidence-entry label{display:grid;gap:var(--if-space-2)}
.evidence-entry select,.evidence-entry input,.evidence-entry textarea{font:inherit;width:100%;min-width:0;max-width:100%;box-sizing:border-box;padding:var(--if-space-2);border:1px solid var(--if-border-default);border-radius:var(--if-radius-sm)}
.citation-lines{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--if-space-3)}
</style>
