<script setup lang="ts">
import {ref,computed,onMounted} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {decodeField,encodeField} from './forms'
type Obj={id:string;kind:string;title:string;data:any;sources:string[];created_at:string}
const tabs=['项目','问题与证据','需求与规格','工程意图','变更与验证','效果评估']
const tab=ref(0), projects=ref<any[]>([]), project=ref(''), objects=ref<Obj[]>([]), skills=ref<any[]>([]), context=ref<any>({}), runs=ref<any[]>([])
const busy=ref(false),error=ref(''),llm=ref(false),mode=ref('manual')
const creating=ref(false),projectForm=ref({name:'',description:'',mode:'blank',repository:''})
const evidenceOpen=ref(false),evidenceForm=ref({title:'',type:'User Feedback',content:''})
const sourceIds=ref<string[]>([]),activeSkill=ref<any>(null),run=ref<any>(null),wizard=ref(false),fields=ref<Record<string,string>>({}),checks=ref<boolean[]>([]),step=ref(0)
const runtimeOpen=ref(false),runtimeForm=ref({title:'',verification_id:'',content:'',metrics:''})
const selectedIntent=ref(''),branch=ref(''),finalRefs=ref<Record<string,string>>({}),detail=ref<Obj|null>(null),traceOpen=ref(false),preview=ref<any>(null)
const repositoryPath=ref('')
const kindsByTab=[[],['Evidence','Problem','CandidateProblem'],['ChangeProposal','Requirement','Specification'],['EngineeringIntent'],['ChangeRecord','Verification','VerificationPlan'],['RuntimeEvidence','EngineeringEvaluation']]
const visible=computed(()=>objects.value.filter(o=>kindsByTab[tab.value]?.includes(o.kind)))
const current=computed(()=>projects.value.find(p=>p.id===project.value))
const specs=computed(()=>objects.value.filter(o=>o.kind==='Specification'))
const intents=computed(()=>objects.value.filter(o=>o.kind==='EngineeringIntent'))
const verifications=computed(()=>objects.value.filter(o=>o.kind==='Verification'))
const eligible=computed(()=>{
 const ids=activeSkill.value?.requires_sources||[]
 return objects.value.filter(o=>ids.includes(o.kind)||o.kind==='CandidateProblem'||o.kind==='Evidence')
})
const fieldEntries=computed(()=>Object.entries(activeSkill.value?.output_schema.properties||{}) as [string,any][])
const currentField=computed(()=>fieldEntries.value[step.value])
const label:Record<string,string>={Evidence:'原始证据',Problem:'已确认问题',CandidateProblem:'待确认新问题',ChangeProposal:'变更提案',Requirement:'需求',Specification:'规格',EngineeringIntent:'工程意图',ChangeRecord:'人工变更',Verification:'确定性验证',RuntimeEvidence:'运行证据',EngineeringEvaluation:'工程评估',Context:'项目理解',VerificationPlan:'检查计划'}
async function api(path:string,method='GET',body?:any){
 const res=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)})
 const value=await res.json()
 if(!res.ok)throw new Error(typeof value.detail==='string'?value.detail:JSON.stringify(value.detail))
 return value
}
async function act(fn:()=>Promise<void>){busy.value=true;error.value='';try{await fn()}catch(e){error.value=String((e as Error).message);ElMessage.error(error.value)}finally{busy.value=false}}
async function refresh(){
 projects.value=await api('/projects')
 if(project.value){
  [objects.value,context.value,runs.value]=await Promise.all([api('/projects/'+project.value+'/artifacts'),api('/projects/'+project.value+'/context'),api('/projects/'+project.value+'/runs')])
 }
}
async function chooseProject(){sourceIds.value=[];selectedIntent.value='';await act(refresh)}
async function createProject(){await act(async()=>{
 const p=await api('/projects','POST',projectForm.value);project.value=p.id;creating.value=false;await refresh();ElMessage.success('项目已创建；尚无正式分析结论')
})}
async function linkRepository(){await act(async()=>{await api('/projects/'+project.value+'/repository','POST',{repository:repositoryPath.value});await refresh()})}
async function saveEvidence(){await act(async()=>{
 await api('/projects/'+project.value+'/evidence','POST',evidenceForm.value);evidenceOpen.value=false;evidenceForm.value={title:'',type:'User Feedback',content:''};await refresh()
})}
function openSkill(id:string){
 activeSkill.value=skills.value.find(s=>s.id===id);run.value=null;fields.value={};sourceIds.value=[];checks.value=[];step.value=0;preview.value=null;wizard.value=true
}
async function beginSkill(){await act(async()=>{
 run.value=await api('/projects/'+project.value+'/runs','POST',{skill_id:activeSkill.value.id,sources:sourceIds.value,mode:mode.value})
 populateRun()
})}
function populateRun(){
 for(const [key,schema] of fieldEntries.value)fields.value[key]=encodeField(run.value.suggestion[key],schema)
 checks.value=activeSkill.value.checklist.map(()=>false)
}
function resumeRun(r:any){activeSkill.value=skills.value.find(s=>s.id===r.skill_id);run.value=r;sourceIds.value=r.sources;step.value=0;preview.value=null;populateRun();wizard.value=true}
async function finish(decision:string){await act(async()=>{
 const output=decision==='reject'?{}:Object.fromEntries(fieldEntries.value.map(([key,schema])=>[key,decodeField(fields.value[key]||'',schema)]))
 await api('/projects/'+project.value+'/runs/'+run.value.id+'/review','POST',{decision,output,checklist:checks.value})
 wizard.value=false;await refresh();ElMessage.success(decision==='accept'?'已人工确认并保存正式对象':'候选已拒绝，没有创建正式对象')
})}
async function showPreview(){await act(async()=>{preview.value=await api('/projects/'+project.value+'/evaluation-preview','POST',{skill_id:'outcome-evaluation',sources:sourceIds.value})})}
async function startChange(){await act(async()=>{
 await api('/projects/'+project.value+'/changes','POST',{intent_id:selectedIntent.value,branch:branch.value});await refresh()
})}
async function verifyChange(o:Obj){
 await ElMessageBox.confirm('将执行你在工程意图中确认的测试命令。测试在最终提交副本中运行，具有当前用户权限。继续？','执行真实验证',{confirmButtonText:'执行验证',cancelButtonText:'取消'}).catch(()=>{throw new Error('cancel')})
 await act(async()=>{await api('/projects/'+project.value+'/changes/'+o.id+'/verify','POST',{final_commit:finalRefs.value[o.id]||'HEAD',execute_tests:true});await refresh()})
}
async function saveRuntime(){await act(async()=>{
 const metrics=JSON.parse(runtimeForm.value.metrics)
 await api('/projects/'+project.value+'/runtime','POST',{...runtimeForm.value,metrics});runtimeOpen.value=false;await refresh()
})}
function sourceTitle(id:string){return objects.value.find(o=>o.id===id)?.title||id}
onMounted(()=>act(async()=>{const health=await api('/health');llm.value=health.llm_enabled;skills.value=await api('/skills');await refresh()}))
</script>

