<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import MarkdownContent from './MarkdownContent.vue'
import NaturalData from './NaturalData.vue'
import { readApiResponse } from './apiResponse'
import { formatDateTime } from './presentation'

type Evidence = { id: string; title: string; content: string; evidence_kind?: string; source_label?: string }
type Draft = { symptom:string; hypothesis:string; evidence_refs:string[]; change_scope:string; verification_plan:string }
type Hint = { level:number; title?:string; content?:string; requested_at?:string }
type Verification = { id:string; final_commit:string; status:string; groups:unknown; error_summary?:string }
type Task = { id:string; title:string; scenario_notice:string; symptom_report:string; allowed_materials:Evidence[];
  repository:string; baseline_commit:string; head:string; status:string; draft:Draft; hints:Hint[];
  initial_pre_hint_submission?:Draft|null; requested_help_before_initial?:boolean; post_hint_revisions?:Draft[];
  verifications:Verification[]; final_verified_submission?:unknown }
type State = { eligible:boolean; expected_basis:object; task_definitions:{task_definition_id:string;title:string}[]; tasks:Task[] }

const props = defineProps<{ projectId:string }>()
const initialDraft = ():Draft => ({symptom:'',hypothesis:'',evidence_refs:[],change_scope:'',verification_plan:''})
const state = ref<State>()
const active = ref<Task>()
const draft = ref<Draft>(initialDraft())
const fixed = ref('')
const reflection = ref('')
const busy = ref(false)
const error = ref('')
const message = ref('')
const verifyResult = ref<Verification>()
const confirmedHint = ref<number|null>(null)
const requestIds = new Map<string,string>()
const hints = ['操作提示','方法提示','参考排查大纲']
function normalized(value?:Draft|null):Draft {
  return {symptom:value?.symptom||'',hypothesis:value?.hypothesis||'',evidence_refs:[...(value?.evidence_refs||[])],
    change_scope:value?.change_scope||'',verification_plan:value?.verification_plan||''}
}
const sameDraft = computed(() => JSON.stringify(draft.value) === JSON.stringify(normalized(active.value?.draft)))
const ready = computed(() => !!draft.value.symptom.trim() && !!draft.value.hypothesis.trim() &&
  !!draft.value.change_scope.trim() && !!draft.value.verification_plan.trim() && !!draft.value.evidence_refs.length)
const nextHint = computed(() => (active.value?.hints.length||0)+1)
const done = computed(() => !!active.value?.final_verified_submission)
const passed = computed(() => verifyResult.value?.status==='PASSED')
const taskPath = () => active.value ? '/'+active.value.id : ''

function requestId(scope:string) {
  const existing = requestIds.get(scope)??crypto.randomUUID()
  requestIds.set(scope,existing)
  return existing
}

async function api(path='',method='GET',body?:unknown) {
  const url = `/api/projects/${props.projectId}/independent-tasks${path}`
  return readApiResponse(await fetch(url,{
    method, headers: {'Content-Type':'application/json'}, body:body===undefined?undefined:JSON.stringify(body),
  }))
}

async function action(operation:()=>Promise<void>) {
  if (busy.value) return
  busy.value=true
  message.value=''
  error.value=''
  try {
    await operation()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '独立排障操作失败'
  } finally {
    busy.value=false
  }
}

function select(task:Task) {
  active.value=task
  draft.value=normalized(task.draft)
  verifyResult.value=task.verifications.at(-1)
  fixed.value=verifyResult.value?.final_commit||''
}

async function load() {
  const selected=active.value?.id
  state.value=await api()
  const task=state.value?.tasks.find(item=>item.id===selected)||state.value?.tasks[0]
  if(task)select(task)
}

function create(definition:string) {
  void action(async()=>{
    if(!state.value?.eligible)return
    select(await api('','POST',{task_definition_id:definition,expected_basis:state.value.expected_basis,
      confirmed:true,request_id:requestId('create:'+definition)}))
    await load()
  })
}

function saveDraft() {
  void action(async()=>{
    select(await api(taskPath()+'/draft','PUT',draft.value))
    message.value='排障草稿已保存。'
  })
}

function takeHint() {
  void action(async()=>{
    const level=confirmedHint.value
    if(!level)return
    if(!sameDraft.value&&ready.value)await api(taskPath()+'/draft','PUT',draft.value)
    select(await api(taskPath()+'/hints','POST',{level,confirmed:true,request_id:requestId(taskPath()+':hint:'+level)}))
    confirmedHint.value=null
  })
}

function verify() {
  void action(async()=>{
    if(!sameDraft.value&&ready.value)await api(taskPath()+'/draft','PUT',draft.value)
    const commit=fixed.value.trim()
    const key=taskPath()+':verify:'+commit
    verifyResult.value=await api(taskPath()+'/verify-and-run','POST',{final_commit:commit,request_id:requestId(key)})
    if (verifyResult.value?.status!=='RUNNING') requestIds.delete(key)
    message.value=passed.value?'当前固定提交已通过复验。':'已保存本次复验结果，可核对后再次验证。'
  })
}

function submit() {
  void action(async()=>{
    const result=verifyResult.value
    if(!passed.value||!result)return
    if(!sameDraft.value&&ready.value)await api(taskPath()+'/draft','PUT',draft.value)
    select(await api(taskPath()+'/submit','POST',{final_commit:result.final_commit,verification_id:result.id,
      reflection:reflection.value,request_id:requestId(taskPath()+':submit:'+result.id)}))
    message.value='独立排障复盘已提交。'
  })
}

