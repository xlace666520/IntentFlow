<script setup lang="ts">
import {onMounted, ref, watch} from 'vue'
import {readApiResponse} from './apiResponse'
import {constructSubmission, requestIdentity} from './evidenceProtocol'
import type {Answers, Basis, CitationEditor, Claim, Execution, Material, Topic} from './evidenceProtocol'
import EvidenceFeedback from './EvidenceFeedback.vue'
import {readSession, writeSession} from './session'

const props = defineProps<{
  projectId:string; stage:string; basis:Basis; answers:Answers; closed:boolean
  materials:Material[]; executions:Execution[]
}>()
const emit = defineEmits<{refresh:[]; material:[id:string]}>()
const storageKey = `learning-v2:${props.projectId}:${props.basis.round_no}:${props.stage}`
const local = readSession<{claims:Claim[]; citations:CitationEditor[]; identity?:ReturnType<typeof requestIdentity>}>(storageKey)
const claims = ref<Claim[]>(local?.claims ?? [])
const citations = ref<CitationEditor[]>(local?.citations ?? [])
const identity = ref(local?.identity)
const busy = ref(false)
const error = ref('')
const message = ref('')
const errors = ref<Record<string,string>>({})
const records = ref<any[]>([])
const topics = ref<Topic[]>([])
const topicVersion = ref('')
const topicError = ref('')
const cursor = ref<string | null>(null)
const path = `/api/projects/${props.projectId}/learning/v2/submissions/${props.stage}`
const fieldNames = {attempt:'我的判断', evidence:'证据与判断的对应关系', reflection:'我的反思与下一步'}

watch([claims, citations, identity], () => {
  writeSession(storageKey, {claims:claims.value, citations:citations.value, identity:identity.value})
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

async function readHistory(append = false){
  if(busy.value)return
  busy.value = true
  error.value = ''
  try {
    const query = new URLSearchParams({round_no:String(props.basis.round_no)})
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
  identity.value = requestIdentity(identity.value, result.payload)
  busy.value = true
  try {
    const response = await fetch(path, {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({...result.payload, request_id:identity.value.id})})
    if(response.status === 409)emit('refresh')
    const saved = await readApiResponse(response)
    records.value = [saved, ...records.value.filter(record => record.id !== saved.id)]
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
    <fieldset :disabled="closed||busy">
      <legend>逐条记录判断及其证据</legend>
      <p v-if="topicError" role="alert">{{topicError}}</p>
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
    <el-button :disabled="busy" @click="readHistory()">读取本轮结构化提交</el-button>
    <article v-for="record in records" :key="record.id" class="evidence-entry">
      <b>{{record.created_at}}</b>
      <ul><li v-for="claim in record.content.claims" :key="claim.claim_id">{{claim.text}}</li></ul>
      <ul><li v-for="citation in record.content.citations" :key="citation.citation_id">{{citation.title}} · {{citation.excerpt??citation.code_commit}}</li></ul>
      <EvidenceFeedback v-if="record.feedback" :content="record.feedback.content" :citations="record.content.citations"
        :busy="busy" @retry="retry(record.id,$event)"/>
    </article>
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