<template>
 <div class="shell">
  <aside>
   <div class="brand"><span class="brand-mark">IF</span><div>IntentFlow<small>ENGINEERING WORKBENCH</small></div></div>
   <div class="workspace-label">工作空间</div>
   <el-select v-model="project" placeholder="选择一个项目" @change="chooseProject" class="project-select" aria-label="选择项目">
    <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id"/>
   </el-select>
   <nav><button v-for="(t,i) in tabs" :key="t" :class="{active:tab===i}" @click="tab=i"><span class="nav-index">0{{i+1}}</span>{{t}}<span v-if="tab===i" class="nav-arrow">↗</span></button></nav>
   <div class="sidebar-footer"><span class="dot"></span> 独立运行 · 本地工作台<br><small>V0.2 / {{llm?'建议辅助可用':'无需大模型'}}</small></div>
  </aside>
  <main v-loading="busy">
   <header><div class="breadcrumb">工作台 <span>/</span> {{current?.name||'欢迎'}} <span>/</span> {{tabs[tab]}}</div><el-button :disabled="!project" @click="traceOpen=true">查看追溯链</el-button></header>
   <el-alert v-if="error" :title="error" type="error" show-icon @close="error=''"/>
   <section class="heading"><div><div class="eyebrow">EVIDENCE → INTENT → CHANGE</div><h1>{{tabs[tab]}}</h1><p>{{['从现场材料开始，建立可追溯的软件工程过程。','先记录发生了什么，再确认值得解决的问题。','从已确认的问题出发，定义可检验的需求与规格。','让每一次软件变更都有明确的目标、边界和证明。','在外部完成开发，在这里验证真实 Git 变更。','实现完成之后，用新的现场证据判断实际效果。'][tab]}}</p></div><el-button v-if="tab===0" type="primary" size="large" @click="creating=true">＋ 新建项目</el-button></section>
   <template v-if="tab===0">
    <div class="overview"><div><span>项目总数</span><strong>{{projects.length.toString().padStart(2,'0')}}</strong></div><div><span>已确认问题</span><strong>{{objects.filter(o=>o.kind==='Problem').length.toString().padStart(2,'0')}}</strong></div><div><span>工程意图</span><strong>{{intents.length.toString().padStart(2,'0')}}</strong></div><div><span>分析方法</span><strong>06</strong></div></div>
    <div v-if="!project" class="empty-state"><div class="empty-symbol">↗</div><h2>从一个真实问题的现场开始</h2><p>创建空白项目，导入已有 Git 仓库，或探索半成品教学案例。<br>所有工程结论由你分析、审阅和确认。</p><el-button type="primary" @click="creating=true">创建第一个项目</el-button><div class="method-line">原始材料 · 结构化分析 · 人工确认 · 确定性验证</div></div>
    <template v-else>
     <div class="panel"><div class="panel-title"><h2>{{current.name}}</h2><el-button type="primary" plain @click="openSkill('project-understanding')">理解项目</el-button></div><p>{{current.description||'尚未填写项目说明'}}</p><div class="repo-path">{{current.repository||'空白项目 · 尚未连接代码仓库'}}</div>
      <div v-if="!current.repository" class="actions"><el-input v-model="repositoryPath" placeholder="开发准备好后，填入 Git 仓库绝对路径" aria-label="连接仓库路径"/><el-button :disabled="!repositoryPath.trim()" @click="linkRepository">连接代码仓库</el-button></div>
      <el-collapse><el-collapse-item title="仓库结构、README 与 Git 历史"><pre>{{context.repository?.readme}}</pre><pre>{{context.repository?.files?.join('\n')}}</pre><pre>{{context.repository?.history}}</pre></el-collapse-item></el-collapse>
     </div>
     <div class="panel" v-if="runs.some(r=>r.status==='DRAFT')"><h2>继续分析</h2><button class="draft" v-for="r in runs.filter(r=>r.status==='DRAFT')" :key="r.id" @click="resumeRun(r)">{{skills.find(s=>s.id===r.skill_id)?.name}} <span>继续审阅 →</span></button></div>
     <div class="panel" v-for="o in objects.filter(o=>o.kind==='Context')" :key="o.id"><h3>已确认项目理解</h3><pre>{{JSON.stringify(o.data,null,2)}}</pre></div>
    </template>
   </template>
   <div v-else-if="!project" class="empty-state"><h2>请先创建或选择项目</h2><el-button @click="tab=0">前往项目</el-button></div>
   <template v-else>
    <div class="actions" v-if="tab===1"><el-button type="primary" @click="evidenceOpen=true">＋ 添加证据</el-button><el-button @click="openSkill('evidence-analysis')">分析证据</el-button></div>
    <div class="actions" v-if="tab===2"><el-button type="primary" :disabled="!objects.some(o=>o.kind==='Problem')" @click="openSkill('requirement-engineering')">从已确认问题形成规格</el-button><span>提案为 GO 时才生成需求与规格</span></div>
    <div v-if="tab===3" class="contract-layout"><div class="panel"><h2>Specification</h2><p v-if="!specs.length">先在「需求与规格」中确认规格。</p><el-collapse><el-collapse-item v-for="s in specs" :key="s.id" :title="s.title"><pre>{{JSON.stringify(s.data,null,2)}}</pre></el-collapse-item></el-collapse></div><div class="panel contract-note"><div class="eyebrow">ENGINEERING INTENT CONTRACT</div><h2>先约定，再改变</h2><p>目标 · 允许范围 · 保护范围<br>保护行为 · 不变量 · 验收 · 现场目标</p><el-button type="primary" :disabled="!specs.length" @click="openSkill('intent-design')">设计工程意图</el-button></div></div>
    <div v-if="tab===4" class="panel"><h2>Manual Change</h2><p>记录基线后，在自己的 IDE 或终端中修改并提交代码。返回工作台提交最终 commit。</p><div class="actions"><el-select v-model="selectedIntent" placeholder="选择已确认的工程意图" aria-label="变更工程意图"><el-option v-for="i in intents" :key="i.id" :label="i.title" :value="i.id"/></el-select><el-input v-model="branch" placeholder="可选：创建分支名（不切换）"/><el-button type="primary" :disabled="!selectedIntent" @click="startChange">开始软件变更</el-button><el-button @click="openSkill('change-verification')">检查方法</el-button></div><div class="repo-path">{{current.repository}}</div></div>
    <div class="actions" v-if="tab===5"><el-button type="primary" :disabled="!verifications.length" @click="runtimeOpen=true">＋ 录入运行证据</el-button><el-button :disabled="!objects.some(o=>o.kind==='RuntimeEvidence')" @click="openSkill('outcome-evaluation')">评估现场效果</el-button></div>
    <div v-if="!visible.length" class="empty-state compact"><h2>还没有{{tabs[tab]}}记录</h2><p>从上方操作开始。向导提供分析方法，确认后才保存正式对象。</p></div>
    <article class="artifact panel" v-for="o in visible" :key="o.id">
     <div class="panel-title"><div><span class="kind-label">{{label[o.kind]}}</span><h2>{{o.title}}</h2></div><el-tag v-if="o.data.status" :type="o.data.status==='REJECT'?'danger':'info'">{{o.data.status}}</el-tag><el-button @click="detail=o">查看详情</el-button></div>
     <p v-if="o.data.content" class="evidence-content">{{o.data.content}}</p>
     <p v-if="o.data.observation">{{o.data.observation}}</p>
     <div class="trace-links" v-if="o.sources.length">来源：<button v-for="s in o.sources" :key="s" @click="detail=objects.find(x=>x.id===s)||null">{{sourceTitle(s)}}</button></div>
     <div v-if="o.kind==='ChangeRecord'" class="change-section"><code>Baseline: {{o.data.baseline_commit}}</code><div v-if="o.data.status==='OPEN'" class="actions"><el-input v-model="finalRefs[o.id]" placeholder="最终提交 SHA 或 HEAD" :aria-label="'最终提交 '+o.id"/><el-button type="primary" @click="verifyChange(o).catch(()=>{})">提交变更进行验证</el-button></div></div>
     <div v-if="o.kind==='Verification'" class="verification-grid"><div>L1 范围<strong>{{o.data.L1.status}}</strong></div><div>L2 保护行为<strong>{{o.data.L2.every((r:any)=>r.exit_code===0)?'PASS':'REJECT'}}</strong></div><div>L3 意图达成<strong>{{o.data.L3.every((r:any)=>r.exit_code===0)?'PASS':'REJECT'}}</strong></div><div>L4 现场结果<strong>待评估</strong></div></div>
     <div v-if="o.kind==='EngineeringEvaluation'" class="verification-grid"><div>实现结果<strong>{{o.data.implementation_result}}</strong></div><div>现场结果<strong>{{o.data.field_outcome}}</strong></div><div>下一步<strong>{{o.data.recommended_action}}</strong></div></div>
    </article>
   </template>
  </main>
 </div>
 <el-dialog v-model="creating" title="创建项目" width="560px">
  <el-form label-position="top"><el-form-item label="创建方式"><el-radio-group v-model="projectForm.mode"><el-radio-button value="blank">空白项目</el-radio-button><el-radio-button value="git">已有 Git 项目</el-radio-button><el-radio-button value="case">教学案例</el-radio-button></el-radio-group></el-form-item><el-form-item label="项目名称"><el-input v-model="projectForm.name" aria-label="项目名称"/></el-form-item><el-form-item label="项目说明"><el-input v-model="projectForm.description" type="textarea"/></el-form-item><el-form-item v-if="projectForm.mode==='git'" label="仓库绝对路径"><el-input v-model="projectForm.repository" aria-label="仓库绝对路径"/></el-form-item><el-alert v-if="projectForm.mode==='case'" title="校园活动半成品：只导入代码、基础测试、Git 历史与原始材料。" :closable="false"/></el-form>
  <template #footer><el-button @click="creating=false">取消</el-button><el-button type="primary" :disabled="!projectForm.name.trim()" @click="createProject">创建项目</el-button></template>
 </el-dialog>
 <el-dialog v-model="evidenceOpen" title="添加原始证据" width="620px"><el-form label-position="top"><el-form-item label="证据标题"><el-input v-model="evidenceForm.title" aria-label="证据标题"/></el-form-item><el-form-item label="证据类型"><el-select v-model="evidenceForm.type"><el-option v-for="t in ['User Feedback','Runtime Log','Metric','Business Data','Interview','Document','Manual Observation']" :key="t" :value="t"/></el-select></el-form-item><el-form-item label="原始内容"><el-input v-model="evidenceForm.content" type="textarea" :rows="10" aria-label="原始内容"/></el-form-item></el-form><template #footer><el-button type="primary" @click="saveEvidence">保存证据</el-button></template></el-dialog>
 <el-dialog v-model="wizard" :title="activeSkill?.name+' · 分析向导'" width="900px" :close-on-click-modal="false">
  <template v-if="activeSkill">
   <p class="instructions">{{activeSkill.instructions}}</p>
   <template v-if="!run"><el-form label-position="top"><el-form-item label="选择本次分析的来源"><el-select v-model="sourceIds" multiple placeholder="选择来源记录" class="full" aria-label="分析来源"><el-option v-for="o in eligible" :key="o.id" :value="o.id" :label="label[o.kind]+' · '+o.title"/></el-select></el-form-item><el-radio-group v-model="mode"><el-radio value="manual">结构化向导（无 AI）</el-radio><el-radio value="llm" :disabled="!llm">LLM 建议（需明确配置）</el-radio></el-radio-group></el-form><el-button type="primary" @click="beginSkill">开始分析</el-button></template>
   <template v-else>
    <div class="wizard-columns"><div class="source-panel"><h3>来源材料</h3><el-collapse><el-collapse-item v-for="s in run.inputs.sources" :key="s.id" :title="label[s.kind]+' · '+s.title"><pre>{{JSON.stringify(s.data,null,2)}}</pre></el-collapse-item><el-collapse-item title="项目上下文"><pre>{{JSON.stringify(run.inputs.project_context,null,2)}}</pre></el-collapse-item></el-collapse></div>
     <div class="wizard-fields"><div class="step-label">步骤 {{step+1}} / {{fieldEntries.length+1}}</div>
      <template v-if="currentField"><h3>{{currentField[1].title}}</h3><el-select v-if="currentField[1].enum" v-model="fields[currentField[0]]" :aria-label="currentField[1].title"><el-option v-for="v in currentField[1].enum" :key="v" :value="v"/></el-select><el-input v-else v-model="fields[currentField[0]]" type="textarea" :rows="8" :aria-label="currentField[1].title"/><p class="hint">{{currentField[1].type==='array'?'每行填写一项；不自动填入工程答案。':'请结合左侧来源填写，并保留不确定性。'}}</p></template>
