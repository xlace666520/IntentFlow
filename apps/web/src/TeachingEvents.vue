<script setup lang="ts">
import {onMounted,ref} from 'vue'
import {readApiResponse} from './apiResponse'

const props = defineProps<{projectId:string;closed:boolean}>()
const emit = defineEmits<{changed:[];material:[id:string]}>()
type EventDefinition = {event_id:string;revision:string;title:string;summary:string;requires_contract_revision:boolean}
type Instance = {id:string;content:{event_id:string;status:string;opened_evidence_artifact_ids:string[];predecessor_id:string|null;successor_id:string|null}}
type State = {basis:Record<string,unknown>;definitions:EventDefinition[];instances:Instance[]}
type Preview = {preview_id:string;instance_id:string;basis:Record<string,unknown>;
  before_contract:{title:string;task:string};after_contract:{title:string;task:string;business_task:string};
  check_diff:Record<string,{id:string;reason:string}[]>}
const state = ref<State>()
const selected = ref<Preview>()
const dialog = ref(false), confirmed = ref(false), busy = ref(false), error = ref('')
const requestIds = new Map<string,string>()
const statuses:Record<string,string> = {OPEN:'待处置',IN_PROGRESS:'正在处置',RESOLVED:'已处置',STALE:'依据已变化',SUPERSEDED:'已被后续事件接替'}
const checkLabels:Record<string,string> = {retained:'保留检查',added:'新增检查',replaced:'替换检查'}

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
   </template>
   <el-button v-else-if="!closed" :disabled="busy" @click="trigger(event)">触发维护事件</el-button>
  </article>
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