watch(()=>props.projectId,()=>{
  state.value=undefined
  active.value=undefined
  requestIds.clear()
  void action(load)
},{immediate:true})
</script>

<template>
  <section class="independent-task" aria-label="四轮后独立排障挑战" :aria-busy="busy">
    <p v-if="error" role="alert">{{error}}<el-button link @click="action(load)">重新加载</el-button></p>
    <p v-if="message" role="status">{{message}}</p>
    <p v-if="state&&!state.eligible">先完成并冻结四轮，才能开启独立排障挑战。</p>
    <template v-if="state?.eligible&&!active">
      <article v-for="item in state.task_definitions" :key="item.task_definition_id">
        <h3>{{item.title}}</h3>
        <el-button type="primary" :disabled="busy" @click="create(item.task_definition_id)">确认开启独立任务</el-button>
      </article>
    </template>
    <template v-if="active">
      <h3>{{active.title}}</h3><p>{{active.scenario_notice}}</p><p>{{active.symptom_report}}</p>
      <dl><dt>独立代码目录</dt><dd><code>{{active.repository}}</code></dd>
        <dt>任务起始提交</dt><dd><code>{{active.baseline_commit}}</code></dd></dl>
      <section><h4>允许查看的材料</h4>
        <details v-for="item in active.allowed_materials" :key="item.id">
          <summary>{{item.title}}</summary><p>{{item.evidence_kind}} · {{item.source_label}}</p>
          <MarkdownContent :source="item.content" />
        </details>
      </section>
      <fieldset :disabled="busy||done">
        <legend>排障草稿</legend>
        <label>观察到的现象<textarea v-model="draft.symptom" rows="2" /></label>
        <label>可验证的假设<textarea v-model="draft.hypothesis" rows="3" /></label>
        <div class="task-citations"><label v-for="item in active.allowed_materials" :key="item.id">
          <input v-model="draft.evidence_refs" type="checkbox" :value="item.id" />{{item.title}}</label></div>
        <label>计划修改范围<textarea v-model="draft.change_scope" rows="2" /></label>
        <label>验证计划<textarea v-model="draft.verification_plan" rows="3" /></label>
        <el-button :disabled="!ready||busy||done" @click="saveDraft">保存排障草稿</el-button>
      </fieldset>
      <section><h4>主动求助记录</h4>
        <p v-if="active.requested_help_before_initial">首次独立作答前已经请求帮助。</p>
        <details v-if="active.initial_pre_hint_submission"><summary>查看首次求助前的答案</summary>
          <NaturalData :value="active.initial_pre_hint_submission" /></details>
        <details v-for="hint in active.hints" :key="hint.level">
          <summary>{{hint.title||hints[hint.level-1]}} {{hint.requested_at?formatDateTime(hint.requested_at):''}}</summary>
          <MarkdownContent :source="hint.content||''" />
        </details>
        <el-button v-if="!done&&nextHint<=3" :disabled="busy" @click="confirmedHint=nextHint">
          请求第 {{nextHint}} 级帮助
        </el-button>
      </section>
      <fieldset :disabled="busy||done">
        <legend>代码复验和提交</legend>
        <label>最终代码提交编号<input v-model.trim="fixed" type="text" spellcheck="false" /></label>
        <el-button :disabled="!/^[a-f0-9]{40}$/.test(fixed)||!ready||busy||done" @click="verify">验证并重放当前提交</el-button>
        <template v-if="verifyResult">
          <p>{{passed?'复验通过':'本次复验尚未通过'}} · <code>{{verifyResult.final_commit}}</code></p>
          <p v-if="verifyResult.error_summary">{{verifyResult.error_summary}}</p>
          <details><summary>查看本次分组检查</summary><NaturalData :value="verifyResult.groups" /></details>
        </template>
        <label>复盘说明<textarea v-model="reflection" rows="4" /></label>
        <el-button type="primary" :disabled="!passed||fixed!==verifyResult?.final_commit||reflection.trim().length<20||busy||done" @click="submit">
          提交排障复盘
        </el-button>
      </fieldset>
      <p v-if="done">已保存最终排障提交和复验记录。</p>
    </template>
    <el-dialog :model-value="confirmedHint!==null" title="确认主动求助" width="min(500px,90vw)" append-to-body
        @close="confirmedHint=null">
      <p v-if="confirmedHint">将开放{{hints[confirmedHint-1]}}，并保存请求时的提交及已保存的作答。</p>
      <template #footer><el-button type="primary" :disabled="busy" @click="takeHint">确认请求帮助</el-button></template>
    </el-dialog>
  </section>
</template>

<style scoped>
.independent-task { display:grid; gap:1rem; }
.independent-task fieldset { display:grid; gap:.75rem; margin:0; padding:1rem; border:1px solid var(--if-border-default); min-width:0; }
.independent-task label { display:grid; gap:.25rem; }
.independent-task input,.independent-task textarea { width:100%; box-sizing:border-box; padding:.45rem; }
.task-citations label { display:flex; gap:.45rem; align-items:center; }
.task-citations input { width:auto; }
.independent-task code { overflow-wrap:anywhere; }
</style>