<template v-else><h3>人工审阅并确认</h3><p>以下内容将成为正式工程对象，请核对来源和约束。</p><pre>{{fields}}</pre><el-checkbox v-for="(c,i) in activeSkill.checklist" :key="c" v-model="checks[Number(i)]" class="review-check">{{c}}</el-checkbox><template v-if="activeSkill.id==='outcome-evaluation'"><el-button @click="showPreview">查看确定性指标对比</el-button><pre v-if="preview">{{JSON.stringify(preview,null,2)}}</pre></template></template>
      <div class="actions"><el-button :disabled="step===0" @click="step--">上一步</el-button><el-button v-if="currentField" type="primary" @click="step++">下一步</el-button><el-button v-else type="primary" :disabled="!checks.length||!checks.every(Boolean)" @click="finish('accept')">确认并保存</el-button><el-button @click="finish('reject')">拒绝候选</el-button></div>
     </div></div>
   </template>
  </template>
 </el-dialog>
 <el-dialog v-model="runtimeOpen" title="录入修改后的运行证据" width="620px"><el-form label-position="top"><el-form-item label="对应验证"><el-select v-model="runtimeForm.verification_id" aria-label="对应验证"><el-option v-for="v in verifications" :key="v.id" :label="v.title+' · '+v.id.slice(0,8)" :value="v.id"/></el-select></el-form-item><el-form-item label="运行证据标题"><el-input v-model="runtimeForm.title" aria-label="运行证据标题"/></el-form-item><el-form-item label="观察记录"><el-input v-model="runtimeForm.content" type="textarea" aria-label="观察记录"/></el-form-item><el-form-item label="指标 JSON"><el-input v-model="runtimeForm.metrics" type="textarea" :rows="5" placeholder='{"metric_name": 0}' aria-label="指标 JSON"/></el-form-item></el-form><template #footer><el-button type="primary" @click="saveRuntime">保存运行证据</el-button></template></el-dialog>
 <el-drawer :model-value="!!detail" @close="detail=null" :title="detail?.title" size="60%"><div v-if="detail"><p>{{label[detail.kind]}} · {{detail.created_at}}</p><pre>{{JSON.stringify(detail.data,null,2)}}</pre><h3>来源</h3><el-button v-for="s in detail.sources" :key="s" @click="detail=objects.find(o=>o.id===s)||null">{{sourceTitle(s)}}</el-button></div></el-drawer>
 <el-drawer v-model="traceOpen" title="项目追溯链" size="70%"><p>来源 → 正式对象。点击节点查看原始内容；所有对象保留创建时间和确认记录。</p><div class="trace-row" v-for="o in objects" :key="o.id"><div>{{o.sources.map(sourceTitle).join(' + ')||'原始输入'}}</div><span>→</span><button @click="detail=o">{{label[o.kind]}} · {{o.title}}</button></div></el-drawer>
</template>
