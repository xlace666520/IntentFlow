<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {readApiResponse} from './apiResponse'

const props = defineProps<{projectId:string;closed:boolean}>()
const emit = defineEmits<{changed:[];material:[id:string]}>()
type EventDefinition = {event_id:string;revision:string;title:string;summary:string;requires_contract_revision:boolean}
type Instance = {id:string;content:{event_id:string;status:string;opened_evidence_artifact_ids:string[];predecessor_id:string|null;successor_id:string|null;trigger_basis:{code_commit:string}}}
type Execution = {id:string;content:{instance_id:string;execution_no:number;mode:string;status:string;fixed_commit:string;
 output_hash:string|null;error_summary?:string;check_results?:Record<string,boolean>}}
type State = {basis:Record<string,unknown>;definitions:EventDefinition[];instances:Instance[];executions:Execution[];registered_commit:string|null}
type Preview = {preview_id:string;instance_id:string;basis:Record<string,unknown>;
  before_contract:{title:string;task:string};after_contract:{title:string;task:string;business_task:string};
  check_diff:Record<string,{id:string;reason:string}[]>}
const state = ref<State>()
const selected = ref<Preview>()
const dialog = ref(false), confirmed = ref(false), busy = ref(false), error = ref('')
const requestIds = new Map<string,string>()
const statuses:Record<string,string> = {OPEN:'待处置',IN_PROGRESS:'正在处置',RESOLVED:'已处置',STALE:'依据已变化',SUPERSEDED:'已被后续事件接替'}
const checkLabels:Record<string,string> = {retained:'保留检查',added:'新增检查',replaced:'替换检查'}
const executionLabels:Record<string,string> = {RUNNING:'重放中',SUCCEEDED:'检查通过',FAILED:'检查未通过',INTERRUPTED:'执行中断'}

async function api(path='',body?:unknown){
 const url = `/api/projects/${props.projectId}/teaching/events${path}`
 return readApiResponse(await fetch(url,body===undefined?undefined:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}))
}

async function action(job:()=>Promise<void>){
 if(busy.value)return
 busy.value=true;error.value=''
 try {await job()} catch(cause) {error.value=cause instanceof Error?cause.message:'维护事件操作失败'}
 finally {busy.value=false}
}

function activeInstance(eventId:string){
 return state.value?.instances.find(row=>row.content.event_id===eventId&&!row.content.successor_id)
}

function requestId(scope:string){
 const value = requestIds.get(scope)??crypto.randomUUID()
 requestIds.set(scope,value)
 return value
}

async function refresh(){state.value=await api()}
onMounted(()=>void action(refresh))

function trigger(event:EventDefinition){
 void action(async()=>{
  if(!state.value)return
  await api('/trigger',{event_id:event.event_id,definition_revision:event.revision,expected_basis:state.value.basis,
    request_id:requestId(`${event.event_id}:${JSON.stringify(state.value.basis)}`)})
  await refresh();emit('changed')
 })
}

function preview(instance:Instance){
 void action(async()=>{
  selected.value=await api(`/${instance.id}/contract-previews`,{expected_basis:state.value?.basis})
  confirmed.value=false;dialog.value=true
 })
}

function apply(){
 void action(async()=>{
  if(!selected.value||!confirmed.value)return
  const preview=selected.value
  await api(`/${preview.instance_id}/contract-previews/${preview.preview_id}/apply`,{confirmed:true,
    expected_basis:preview.basis,request_id:requestId(preview.preview_id)})
  selected.value=undefined;dialog.value=false
  await refresh();emit('changed')
 })
}

function replay(instance:Instance,historical=false){
 void action(async()=>{
  const fixed=historical?instance.content.trigger_basis.code_commit:state.value?.registered_commit
  if(!state.value||!fixed)return
  const key=`${instance.id}:${fixed}:${historical}:${JSON.stringify(state.value.basis)}`
  const result=await api(`/${instance.id}/replays`,{fixed_commit:fixed,expected_basis:state.value.basis,historical,request_id:requestId(key)})
  if(result.content.status!=='RUNNING')requestIds.delete(key)
  await refresh()
 })
}
</script>

