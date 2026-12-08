<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {ElMessage} from 'element-plus'
import {formatDateTime} from './presentation'
import {prototypeSteps as legacySteps,prototypeProgress} from './prototypeGuide'
import CodeChangeWorkspace from './CodeChangeWorkspace.vue'
import MarkdownContent from './MarkdownContent.vue'
import NaturalData from './NaturalData.vue'
import TeachingEvents from './TeachingEvents.vue'
import './property.css'
const props=defineProps<{projectId:string;stage:string;artifacts:any[]}>()
const emit=defineEmits<{(e:'changed'):void;(e:'navigate',stage:string):void;(e:'forked',id:string):void}>()
const state=ref<any>({actors:[],statuses:{},drafts:[],round:1,round_state:{rounds:[],completion:{checks:[]}}})
const busy=ref(false),error=ref(''),sessionId=ref(''),feedback=ref(''),materialId=ref(''),materialsOpen=ref(false)
const findings=ref(''),summary=ref(''),finalCommit=ref('HEAD'),prediction=ref(''),lastDetail=ref<any>(null)
const decisionData=ref<any>({options:[],materials:[]}),decisionOption=ref(''),decisionReason=ref(''),decisionMaterial=ref('')
const decisionFrom=ref(1),decisionTo=ref(1),decisionPreview=ref<any>(null),decisionChecked=ref(false),decisionRequest=ref('')
const decisionOpen=ref(false),decisionDetailsOpen=ref(false),decisionPrompted=ref('')
const decisionExtraRefs=ref<any[]>([]),decisionRefreshNeeded=ref(false)
const validity=ref<any[]>([])
const validityNames:Record<string,string>={VALID:'当前有效',RECONFIRM:'待重新确认',INVALID:'已失效',REPLACED:'已被替代'}
const citationStates:Record<string,string>={INCOMPLETE:'该条历史引用的定位信息不完整。',MISSING:'原材料不可用，保留当时保存的摘录。',FOREIGN:'引用属于其他项目，不显示其内容。'}
const action=ref({actor:'resident-a',ticket_id:'',title:'厨房漏水',location:'1栋201',assignee:'worker-a',at:540,contact_at:630,result:''})
const materials=computed(()=>props.artifacts.filter(a=>a.kind==='Evidence'&&a.data.teaching_round===state.value.round))
const material=computed(()=>materials.value.find(a=>a.id===materialId.value))
const sessions=computed(()=>state.value.drafts.filter((d:any)=>d.kind==='PROPERTY_PROTOTYPE').slice().reverse())
const session=computed(()=>sessions.value.find((d:any)=>d.id===sessionId.value))
const currentSession=computed(()=>!!session.value&&!!state.value.requirement_run_id&&session.value.content.requirement_run_id===state.value.requirement_run_id&&session.value.content.draft_hash===state.value.draft_hash&&!closed.value)
const roundItem=computed(()=>state.value.round_state.rounds.find((r:any)=>r.number===state.value.round))
const closed=computed(()=>roundItem.value?.status==='COMPLETED')
const hasDecision=computed(()=>!!state.value.contract?.option_id)
const decisionRelevant=computed(()=>state.value.round>=3&&(state.value.decision_workflow||hasDecision.value))
const canAdjustDecision=computed(()=>state.value.round===3&&!closed.value)
const role=computed(()=>state.value.actors.find((a:any)=>a.id===action.value.actor)?.role||'resident')
const tickets=computed(()=>(session.value?.content.state.tickets||[]).filter((t:any)=>role.value==='dispatcher'||(role.value==='resident'?t.owner===action.value.actor:t.assignee===action.value.actor)))
const selectedTicket=computed(()=>tickets.value.find((t:any)=>t.id===action.value.ticket_id))
const events=computed(()=>role.value==='resident'?['submit','view','close',...(state.value.round>=4?['cancel','reopen']:[])]:role.value==='dispatcher'?['accept','assign',...(state.value.contract?.option_id==='C'?['overdue']:[])]:['start',...(state.value.round>=3?['set_contact']:[]),...(state.value.contract?.option_id==='B'?['reschedule']:[]),'complete'])
const names:Record<string,string>={submit:'提交报修',accept:'受理',assign:'派单',start:'开始处理',complete:'提交维修结果',close:'居民确认',view:'查看',set_contact:'填写联系安排',cancel:'取消',reopen:'返修',reschedule:'带理由改约',overdue:'查询逾期复核名单'}
const actorName=(id:string)=>state.value.actors.find((a:any)=>a.id===id)?.name||'待分派'
const current=computed(()=>props.artifacts.filter(a=>a.current_iteration!==false&&a.current_result!==false&&a.status==='CONFIRMED'))
const change=computed(()=>[...current.value].reverse().find(a=>a.kind==='ChangeRecord'))
const verification=computed(()=>[...current.value].reverse().find(a=>a.kind==='Verification'))
const runtime=computed(()=>[...current.value].reverse().find(a=>a.kind==='RuntimeEvidence'&&a.data.source==='受控业务代码执行'))
const tutorTicket=computed(()=>session.value?.content.state.tickets.find((t:any)=>t.owner==='resident-a'))
const prototypeSteps=computed<any[]>(()=>session.value?.content.steps?.length?session.value.content.steps:legacySteps)
const tutorIndex=computed(()=>prototypeProgress(session.value?.content.events||[],tutorTicket.value?.id||'',prototypeSteps.value))
const tutor=computed(()=>prototypeSteps.value[tutorIndex.value])
async function api(path:string,method='GET',body?:any){const r=await fetch(`/api/projects/${props.projectId}/property${path}`,{method,headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});const v=await r.json();if(!r.ok)throw new Error(typeof v.detail==='string'?v.detail:'请核对输入');return v}
async function act(fn:()=>Promise<void>){if(busy.value)return;busy.value=true;error.value='';try{await fn()}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function reload(){const pid=props.projectId;const value=await api('');if(pid!==props.projectId)return;state.value=value;if(!sessions.value.some((s:any)=>s.id===sessionId.value))sessionId.value=sessions.value[0]?.id||'';if(value.round===3&&!closed.value)decisionData.value=await api('/decisions/options');if(value.round>=3)validity.value=(await api('/decisions/validity')).artifacts.filter((a:any)=>a.round===value.round);decisionRefreshNeeded.value=false;const prompt=pid+':'+value.round;if(value.round===3&&value.decision_workflow&&!hasDecision.value&&!closed.value&&decisionPrompted.value!==prompt){decisionPrompted.value=prompt;decisionOpen.value=true}}
function clearDecisionPreview(){decisionPreview.value=null;decisionChecked.value=false;decisionRequest.value=''}
watch([decisionOption,decisionReason,decisionMaterial,decisionFrom,decisionTo],clearDecisionPreview)
watch(decisionExtraRefs,clearDecisionPreview,{deep:true})
function openDecisionSelection(){if(!canAdjustDecision.value||busy.value||decisionRefreshNeeded.value)return;error.value='';clearDecisionPreview();if(hasDecision.value){const saved=state.value.decision_record,ref=saved?.evidence_refs?.[0];decisionOption.value=state.value.contract.option_id;decisionReason.value=saved?.reason||'';decisionMaterial.value=ref?.id||'';decisionFrom.value=ref?.line_from||1;decisionTo.value=ref?.line_to||1;decisionExtraRefs.value=saved?.evidence_refs?.slice(1)||[]}decisionDetailsOpen.value=false;decisionOpen.value=true}
function openDecisionRecovery(){if(busy.value)return;decisionOpen.value=false;decisionDetailsOpen.value=true;error.value=''}
function closeDecision(done:()=>void){if(!busy.value)done()}
async function previewDecision(){await act(async()=>{decisionPreview.value=await api('/decisions/preview','POST',{option_id:decisionOption.value,reason:decisionReason.value,evidence_refs:[{id:decisionMaterial.value,version:decisionData.value.materials.find((m:any)=>m.id===decisionMaterial.value)?.version,line_from:decisionFrom.value,line_to:decisionTo.value},...decisionExtraRefs.value.map(ref=>({id:ref.id,version:ref.version,line_from:ref.line_from,line_to:ref.line_to}))],expected_basis:decisionData.value.basis});decisionChecked.value=false;decisionRequest.value=crypto.randomUUID()})}
async function applyDecision(){await act(async()=>{const preview=decisionPreview.value;const result=await api(`/decisions/${preview.preview_id}/apply`,'POST',{confirmed:true,expected_basis:preview.basis,request_id:decisionRequest.value});decisionOpen.value=false;decisionDetailsOpen.value=false;clearDecisionPreview();state.value={...state.value,contract:preview.contract,decision_selection:{option_id:preview.option_id,decision_revision_id:result.decision_revision_id,contract_hash:result.contract_hash},decision_record:null};decisionRefreshNeeded.value=true;try{await reload();emit('changed');ElMessage.success('方案已生效，请按当前依据形成需求和工程成果；历史内容保留。')}catch{decisionRefreshNeeded.value=true;ElMessage.warning('方案已应用，但信息刷新失败。请刷新方案信息，不要重复应用。')}})}
async function refreshDecision(){await act(async()=>{await reload();emit('changed')})}
async function forkDecision(){await act(async()=>{const p=await api('/decisions/fork','POST',{confirmed:true,name:'联系安排方案副本'});emit('forked',p.id)})}
function showMaterial(id:string){materialId.value=id;materialsOpen.value=true}
async function refreshEventMaterials(){await reload();emit('changed')}
async function begin(){await act(async()=>{const d=await api('/prototypes','POST',{requirement_run_id:state.value.requirement_run_id});sessionId.value=d.id;await reload();feedback.value='体验已开始，请按本轮步骤预测并观察结果。';lastDetail.value=null})}
async function perform(event:string){await act(async()=>{const r=await api(`/prototypes/${sessionId.value}/actions`,'POST',{...action.value,event});feedback.value=(r.accepted?'操作成功：':'操作拒绝：')+r.reason;lastDetail.value=r.detail||null;await reload();if(event==='submit'&&r.accepted)action.value.ticket_id=r.session.content.state.tickets.at(-1).id;prediction.value=''})}
function tutorInput(){const step=tutor.value;if(!step)return;action.value={...action.value,actor:step.actor,ticket_id:step.ticket_id||tutorTicket.value?.id||'',title:step.title_input||'厨房漏水',location:step.location||'1栋201',assignee:step.assignee||'worker-a',at:step.at??540,contact_at:step.contact_at??630,result:step.result??(step.event==='complete'&&step.accepted?'更换阀门':'')}}
async function tutorAct(){if(!tutor.value||!prediction.value.trim())return;tutorInput();await perform(tutor.value.event)}
watch(tutor,()=>{tutorInput();prediction.value=''})
async function saveFindings(){await act(async()=>{await api(`/prototypes/${sessionId.value}/findings`,'POST',{findings:findings.value});await reload();ElMessage.success('发现已关联当前草稿；如修订需求请保存新草稿并重新体验。')})}
async function baseline(){await act(async()=>{await api('/baseline-check','POST',{confirmed:true});await reload()})}
async function upgradeGuide(){await act(async()=>{await api('/upgrade-guide','POST',{confirmed:true});await reload();emit('changed')})}
async function finalize(){if(!change.value)return;await act(async()=>{await api(`/changes/${change.value.id}/finalize`,'POST',{confirmed:true,final_commit:finalCommit.value||'HEAD'});await reload();emit('changed');ElMessage.success('最终提交已登记，可进入验证。')})}
async function run(){await act(async()=>{await api('/replay','POST',{confirmed:true});await reload();emit('changed');ElMessage.success('已保存当前提交的真实业务执行记录。')})}
async function closeRound(){await act(async()=>{await api('/rounds/close','POST',{confirmed:true,expected_round:state.value.round,summary:summary.value});await reload();emit('changed');ElMessage.success('本轮已结束并冻结证据。')})}
async function nextRound(){await act(async()=>{await api('/rounds/start-next','POST',{confirmed:true,expected_round:state.value.round});sessionId.value='';summary.value='';findings.value='';materialId.value='';materialsOpen.value=false;await reload();emit('changed');emit('navigate','project-context')})}
watch(session,()=>{findings.value=session.value?.content.findings||'';prediction.value=''})
watch(()=>props.artifacts,()=>{void reload().catch(e=>error.value=e.message)})
watch(()=>props.projectId,()=>{sessionId.value='';void reload().catch(e=>error.value=e.message)})
onMounted(()=>{void reload().catch(e=>error.value=e.message)})
defineExpose({showMaterial,finalize,reload})
</script>
<template>
<section class="property-case" v-loading="busy" aria-label="物业分轮实践">
 <el-alert v-if="error" :title="error" type="error" :closable="false"/>
 <article :class="stage==='project-context'?'property-brief':'property-round-context'"><div v-if="stage==='project-context'"><span class="case-label">青禾社区 · 第 {{state.round}} 轮</span><h2>{{roundItem?.title}}</h2><p v-if="state.round===1">完成提交、受理、派单、处理与居民确认。首轮围绕核心闭环组织需求、实现、测试和运行。</p><p v-else>继承上一轮结束版本，以本轮独立材料确定改进；以前的原始材料不自动加入当前输入。</p><p>{{state.contract?.goal}}</p></div><span v-else class="case-label">青禾社区 · 第 {{state.round}} 轮</span><div v-if="decisionRelevant" class="decision-summary"><template v-if="hasDecision"><b>{{state.round===4?'继承方案':'当前方案'}}：{{state.contract.option_id}}</b><el-button link type="primary" :disabled="busy||decisionRefreshNeeded" @click="decisionDetailsOpen=true;error=''">查看方案</el-button></template><template v-else><span>本轮方案尚未选择</span><el-button type="primary" :disabled="busy||!canAdjustDecision" @click="openDecisionSelection">选择本轮方案</el-button></template></div></article>
 <el-alert v-if="decisionRefreshNeeded" title="方案已应用，详情暂未刷新。请重试刷新信息，不要重复应用。" type="warning" :closable="false"><el-button :disabled="busy" @click="refreshDecision">刷新方案信息</el-button></el-alert>
 <el-alert v-if="closed" title="本轮已完成并冻结，可回看；下一轮须显式开启。" type="success" :closable="false"/>

 <details class="property-materials" :open="stage==='project-context'||stage==='problem-evidence'"><summary>第 {{state.round}} 轮资料室 · {{materials.length}} 项</summary><p>仅显示本轮资料。后续轮次资料在开启后释放。</p><div class="material-grid"><button v-for="m in materials" :key="m.id" @click="showMaterial(m.id)"><b>{{m.title}}</b><span>第 {{m.data.teaching_round}} 轮 · 阅读</span></button></div></details>
 <article v-if="stage==='problem-evidence'" class="property-card"><h3>检查本轮起始版本</h3><p>第 {{state.round}} 轮起点：{{state.contract?.stage_tasks?.[stage]}}。检查本轮新增验收与继承回归。</p><el-button :disabled="closed" @click="baseline">执行起始提交测试</el-button><details v-for="d in state.drafts.filter((d:any)=>d.kind==='PROPERTY_CHECK')" :key="d.id"><summary>{{formatDateTime(d.created_at)}} · {{d.content.exit_code===0?'执行通过':'存在失败或执行异常'}}</summary><pre>{{d.content.output}}</pre></details></article>
 <article v-if="stage==='specification'" class="property-card"><h3>需求草稿 → 角色体验 → 修订 → 正式确认</h3><p>先在需求表单保存草稿，再在这里体验；记录发现后回到表单确认。如修改了需求内容，需保存并按新版本重新体验。</p><el-button type="primary" :disabled="!state.requirement_run_id||closed" @click="begin">按当前草稿开始角色体验</el-button><p v-if="!state.requirement_run_id&&!current.some((a:any)=>a.kind==='Specification')">请先生成并保存未确认的需求草稿；已确认的需求可回看对应体验记录。</p>
  <label v-if="sessions.length" class="property-field">体验记录<select v-model="sessionId"><option v-for="s in sessions" :key="s.id" :value="s.id">{{formatDateTime(s.created_at)}} · {{s.content.events.length}} 次操作</option></select></label>
  <template v-if="session"><p>{{currentSession?'当前草稿体验':'历史体验记录'}}</p>
   <section v-if="currentSession&&tutor" class="prototype-tutor"><span>第 {{state.round}} 轮体验 {{tutorIndex+1}} / {{prototypeSteps.length}}</span><h4>{{tutor.title}}</h4><p>当前步骤身份：{{actorName(tutor.actor)}} · 工单：{{tutor.ticket_id||'提交后生成'}} · 预期{{tutor.accepted?'允许':'拒绝'}}</p><p>{{tutor.question}}</p><textarea v-model="prediction" rows="2" placeholder="先预测结果与理由"/><el-button :disabled="!prediction.trim()" @click="tutorAct">按预测执行本步</el-button></section>
   <details class="prototype-explore"><summary>自由探索与手动操作</summary><div class="property-form"><label>当前身份<select v-model="action.actor"><option v-for="a in state.actors" :key="a.id" :value="a.id">{{a.name}}</option></select></label><label>工单编号<input v-model="action.ticket_id"/></label><label>内容<input v-model="action.title"/></label><label>位置<input v-model="action.location"/></label><label v-if="role==='dispatcher'">指派<select v-model="action.assignee"><option value="worker-a">王师傅</option><option value="worker-b">赵师傅</option></select></label><label>处理结果、返修或改约理由<textarea v-model="action.result"/></label><label v-if="state.round>=3">业务时间<input v-model.number="action.at" type="number"/></label><label v-if="state.round>=3">联系安排（业务分钟）<input v-model.number="action.contact_at" type="number"/></label></div>
   <div class="property-actions"><el-button v-for="event in events" :key="event" :disabled="!currentSession" @click="perform(event)">{{names[event]}}</el-button></div></details><p role="status">{{feedback}}</p><article v-if="lastDetail" class="prototype-observation"><h4>本次详情返回</h4><NaturalData :value="lastDetail"/></article><p v-if="currentSession&&!tutor">本轮引导步骤已完成，请记录观察与修订理由。</p>
   <div class="property-table"><table><thead><tr><th>工单</th><th>内容</th><th>状态</th><th>负责人</th></tr></thead><tbody><tr v-for="t in tickets" :key="t.id"><td><button @click="action.ticket_id=t.id">{{t.id}}</button></td><td>{{t.title}}</td><td>{{state.statuses[t.status]}}</td><td>{{actorName(t.assignee)}}</td></tr></tbody></table></div><p v-if="selectedTicket">{{selectedTicket.location}} · {{selectedTicket.result||'尚无维修结果'}}</p>
   <details><summary>角色模拟操作记录</summary><ol><li v-for="(e,i) in session.content.events" :key="i">{{actorName(e.actor)}} · {{names[e.event]}} · {{e.accepted?'接受':e.reason}}</li></ol></details>
   <label class="property-field">体验发现及需求修订/保留理由<textarea v-model="findings" rows="4" placeholder="至少10字，说明观察、差异、修改或保留理由"/></label><el-button :disabled="!currentSession||findings.trim().length<10" @click="saveFindings">保存本版体验发现</el-button><p>回到“继续审阅草稿”核对内容与检查项，再正式确认需求。</p>
  </template>
 </article>
 <TeachingEvents v-if="state.round===4&&hasDecision" :project-id="projectId" :closed="closed" :work-key="artifacts.filter(item=>item.kind==='ChangeRecord').map(item=>item.id+item.data.final_commit).join()" @changed="refreshEventMaterials" @material="showMaterial"/>
 <article v-if="stage==='engineering-intent'" class="property-card"><h3>把需求落实到模块与测试</h3><p v-if="state.round===1">首轮实现 round1_tasks.py 的建立工单、人工派单和保存维修结果。基础权限、状态、保存模块和既有验收测试保持保护。</p><p>{{state.contract?.task}}</p><ul><li v-for="group in state.contract?.test_groups||[]" :key="group.title">{{group.title}}：{{group.pattern}}</li></ul></article>
 <article v-if="stage==='software-change'" class="property-card"><h3>完成实现并登记最终提交</h3><p>记录基线后，可在下方查看参考方案、请求模型修改或手动编辑，审阅后应用并创建提交。</p><p>本项目案例仓库：</p><pre>{{state.repository_path}}</pre><p v-if="change">基线：{{change.data.baseline_commit}}</p><CodeChangeWorkspace v-if="change&&!closed" :project-id="projectId" :round="state.round" @changed="emit('changed')"/><label class="property-field">最终提交<input v-model="finalCommit" placeholder="HEAD 或提交编号"/></label><el-button type="primary" :disabled="!change||closed" @click="finalize">登记最终提交</el-button><p v-if="change?.data.implementation_submitted">已登记：{{change.data.final_commit}}。仍需实际验证。</p><el-button :disabled="!change?.data.implementation_submitted" @click="emit('navigate','verification')">进入验证与复验</el-button></article>
 <article v-if="stage==='verification'" class="property-card"><h3>验证当前提交</h3><p>执行本轮验收及已释放回归，保留失败。修改后重新提交、登记最终提交并复验；未运行、失败和未知分别显示。</p><p>本轮结果：{{verification?verification.data.status==='PASS'?'通过':'未通过':'未运行验收'}}</p><el-button @click="emit('navigate','software-change')">返回代码变更</el-button></article>
 <article v-if="stage==='runtime-outcome'" class="property-card"><h3>运行当前提交的业务代码</h3><p>在固定提交的临时副本执行跨角色流程、必要拒绝、保存恢复及当前轮次场景，输出由执行产生。此记录与内置角色原型分开。</p><el-button type="primary" :disabled="verification?.data.status!=='PASS'||closed" @click="run">执行并保存业务运行记录</el-button><template v-if="runtime"><p>提交：{{runtime.data.code_commit}} · {{formatDateTime(runtime.created_at)}}</p><NaturalData :value="runtime.data.metrics"/><div class="property-table"><table><thead><tr><th>工单编号</th><th>身份</th><th>动作</th><th>执行结果</th></tr></thead><tbody><tr v-for="(row,i) in [...(runtime.data.after.trace||[]),...(runtime.data.after.round_trace||[])]" :key="i"><td>{{row.ticket_id||(row.event==='overdue'?(row.ticket_ids?.join('、')||'名单为空'):'未建立工单')}}</td><td>{{actorName(row.actor)}}</td><td>{{names[row.event]||row.event}}</td><td>{{row.rejected?row.reason:row.event==='overdue'?`业务分钟 ${row.at} · ${row.ticket_ids?.length||0} 项待人工复核`:state.statuses[row.status]||'已读取'}}</td></tr></tbody></table></div><details><summary>查看实际操作轨迹及限制</summary><NaturalData :value="runtime.data.after"/></details></template></article>
 <article v-if="stage==='next-change'||closed" class="property-card"><h3>复盘并结束第 {{state.round}} 轮</h3><ul><li v-for="check in state.round_state.completion.checks" :key="check.id">{{check.passed?'已满足':'未满足'}} · {{check.label}}</li></ul><label v-if="!closed" class="property-field">成果、证据、限制和遗留问题<textarea v-model="summary" rows="5" placeholder="至少20字，说明成果、证据、限制与后续计划"/></label><p v-else>{{roundItem?.summary}}</p><el-button v-if="!closed" type="primary" :disabled="!state.round_state.completion.ready||summary.trim().length<20" @click="closeRound">确认总结并结束本轮</el-button><el-button v-if="closed&&state.round<4" type="primary" @click="nextRound">开启第 {{state.round+1}} 轮并释放材料</el-button><p v-if="closed&&state.round===4">四轮教学任务已完成，可回看各轮成果与后续计划。</p></article>
</section>
<el-dialog v-model="decisionOpen" title="选择第三轮联系安排方案" class="decision-dialog" width="min(1120px,96vw)" top="5vh" :close-on-click-modal="false" :close-on-press-escape="!busy" :show-close="!busy" :before-close="closeDecision">
 <section class="property-case decision-workspace" v-loading="busy">
  <el-alert v-if="error" :title="error" type="error" :closable="false"/>
  <h3>比较本轮联系安排方案</h3><p>先阅读本轮材料，比较投入与取舍，预览后明确应用。应用前不能形成正式工程成果。</p>
  <p v-if="hasDecision">正在调整方案 {{state.contract.option_id}}。请重新核对理由和下方材料引用；应用后旧候选及体验需要重新核对。已有学生代码时，应保留当前项目并创建第二轮快照副本。</p>
  <div class="property-options"><div v-for="o in decisionData.options" :key="o.id"><label class="decision-choice"><input v-model="decisionOption" type="radio" name="contact-plan" :value="o.id" :disabled="busy" :aria-label="`方案${o.id} ${o.title}`"/><b>{{o.id}} · {{o.title}}</b></label><p>{{o.goal}}</p><p>{{o.tradeoff}}</p><small>第四轮：{{o.maintenance}}</small></div></div>
  <label class="property-field">选择理由<textarea v-model="decisionReason" :disabled="busy" rows="3" placeholder="结合材料说明需求、投入和取舍，至少10字"/></label>
  <label class="property-field">方案依据材料<select v-model="decisionMaterial" :disabled="busy" aria-label="方案依据材料"><option value="">请选择材料</option><option v-for="m in decisionData.materials" :key="m.id" :value="m.id">{{m.title}} · {{m.version}}</option></select></label>
  <div class="property-form"><label>引用起始行<input v-model.number="decisionFrom" :disabled="busy" type="number" min="1"/></label><label>引用结束行<input v-model.number="decisionTo" :disabled="busy" type="number" min="1"/></label></div>
  <section v-if="decisionExtraRefs.length" class="decision-extra-references"><h4>保留的其他依据</h4><p>这些已保存依据会一并保留。需要删去时请逐项操作。</p><article v-for="(ref,index) in decisionExtraRefs" :key="index" class="decision-citation"><b>{{ref.title}} · {{ref.version}}</b><p>第 {{ref.line_from}}—{{ref.line_to}} 行</p><p v-if="citationStates[ref.source_status]">{{citationStates[ref.source_status]}}</p><el-button :disabled="busy" :aria-label="`删除其他依据 ${index+1}`" @click="decisionExtraRefs.splice(index,1)">删除该依据</el-button></article></section>
  <el-button :disabled="busy||!decisionOption||decisionReason.trim().length<10||!decisionMaterial" @click="previewDecision">预览方案后果</el-button>
  <section v-if="decisionPreview" class="decision-preview"><h4>尚未应用的方案后果</h4><p>{{decisionPreview.display_task}}</p><p>允许修改：{{decisionPreview.contract.allowed_scope.join('、')}}</p><p>保护范围：{{decisionPreview.contract.protected_scope.join('、')}}</p><p>专属资源：{{decisionPreview.files.join('、')||'保留公共验收，无额外测试文件'}}</p><p>第四轮任务：{{decisionPreview.contract.maintenance}}</p><p>确认后形成新的工程依据，旧候选及体验需要重新核对。已有学生代码时，请创建第二轮快照副本。</p><label class="decision-choice"><input v-model="decisionChecked" :disabled="busy" type="checkbox"/>已核对方案范围、投入及后续维护任务</label><el-button type="primary" :disabled="busy||!decisionChecked" @click="applyDecision">确认并应用方案</el-button></section>
 </section>
 <template #footer><el-button :disabled="busy" @click="openDecisionRecovery">查看恢复选项</el-button><el-button :disabled="busy" @click="decisionOpen=false">{{hasDecision?'取消调整':'稍后选择'}}</el-button></template>
</el-dialog>
<el-dialog v-model="decisionDetailsOpen" title="当前方案详情" class="decision-dialog" width="min(900px,96vw)" top="5vh" :close-on-click-modal="false" :close-on-press-escape="!busy" :show-close="!busy" :before-close="closeDecision">
 <section class="property-case decision-details" v-loading="busy">
  <el-alert v-if="error" :title="error" type="error" :closable="false"/>
  <h3 v-if="hasDecision">方案 {{state.contract?.option_id}} · {{state.contract?.title}}</h3><template v-else><h3>第三轮方案恢复选项</h3><p>尚未应用方案。若已有学生代码修改，请保留当前项目，从第二轮冻结快照创建方案副本后再比较。</p></template>
  <p>{{state.contract?.goal}}</p>
  <template v-if="state.decision_record"><h4>选择理由</h4><p>{{state.decision_record.reason||'该记录未保存选择理由'}}</p><p>应用时间：{{formatDateTime(state.decision_record.applied_at)}}</p><h4>当时引用的材料</h4><p v-if="!state.decision_record.evidence_refs.length">该记录未保存材料引用。</p><article v-for="(ref,index) in state.decision_record.evidence_refs" :key="index" class="decision-citation"><b>{{ref.title}}<template v-if="ref.version"> · {{ref.version}}</template></b><p v-if="ref.line_from&&ref.line_to">{{ref.origin}} · 第 {{ref.line_from}}—{{ref.line_to}} 行</p><p v-if="citationStates[ref.source_status]">{{citationStates[ref.source_status]}}</p><blockquote v-if="ref.excerpt">{{ref.excerpt}}</blockquote></article></template>
  <el-alert v-else-if="hasDecision" title="未找到该次方案的理由和引用记录，以下仅展示现有方案范围。" type="info" :closable="false"/>
  <h4>当前工程范围</h4><p>本轮任务：{{state.contract?.task}}</p><p>允许修改：{{state.contract?.allowed_scope?.join('、')}}</p><p>保护范围：{{state.contract?.protected_scope?.join('、')}}</p><h4>第四轮维护要求</h4><p>{{state.contract?.maintenance}}</p>
  <details v-if="validity.length"><summary>查看成果适用状态及原因</summary><ul><li v-for="a in validity" :key="a.id">{{a.title}} · {{validityNames[a.state]}}：{{a.reason}}</li></ul></details>
 </section>
 <template #footer><el-button v-if="canAdjustDecision" :disabled="busy||decisionRefreshNeeded" @click="openDecisionSelection">{{hasDecision?'调整方案':'返回方案选择'}}</el-button><el-button v-if="canAdjustDecision" :disabled="busy||decisionRefreshNeeded" @click="forkDecision">从第二轮快照创建方案副本</el-button><el-button :disabled="busy" @click="decisionDetailsOpen=false">关闭详情</el-button></template>
</el-dialog>
<el-drawer v-model="materialsOpen" :title="material?.title||'本轮材料'" size="min(760px,96vw)"><p>第 {{state.round}} 轮 · {{material?.data.source_label||'人工提供'}} · {{material?.data.material_version}}</p><MarkdownContent :source="material?.data.content||''"/></el-drawer>
</template>