<template>
 <section class="property-card teaching-events" aria-label="第四轮维护事件">
  <h3>第四轮维护事件</h3>
  <article v-for="event in state?.definitions" :key="event.event_id">
   <h4>{{event.title}}</h4><p>{{event.summary}}</p>
   <template v-if="activeInstance(event.event_id)">
    <p>{{statuses[activeInstance(event.event_id)!.content.status]}}</p>
    <el-button v-for="id in activeInstance(event.event_id)!.content.opened_evidence_artifact_ids" :key="id" @click="emit('material',id)">阅读事件材料</el-button>
    <el-button v-if="event.requires_contract_revision&&!activeInstance(event.event_id)!.content.predecessor_id&&!closed"
      :disabled="busy" @click="preview(activeInstance(event.event_id)!)">预览维护合同</el-button>
    <el-button v-if="!closed&&(!event.requires_contract_revision||activeInstance(event.event_id)!.content.predecessor_id)"
      :disabled="busy||!state?.registered_commit" @click="replay(activeInstance(event.event_id)!)">重放当前固定提交</el-button>
   </template>
   <el-button v-else-if="!closed" :disabled="busy" @click="trigger(event)">触发维护事件</el-button>
  </article>
  <details v-if="state?.instances.some(item=>item.content.successor_id)">
   <summary>历史事件诊断</summary>
   <div v-for="item in state.instances.filter(row=>row.content.successor_id)" :key="item.id">
    {{item.content.event_id}} · {{item.content.trigger_basis.code_commit.slice(0,12)}}
    <el-button :disabled="busy" @click="replay(item,true)">重放历史合同</el-button>
   </div>
  </details>
  <details v-if="state?.executions.length">
   <summary>重放记录</summary>
   <article v-for="execution in state.executions" :key="execution.id">
    <p>第 {{execution.content.execution_no}} 次 · {{executionLabels[execution.content.status]}} · {{execution.content.fixed_commit.slice(0,12)}}</p>
    <p v-if="execution.content.mode==='historical_diagnostic'">历史诊断，供核对旧合同。</p>
    <p v-if="execution.content.error_summary">{{execution.content.error_summary}}</p>
    <p v-if="execution.content.output_hash">状态摘要 {{execution.content.output_hash}}</p>
    <ul v-if="execution.content.check_results"><li v-for="(passed,key) in execution.content.check_results" :key="key">{{key}} · {{passed?'通过':'未通过'}}</li></ul>
   </article>
  </details>
  <p v-if="error&&!dialog" role="alert">{{error}}</p>
 </section>
 <el-dialog v-model="dialog" title="第四轮维护合同预览" width="min(720px,94vw)" :close-on-click-modal="false">
  <template v-if="selected">
   <h4>现行合同</h4><p>{{selected.before_contract.title}}</p><p>{{selected.before_contract.task}}</p>
   <h4>维护合同</h4><p>{{selected.after_contract.business_task}}</p>
   <section v-for="(items,type) in selected.check_diff" :key="type">
    <h4>{{checkLabels[type]}}</h4><ul><li v-for="item in items" :key="item.id">{{item.reason}}</li></ul>
   </section>
   <label><input v-model="confirmed" type="checkbox" :disabled="busy"/> 已核对合同和测试影响</label>
   <p v-if="error" role="alert">{{error}}</p>
  </template>
  <template #footer><el-button type="primary" :loading="busy" :disabled="!confirmed||busy" @click="apply">确认并发布维护合同</el-button></template>
 </el-dialog>
</template>

<style scoped>
.teaching-events article{border-top:1px solid var(--if-border-subtle);padding-block:var(--if-space-3);overflow-wrap:anywhere}
.teaching-events h4{margin:0}
</style>
