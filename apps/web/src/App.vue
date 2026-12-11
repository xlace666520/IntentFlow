<script setup lang="ts">
import {computed,onMounted,onBeforeUnmount,ref,watch,nextTick} from 'vue'
import {version as appVersion} from '../package.json'
import {ElMessage,ElMessageBox} from 'element-plus'
import {readApiResponse} from './apiResponse'
import {decodeField,needsValue,editableFields,restoreFields,supplementFields,undoSupplement,commandErrors} from './forms'
import EngineeringWorkspace from './EngineeringWorkspace.vue'
import HomeLanding from './home/HomeLanding.vue'
import HomeTeachingFramework from './home/HomeTeachingFramework.vue'
import CampusCasePanel from './CampusCasePanel.vue'
import PropertyCasePanel from './PropertyCasePanel.vue'
import LearningWorkspace from './LearningWorkspace.vue'
import LearningTimeline from './LearningTimeline.vue'
import LearningGuide from './LearningGuide.vue'
import AISettings from './AISettings.vue'
import PracticeCaseShowcase from './PracticeCaseShowcase.vue'
import WorkspaceCoreVisual from './WorkspaceCoreVisual.vue'
import {practiceCases} from './practiceCases'
import {stages,areas,stageForArea} from './journey'
import {formatDateTime,stageGuidance} from './presentation'
import NumberEntries from './NumberEntries.vue'
import MarkdownContent from './MarkdownContent.vue'
import MaterialDocument from './MaterialDocument.vue'
import NaturalData from './NaturalData.vue'
import {naturalScalar} from './naturalData'
import AgentRunTrace from './AgentRunTrace.vue'
import ProjectCreateDialog from './ProjectCreateDialog.vue'
import StageReviewDialog from './StageReviewDialog.vue'
import {readSession,writeSession,removeSession,removeProjectSession} from './session'
import {iterationReading,propertyIterationGoals,requiredIterations} from './agile'
import {homeProjects,readSidebarCollapsed,writeSidebarCollapsed} from './uiLayout'
const sidebarCollapsed=ref(false),projectSelect=ref<any>(null)
function browserStorage(){try{return window.localStorage}catch{return null}}
function toggleSidebar(){sidebarCollapsed.value=!sidebarCollapsed.value;writeSidebarCollapsed(browserStorage(),sidebarCollapsed.value)}
async function expandSidebar(focusProject=false){sidebarCollapsed.value=false;writeSidebarCollapsed(browserStorage(),false);if(focusProject){await nextTick();projectSelect.value?.focus?.()}}
const propertyPanel=ref<InstanceType<typeof PropertyCasePanel>|null>(null)
const campusPanel=ref<InstanceType<typeof CampusCasePanel>|null>(null)
const teachingPanel=computed(()=>propertyPanel.value||campusPanel.value)
const currentArea=ref('rules'),engineeringTrace=ref<any>({objects:[],relations:[],history:[],events:[]})
const hasEngineering=computed(()=>engineeringTrace.value.objects.length>0)
const activeAreas=computed(()=>areas[activeStep.value]||[])
const analysisTitle=computed(()=>({'specification':'需求分析记录','engineering-intent':'修改范围与验收约定','software-change':'代码变更与最终提交','verification':'范围与测试验证','runtime-outcome':'效果评估记录'} as any)[activeStep.value]||stages[activeStep.value])
function followStage(){currentArea.value=(areas[activeStep.value]||['rules'])[0]}
async function navigateEngineering(area:string){const step=stageForArea(area);currentArea.value=area;if(step!==activeStep.value){activeStep.value=step;await act(loadInput)}}
async function selectEngineeringProject(id:string){projectId.value=id;activeStep.value='specification';currentArea.value='rules';await act(refresh)}

type Artifact={id:string;kind:string;title:string;data:any;sources:string[];workflow_step:string;status:string;created_at:string;current_iteration?:boolean;current_result?:boolean}
const projects=ref<any[]>([]),projectId=ref(''),showAllProjects=ref(false),artifacts=ref<Artifact[]>([]),workflow=ref<any>({steps:[]}),assembled=ref<any>({sources:[],missing:[]})
watch(projectId,(id,oldId)=>{if(oldId){writeSession(`evidence:${oldId}`,evidenceForm.value);writeSession(`runtime:${oldId}`,runtimeForm.value)}engineeringTrace.value={objects:[],relations:[],history:[],events:[]};artifacts.value=[];workflow.value={steps:[]};assembled.value={sources:[],missing:[]};runs.value=[];suggestions.value=[];evidenceForm.value=readSession<typeof evidenceForm.value>(`evidence:${id}`)||{title:'',type:'User Feedback',content:''};runtimeForm.value=readSession<typeof runtimeForm.value>(`runtime:${id}`)||{title:'',verification_id:'',content:'',metrics:'{}'}})
const workspaceRequested=ref(false)
const showLanding=computed(()=>!projectId.value&&!workspaceRequested.value)
function openWorkspace(){workspaceRequested.value=true}
const workspaceCore=ref<InstanceType<typeof WorkspaceCoreVisual>|null>(null)
let workspacePointerFrame = 0
function moveWorkspaceCore(event:PointerEvent){
 if(event.pointerType!=='mouse'||window.matchMedia('(prefers-reduced-motion: reduce)').matches)return
 const hero=event.currentTarget as HTMLElement
 cancelAnimationFrame(workspacePointerFrame)
 workspacePointerFrame=requestAnimationFrame(()=>{
  const bounds=hero.getBoundingClientRect()
  if(!bounds.width||!bounds.height)return
  const x=Math.max(0,Math.min(event.clientX-bounds.left,bounds.width))
  const y=Math.max(0,Math.min(event.clientY-bounds.top,bounds.height))
  const horizontal=x/bounds.width*2-1
  const vertical=y/bounds.height*2-1
  workspaceCore.value?.setPointer(horizontal,vertical)
 })
}
function resetWorkspaceCore(){
 cancelAnimationFrame(workspacePointerFrame)
 workspaceCore.value?.setPointer(0,0)
}
onBeforeUnmount(()=>cancelAnimationFrame(workspacePointerFrame))
function returnHome(){
 removeSession('location')
 projectId.value=''
 workspaceRequested.value=false
}
function afterViewEnter(){
 window.scrollTo({top:0,left:0,behavior:'instant'})
 requestAnimationFrame(()=>document.getElementById('workspace-main')?.focus({preventScroll:true}))
}
const skills=ref<any[]>([]),runs=ref<any[]>([]),suggestions=ref<any[]>([]),busy=ref(false),error=ref(''),agentPending=ref(false)
const activeStep=ref('project-context'),selectedIteration=ref(1),creating=ref(false),evidenceOpen=ref(false),runtimeOpen=ref(false),reviewOpen=ref(false),traceOpen=ref(false)
const guideOpen=ref(false),aiSettingsOpen=ref(false),aiTargetId=ref('')
const aiTarget=computed(()=>projects.value.find(p=>p.id===aiTargetId.value))
const aiDraft=computed(()=>({enabled:createForm.value.ai_enabled,provider:createForm.value.ai_provider,model:createForm.value.ai_model,endpoint:createForm.value.ai_endpoint,api_key:createForm.value.api_key}))
watch(projectId,()=>{aiSettingsOpen.value=false})
const deletionOpen=ref(false),deleting=ref(false),deletionError=ref(''),deletionTarget=ref<{id:string;name:string}|null>(null)
watch(projectId,()=>{selectedIteration.value=1;previewMaterials.value=[];previewSnapshot.value=null})
const run=ref<any>(null),skill=ref<any>(null),fields=ref<Record<string,string>>({}),checks=ref<boolean[]>([])
const referenceFilled=ref<string[]>([])
const referenceValues=ref<Record<string,string>>({})
const draftRevision=ref(0),reviewValidation=ref<any[]>([]),showCompleted=ref(false)
const stageCompleted=computed(()=>definition.value?.status==='completed')
const completedStageArtifacts=computed(()=>artifacts.value.filter(a=>a.workflow_step===activeStep.value&&a.current_iteration!==false&&a.current_result!==false))
const finalRef=ref(''),aiTest=ref(''),projectDescription=ref(''),createForm=ref({name:'',description:'',mode:'property',repository:'',branch:'',base_commit:'',problem_statement:'',raw_materials:'',manifest_path:'',iteration_count:4,iteration_length_weeks:2,iteration_goals:[...propertyIterationGoals],ai_enabled:false,ai_provider:'bigmodel',ai_model:'',ai_endpoint:'',api_key:''})
const aiProviders=ref<{id:string;name:string;models:string[];default_model:string;custom_endpoint?:boolean}[]>([])
const evidenceForm=ref({title:'',type:'User Feedback',content:''}),runtimeForm=ref({title:'',verification_id:'',content:'',metrics:'{}'})
watch(evidenceForm,value=>{if(projectId.value)writeSession(`evidence:${projectId.value}`,value)},{deep:true,flush:'sync'})
watch(runtimeForm,value=>{if(projectId.value)writeSession(`runtime:${projectId.value}`,value)},{deep:true,flush:'sync'})
const project=computed(()=>projects.value.find(p=>p.id===projectId.value)),definition=computed(()=>workflow.value.steps?.find((s:any)=>s.id===activeStep.value))
const aiStatus=computed(()=>project.value?(project.value.details?.ai?.enabled?'已启用':'手工模式'):'配置与测试')
const aiStageAvailable=computed(()=>['project-context','problem-evidence','specification','engineering-intent'].includes(activeStep.value)
 || (activeStep.value==='runtime-outcome'&&!!latest('RuntimeEvidence')))
const visibleHomeProjects=computed(()=>homeProjects(projects.value,showAllProjects.value))
const latest=(kind:string)=>[...artifacts.value].reverse().find(o=>o.kind===kind&&o.current_iteration!==false)
const openChange=computed(()=>[...artifacts.value].reverse().find(o=>o.kind==='ChangeRecord'&&o.data.status==='OPEN'&&o.current_iteration!==false))
const fieldEntries=computed(()=>editableFields(skill.value?.output_schema))
const walkthroughInputs=computed(()=>{
 const inputs=run.value?.inputs||{},context=inputs.project_context||{}
 return {project_context:{project:{description:context.project?.description},repository:{readme:context.repository?.readme},case_contract:{round:context.case_contract?.round}},sources:(inputs.sources||[]).filter((item:any)=>typeof item.data?.content==='string').map((item:any)=>({title:item.title,data:{content:item.data.content}}))}
})
const candidate=computed(()=>suggestions.value.find(s=>s.skill_run_id===run.value?.id))
const isProperty=computed(()=>project.value?.details?.example_kind==='property-management')
const isCampus=computed(()=>project.value?.details?.case_id==='campus-enrollment')
const teachingMode=computed(()=>isProperty.value||isCampus.value||project.value?.details?.teaching_mode===true)
const caseRoute=computed(()=>isProperty.value?'property':'case')
const exampleProject=computed(()=>[...projects.value].reverse().find(p=>p.details?.example_kind==='property-management'))
const isExample=computed(()=>project.value?.details?.dataset_name==='intentflow-examples'&&project.value?.details?.instance_id==='campus-activity-001')
const caseBrief=computed(()=>isProperty.value?practiceCases.property:isExample.value?practiceCases.campus:undefined)
const agilePlan=computed(()=>project.value?.details?.agile)
const plannedIterations=computed(()=>agilePlan.value?.iterations||requiredIterations.map(item=>({...item,length_weeks:2})))
const projectRound=computed(()=>agilePlan.value?.current_iteration||1)
const learningMaterialsKey=computed(()=>artifacts.value.filter(item=>item.kind==='Evidence').map(item=>item.id).join(','))
watch(()=>project.value?.details?.teaching_round,(number,old)=>{if(number)selectedIteration.value=number;if(number&&old!==undefined&&number!==old){previewMaterials.value=[];previewSnapshot.value=null;activeStep.value='project-context';evidenceForm.value={title:'',type:'User Feedback',content:''};runtimeForm.value={title:'',verification_id:'',content:'',metrics:'{}'};void loadInput()}},{flush:'post'})
const selectedIterationPlan=computed(()=>plannedIterations.value.find((item:any)=>item.number===selectedIteration.value)||plannedIterations.value[0])
const previewMaterials=ref<any[]>([]),previewSnapshot=ref<any>(null)
const selectedReading=computed(()=>teachingMode.value?{focus:[selectedIterationPlan.value?.goal||''],propertyFiles:[]}:iterationReading[selectedIteration.value]||{focus:['根据上一轮的反馈和证据，确定可验证的改进目标。'],propertyFiles:[]})
const iterationMaterials=computed(()=>{
 const evidence=selectedIteration.value===(agilePlan.value?.current_iteration||1)?artifacts.value.filter(item=>item.kind==='Evidence'):previewMaterials.value
 if(!teachingMode.value)return evidence
 return evidence.filter(item=>item.data?.teaching_round===selectedIteration.value)
})
const completedCount=computed(()=>workflow.value.steps?.filter((s:any)=>s.status==='completed').length||0)
const progressPercent=computed(()=>Math.round(completedCount.value/8*100))
const labels:Record<string,string>={Context:'正式项目上下文',Problem:'正式问题',Specification:'正式需求规格',EngineeringIntent:'正式工程意图',ChangeRecord:'变更记录',Verification:'验证结果',RuntimeEvidence:'运行证据',EngineeringEvaluation:'工程评估',Evidence:'原始证据',CandidateProblem:'候选问题',ChangeProposal:'变更提案',Requirement:'需求'}
const sourceTypes:Record<string,string>={blank:'空白项目',git:'版本库项目',benchmark:'基准案例',case:'教学案例'}
const statusNames:Record<string,string>={GENERATED:'已生成',ACCEPTED:'已接受',EDITED:'已编辑',REJECTED:'已拒绝',CONFIRMED:'已确认',PASS:'通过',WARNING:'警告',OPEN:'待完成',VERIFIED:'已验证'}
const evidenceTypes=[{value:'User Feedback',label:'用户反馈'},{value:'Runtime Log',label:'运行日志'},{value:'Metric',label:'指标'},{value:'Business Data',label:'业务数据'},{value:'Issue',label:'问题单'},{value:'Document',label:'文档'},{value:'Observation',label:'现场观察'}]
const skillNames:Record<string,string>={'project-understanding':'项目理解方法','evidence-analysis':'证据分析方法','requirement-engineering':'需求工程方法','intent-design':'工程意图设计方法','outcome-evaluation':'效果评估方法'}
const providerNames:Record<string,string>={bigmodel:'智谱智能服务',siliconflow:'硅基流动智能服务'}
const sourceListNames=(items:any[]|undefined)=>items?.map((item:string)=>labels[item]||naturalScalar(item)).join('、')||'无'
const guideText:Record<string,{goal:string;how:string;result:string}>={
 'project-context':{goal:'了解项目的用户、目标与边界',how:'查看项目说明和现有材料，写清主要用户、业务流程与本轮范围。启用智能辅助时，可在草稿基础上核对和修改。',result:'确认后自动解锁“问题与证据”。'},
 'problem-evidence':{goal:'从已有材料中确认真正的问题',how:'点击“开始问题分析”，重点核对问题是否有证据支持、影响了谁，以及还缺什么信息。',result:'继续明确需求与验收标准。'},
 'specification':{goal:'把问题转成可验收的需求',how:'检查功能需求、业务规则和成功标准，确认提案决策为“通过”后提交。',result:'继续核对设计、修改范围和验证方法。'},
 'engineering-intent':{goal:'限定代码变更的边界和验收方法',how:'核对允许修改的文件、禁止修改的文件、必须保持的条件和测试命令。',result:'确认后即可记录修改前的代码版本。'},
 'software-change':{goal:'完成并提交本轮实现',how:'先记录基线，再完成代码和测试，提交后登记最终版本。',result:'登记最终提交后进入验证。'},
 'verification':{goal:'验证修改范围、保护行为和验收标准',how:'示例项目先点击“一键应用演示修复”，再点击“执行确定性验证”；普通项目请先在外部开发工具中提交代码。',result:'通过后即可录入修改后的运行证据。'},
 'runtime-outcome':{goal:'比较修改前后的真实效果',how:'先录入变更后的观察和指标，再让系统评估目标是否达到。',result:'最后由你决定结束、继续观察、调整或回退到上一版本。'},
 'next-change':{goal:'回顾本轮结果，确定后续改进',how:'可打开全过程追溯查看每个正式结论来自哪些证据。',result:'如需继续改进，可返回问题与证据开始下一轮。'},
}
const lesson=computed(()=>stageGuidance[activeStep.value])
const canAct=computed(()=>project.value?.details?.teaching_round_status==='COMPLETED'?false:assembled.value.ready||(activeStep.value==='runtime-outcome'&&!!latest('Verification')&&!latest('RuntimeEvidence')))
function stageStatus(s:any){
 const taskIds:Record<string,string[]>={'specification':['rules','prototype'],'engineering-intent':['architecture'],'software-change':['change'],'verification':['verify'],'runtime-outcome':['outcome']}
 const tasks=(engineeringTrace.value.tasks||[]).filter((t:any)=>(taskIds[s.id]||[]).includes(t.id))
 if(!teachingMode.value&&hasEngineering.value&&tasks.length){if(tasks.every((t:any)=>t.state==='已完成'))return '已有成果';if(tasks.some((t:any)=>t.state==='待复验'))return '需要复验';return tasks.some((t:any)=>t.state==='可开始')?'有待办任务':'待前序成果'}
 return s.status==='completed'?'已完成约定成果':s.status==='blocked'?'待补充资料':'可开始'
}
const guide=computed(()=>{
 const base=guideText[activeStep.value]||guideText['project-context']
 if(!teachingMode.value)return base
 const how:Record<string,string>={'project-context':'先阅读项目资料室中的背景、角色与访谈，再核对下方参考草稿。','problem-evidence':'根据本轮材料确认问题，区分事实、假设与待验证事项。','specification':'保存需求草稿后体验角色流程，记录发现，修订后再正式确认。','engineering-intent':'把本轮需求对应到模块、允许范围、保护行为和测试。','software-change':'记录基线后，在案例仓库完成实际任务并提交，登记最终提交。','verification':'先完成并提交修改，再执行本轮代码验证，检查每项结果。','runtime-outcome':'执行当前提交的业务代码并保存轨迹，核对评估与证据限制。'}
 return {...base,how:how[activeStep.value]||base.how}
})
const stepNumber=computed(()=>Math.max(1,(workflow.value.steps||[]).findIndex((s:any)=>s.id===activeStep.value)+1))

async function api(path:string,method='GET',body?:any){const r=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});return readApiResponse(r)}
async function act(fn:()=>Promise<void>){if(busy.value)return;busy.value=true;error.value='';try{await fn()}catch(e){if(e!=='cancel'&&e!=='close'){error.value=e instanceof Error?e.message:'操作未完成，请重试'}}finally{busy.value=false}}
async function refresh(advance=false){projects.value=await api('/projects');if(!projectId.value)return;[artifacts.value,workflow.value,runs.value,suggestions.value]=await Promise.all([api(`/projects/${projectId.value}/artifacts`),api(`/projects/${projectId.value}/workflow`),api(`/projects/${projectId.value}/runs`),api(`/projects/${projectId.value}/suggestions`)]);if(!definition.value||advance){activeStep.value=workflow.value.current_step;followStage()}await loadInput()}
async function loadInput(){const pid=projectId.value,stage=activeStep.value;if(pid){const value=await api(`/projects/${pid}/workflow/${stage}/input`);if(pid===projectId.value&&stage===activeStep.value)assembled.value=value}}
async function selectProject(){activeStep.value='project-context';finalRef.value='';await act(async()=>{await refresh();if(project.value?.details?.v2_case){activeStep.value='specification';followStage();await loadInput()}})}
async function enterProject(id:string){projectId.value=id;await selectProject()}
function openProjectDeletion(){
 if(busy.value||!project.value)return
 deletionTarget.value={id:project.value.id,name:project.value.name}
 deletionError.value='';deletionOpen.value=true
}
async function confirmProjectDeletion(){
 const target=deletionTarget.value
 if(busy.value||!target)return
 busy.value=true;deleting.value=true;deletionError.value='';error.value=''
 try{
  await api(`/projects/${target.id}`,'DELETE')
  reviewOpen.value=false;evidenceOpen.value=false;runtimeOpen.value=false;traceOpen.value=false
  projectId.value='';projects.value=projects.value.filter(p=>p.id!==target.id)
  activeStep.value='project-context';currentArea.value='rules';finalRef.value='';projectDescription.value=''
  run.value=null;skill.value=null;fields.value={};checks.value=[];referenceFilled.value=[]
  // Wait for project watchers and child components to finish saving old drafts.
  await nextTick()
  removeProjectSession(target.id)
  deletionOpen.value=false;deletionTarget.value=null
  ElMessage.success('项目已删除')
  try{projects.value=await api('/projects')}catch{ElMessage.warning('项目已删除，列表刷新失败，请刷新页面。')}
 }catch(e){
  deletionError.value=e instanceof Error?e.message:'删除未完成，请重试。'
 }finally{busy.value=false;deleting.value=false}
}
async function chooseExample(){if(!exampleProject.value){await act(async()=>{const p=await api('/projects','POST',{name:'青禾社区物业管理',mode:'property'});projectId.value=p.id;activeStep.value='project-context';await refresh()});return}projectId.value=exampleProject.value.id;activeStep.value='project-context';finalRef.value='';await act(refresh)}
async function chooseCampusExample(legacy=false){
 await act(async()=>{
  const created=await api('/projects','POST',{name:legacy?'校园报名并发修复':'校园活动报名',mode:'case',...(legacy?{}:{case_id:'campus-enrollment'})})
  projectId.value=created.id
  activeStep.value='project-context'
  finalRef.value=''
  followStage()
  await refresh()
 })
}
function projectType(p:any){
 if(p.details?.example_kind==='property-management')return '物业管理示例'
 if(p.details?.case_id==='campus-enrollment')return '校园活动报名案例'
 if(p.details?.v2_case)return '教学案例'
 return sourceTypes[p.source_type]||'项目'
}
const projectNameCounts=computed(()=>projects.value.reduce((counts,p)=>counts.set(p.name,(counts.get(p.name)||0)+1),new Map<string,number>()))
function projectLabel(p:any){
 return projectNameCounts.value.get(p.name)>1?`${p.name} · ${p.id.slice(0,6)}`:p.name
}
function projectSummary(p:any){
 return [projectType(p),p.details?.agile?.current_iteration?`第 ${p.details.agile.current_iteration} 轮`:'',p.details?.decision_selection?.option_id?`方案 ${p.details.decision_selection.option_id}`:'',formatDateTime(p.created_at)].filter(Boolean).join(' · ')
}
function openAI(forNewProject=false){
 aiTargetId.value=forNewProject?'':projectId.value
 aiSettingsOpen.value=true
}
function applyAISettings(id:string,settings:{enabled:boolean;provider:string;model:string;has_key:boolean;endpoint?:string}){
 const target=projects.value.find(p=>p.id===id)
 if(target)target.details={...target.details,ai:settings}
 ElMessage.success('已保存 AI 接口设置')
}
function prepareAISettings(draft:{enabled:boolean;provider:string;model:string;api_key:string;endpoint?:string}){
 Object.assign(createForm.value,{ai_enabled:draft.enabled,ai_provider:draft.provider,ai_model:draft.model,ai_endpoint:draft.endpoint||'',api_key:draft.api_key})
 creating.value=true
}
async function navigateFromGuide(round:number,id:string){
 guideOpen.value=false
 if(teachingMode.value&&(round<projectRound.value||project.value?.details?.teaching_round_status==='COMPLETED')){
  await selectRound(round,true)
  document.getElementById('iteration-preview')?.scrollIntoView({block:'start'})
 }else{
  await selectStep(id)
 }
}
function startNewPropertyDemo(){createForm.value={...createForm.value,name:`青禾社区物业智能演示 ${new Date().toLocaleString('zh-CN',{hour12:false})}`,description:'在脚手架上完成物业报修核心闭环，保留需求、设计、实现、测试和运行证据。',mode:'property',problem_statement:'',raw_materials:'',iteration_count:4,iteration_length_weeks:2,iteration_goals:[...propertyIterationGoals],ai_enabled:false,api_key:''};openAI(true)}
async function selectStep(id:string){if(busy.value)return;showCompleted.value=false;activeStep.value=id;followStage();await act(loadInput);await nextTick();document.querySelector('.stage-overview')?.scrollIntoView({block:'nearest'})}
async function createProject(){await act(async()=>{const body={...createForm.value,...(createForm.value.mode==='campus'?{mode:'case',case_id:'campus-enrollment'}:{}),base_commit:createForm.value.base_commit||'HEAD',raw_materials:createForm.value.raw_materials.split(/\r?\n/).map(item=>item.trim()).filter(Boolean)};const p=await api('/projects','POST',body);projectId.value=p.id;activeStep.value='project-context';creating.value=false;createForm.value.api_key='';await refresh();ElMessage.success('项目已创建，请先核对项目背景')})}

function openEvidence(){evidenceOpen.value=true}
function openRuntime(){runtimeForm.value.verification_id=runtimeForm.value.verification_id||latest('Verification')?.id||'';runtimeOpen.value=true}
async function saveEvidence(){await act(async()=>{await api(`/projects/${projectId.value}/evidence`,'POST',evidenceForm.value);removeSession(`evidence:${projectId.value}`);evidenceForm.value={title:'',type:'User Feedback',content:''};evidenceOpen.value=false;await refresh()})}
async function saveProjectDescription(){await act(async()=>{await api(`/projects/${projectId.value}`,'PATCH',{description:projectDescription.value.trim()});projectDescription.value='';await refresh();ElMessage.success('项目说明已保存，可以开始项目理解')})}
async function beginAnalysis(manual=false){if(busy.value)return;draftRevision.value=0;reviewValidation.value=[];if(currentDraft.value){await act(async()=>{await resume(currentDraft.value)});return}agentPending.value=!manual&&!!project.value?.details?.ai?.enabled;try{await act(async()=>{run.value=await api(`/projects/${projectId.value}/workflow/${activeStep.value}/runs`,'POST',{mode:agentPending.value?'llm':'manual'});skill.value=skills.value.find(s=>s.id===run.value.skill_id);fields.value=restoreFields(fieldEntries.value);referenceFilled.value=[];referenceValues.value={};checks.value=skill.value.checklist.map(()=>false);reviewOpen.value=true;await refresh()})}finally{agentPending.value=false}}

const commandIssues=computed(()=>Object.fromEntries(fieldEntries.value.filter(([,schema])=>schema.type==='array'&&schema.items?.type==='array').map(([key])=>[key,commandErrors(fields.value[key]||'')])))
function fillReference(){
 const result=supplementFields(fieldEntries.value,fields.value,run.value?.suggestion,referenceValues.value)
 fields.value=result.fields;referenceValues.value=result.references;referenceFilled.value=Object.keys(result.references)
 checks.value=checks.value.map(()=>false)
}
function clearReference(){
 const result=undoSupplement(fields.value,referenceValues.value)
 fields.value=result.fields;referenceValues.value={};referenceFilled.value=[];checks.value=checks.value.map(()=>false)
 ElMessage.success(result.kept?`已清除 ${result.cleared} 个参考补全；${result.kept} 个你修改过的字段已保留`:`已清除 ${result.cleared} 个参考补全`)
}
async function studentAction(action:string){
 if(action==='evidence'){openEvidence();return}
 if(action==='trace'){traceOpen.value=true;return}
 if(action==='work'&&['project-context','problem-evidence','specification','engineering-intent'].includes(activeStep.value)){
  if(canAct.value){await beginAnalysis();return}
  ElMessage.info('先完成前序正式成果；可先填写学习记录和查看提示。');return
 }
 await nextTick()
 const target=action==='experiment'?'.property-card':activeStep.value==='software-change'||activeStep.value==='verification'?'.property-card, .verification-actions, .engineering':'.property-card, .unified-analysis'
 const elements=Array.from(document.querySelectorAll<HTMLElement>(target))
 const element=activeStep.value==='runtime-outcome'&&action==='experiment'?elements.find(e=>e.textContent?.includes('运行当前提交')):elements[0]
 if(element){element.closest('details')?.setAttribute('open','');element.scrollIntoView({block:'start'})}
}

async function resume(r:any){
 reviewOpen.value=false;run.value=r;skill.value=skills.value.find(s=>s.id===r.skill_id)
 const local=readSession<{fields:Record<string,string>;checks:boolean[];referenceFilled?:string[];referenceValues?:Record<string,string>;revision?:number}>(`review:${projectId.value}:${r.id}`)
 const remote=teachingMode.value?await api(`/projects/${projectId.value}/runs/${r.id}/draft`):null
 draftRevision.value=remote?.revision||0;reviewValidation.value=remote?.validation_errors||[]
 const saved=local&&(!remote?.fields||(local.revision??0)>=remote.revision)?local:remote?.fields?remote:null
 fields.value=restoreFields(fieldEntries.value,saved?.fields)
 checks.value=skill.value.checklist.map((_:string,i:number)=>saved?.checks?.[i]===true)
 referenceValues.value=saved?.referenceValues||{};referenceFilled.value=Object.keys(referenceValues.value);reviewOpen.value=true
}
const currentDraft=computed(()=>[...runs.value].reverse().find(r=>['DRAFT','ERROR'].includes(r.status)&&r.workflow_step===activeStep.value))
const draftStored=ref(true)
watch(fields,()=>{if(reviewOpen.value){reviewValidation.value=[];if(checks.value.some(Boolean))checks.value=checks.value.map(()=>false)}},{deep:true,flush:'sync'})
watch([fields,checks,referenceFilled,referenceValues],()=>{if(reviewOpen.value&&run.value)draftStored.value=writeSession(`review:${projectId.value}:${run.value.id}`,{fields:fields.value,checks:checks.value,referenceFilled:referenceFilled.value,referenceValues:referenceValues.value,revision:draftRevision.value})},{deep:true,flush:'sync'})
const missingFields=computed(()=>fieldEntries.value.filter(([key,schema])=>needsValue(schema)&&!fields.value[key]?.trim()).map(([,schema])=>schema.title))
const canFinish=computed(()=>!busy.value&&checks.value.length>0&&checks.value.every(Boolean)&&!missingFields.value.length&&!Object.values(commandIssues.value).some(items=>items.length))
async function saveReviewDraft(){if(!teachingMode.value){reviewOpen.value=false;return}await act(async()=>{const saved=await api(`/projects/${projectId.value}/runs/${run.value.id}/draft`,'PUT',{revision:draftRevision.value,fields:fields.value,checks:checks.value,referenceValues:referenceValues.value});draftRevision.value=saved.revision;reviewValidation.value=saved.validation_errors||[];writeSession(`review:${projectId.value}:${run.value.id}`,{fields:fields.value,checks:checks.value,revision:saved.revision,referenceFilled:referenceFilled.value,referenceValues:referenceValues.value});reviewOpen.value=false;ElMessage.success('草稿已保存，可继续审阅。')})}
const reviewClose=(done:()=>void)=>{if(!busy.value)done()}
async function saveRequirementDraft(){await act(async()=>{const output=Object.fromEntries(fieldEntries.value.map(([k,s])=>[k,decodeField(fields.value[k]||'',s)]));await api(`/projects/${projectId.value}/${caseRoute.value}/requirement-draft`,'POST',{requirement_run_id:run.value.id,output});reviewOpen.value=false;await refresh();await teachingPanel.value?.reload();ElMessage.success('草稿已保存，请体验后记录发现，再回到表单正式确认。')})}
async function selectRound(number:number,includeCurrentFrozen=false){
 if(busy.value)return;selectedIteration.value=number;previewMaterials.value=[];previewSnapshot.value=null
 if(!teachingMode.value||number>projectRound.value||(number===projectRound.value&&(!includeCurrentFrozen||project.value?.details?.teaching_round_status!=='COMPLETED')))return
 const pid=projectId.value
 await act(async()=>{const [materials,snapshot]=await Promise.all([api(`/projects/${pid}/${caseRoute.value}/rounds/${number}/materials`),api(`/projects/${pid}/teaching/rounds/${number}`)]);if(projectId.value===pid&&selectedIteration.value===number){previewMaterials.value=materials;previewSnapshot.value=snapshot}})
}

type TimelineSelection = Parameters<InstanceType<typeof LearningTimeline>['$emit']>
const traceTab=ref('records')
const timelineSourceOpen=ref(false)
const timelineSourceTitle=ref('')
const timelineSource=ref<unknown>(null)
const timelineSourceLines=ref('')
const timelineSourceError=ref('')
const timelineSourceCommit=ref('')

async function openTimelineSource(node:TimelineSelection[1], citation?:TimelineSelection[2]){
 const pid=projectId.value
 const reference=node.source_locator
 const executionCitation=citation?.source_type==='execution'
 const materialId=executionCitation?'':citation?.id||(node.node_kind==='MATERIAL'?reference?.artifact_id||node.source_object_id:'')
 timelineSourceTitle.value=reference?.title||'来源记录'
 timelineSource.value=null
 timelineSourceLines.value=''
 timelineSourceError.value=''
 timelineSourceCommit.value=executionCitation?'':reference?.commit||''
 if(node.round_no&&teachingMode.value)await selectRound(node.round_no)
 if(node.stage&&stages[node.stage]&&(!node.round_no||node.round_no===projectRound.value))await selectStep(node.stage)
 if(pid!==projectId.value)return
 timelineSourceOpen.value=true
 try{
  if(materialId){
   const material=await api(`/projects/${pid}/timeline/materials/${encodeURIComponent(materialId)}`)
   if(pid!==projectId.value)return
   const from=citation?.line_from||1,to=citation?.line_to||material.lines.length
   timelineSourceTitle.value=material.title
   timelineSourceLines.value=material.lines.slice(from-1,to).map((line:string,index:number)=>`${from+index}  ${line}`).join('\n')
  }else{
   const sourceId=executionCitation?`artifact:${citation.id}`:node.node_id
   const source=await api(`/projects/${pid}/timeline/sources/${encodeURIComponent(sourceId)}`)
   if(pid===projectId.value){
    timelineSource.value=source
    timelineSourceCommit.value=source.final_commit||source.fixed_commit||source.code_commit||
      source.result?.released_commit||timelineSourceCommit.value
   }
  }
 }catch(cause){
  timelineSourceError.value=cause instanceof Error?cause.message:'无法读取所选历史来源'
 }
}
const previousStage=computed(()=>workflow.value.steps[stepNumber.value-2])
const startLabel=computed(()=>stageCompleted.value?'查看已完成成果':currentDraft.value?'继续审阅草稿':actionLabel.value)
watch([projectId,activeStep,currentArea],()=>{if(projectId.value){writeSession('location',{projectId:projectId.value,step:activeStep.value,area:currentArea.value})}},{flush:'post'})

async function finish(decision:'accept'|'reject'){await act(async()=>{if(decision==='reject')await ElMessageBox.confirm('放弃后，此草稿中的填写内容将不再用于本次分析。若想稍后继续，请选择“暂存并关闭”。','放弃本次内容',{confirmButtonText:'确认放弃',cancelButtonText:'继续编辑',type:'warning'});const output=decision==='reject'?{}:Object.fromEntries(fieldEntries.value.map(([k,s])=>[k,decodeField(fields.value[k]||'',s)]));await api(`/projects/${projectId.value}/runs/${run.value.id}/review`,'POST',{decision,output,checklist:checks.value});removeSession(`review:${projectId.value}:${run.value.id}`);reviewOpen.value=false;await refresh(true);ElMessage.success(decision==='accept'?'已确认正式输出':'候选已拒绝')})}
async function startChange(){const intent=latest('EngineeringIntent');if(!intent)return;await act(async()=>{await api(`/projects/${projectId.value}/changes`,'POST',{intent_id:intent.id,branch:''});await refresh();ElMessage.success('修改前版本已记录，请在本阶段完成并提交代码修改')})}
async function applyDemoFix(){await act(async()=>{const result=await api(`/projects/${projectId.value}/demo/apply-fix`,'POST');finalRef.value=result.commit;ElMessage.success(result.changed?'演示修复已应用并提交，可以执行验证了':'演示修复已经存在，可以执行验证了');await refresh()})}
async function verify(){const change=openChange.value;if(!change||isCampus.value&&!change.data.implementation_submitted)return;await act(async()=>{await ElMessageBox.confirm('将在固定提交的临时副本执行真实测试。本机执行不是安全沙箱，请只运行你信任的项目。','确定性验证',{confirmButtonText:'执行验证',cancelButtonText:'取消'});await api(`/projects/${projectId.value}/changes/${change.id}/verify`,'POST',{final_commit:isCampus.value?change.data.final_commit:finalRef.value||'HEAD',execute_tests:true});await refresh(true)})}
async function saveRuntime(){await act(async()=>{await api(`/projects/${projectId.value}/runtime`,'POST',{...runtimeForm.value,metrics:JSON.parse(runtimeForm.value.metrics)});removeSession(`runtime:${projectId.value}`);runtimeForm.value={title:'',verification_id:'',content:'',metrics:'{}'};runtimeOpen.value=false;await refresh(true)})}
async function explainVerification(){const v=latest('Verification');if(!v)return;await act(async()=>{await api(`/projects/${projectId.value}/verification/explain`,'POST',{verification_id:v.id});await refresh()})}
function primary(){if(stageCompleted.value){showCompleted.value=true;void nextTick().then(()=>document.querySelector('.completed-stage-result')?.scrollIntoView({block:'start'}));return}if(['project-context','problem-evidence','specification','engineering-intent'].includes(activeStep.value))return beginAnalysis();if(activeStep.value==='software-change')return teachingMode.value&&openChange.value?teachingPanel.value?.finalize():startChange();if(activeStep.value==='verification')return verify();if(activeStep.value==='runtime-outcome'){if(!latest('RuntimeEvidence')){if(teachingMode.value)return studentAction('experiment');openRuntime();return}return beginAnalysis()}activeStep.value='problem-evidence';return loadInput()}
const actionLabel=computed(()=>({"project-context":"开始项目理解","problem-evidence":"开始问题分析","specification":"开始形成需求规格","engineering-intent":"开始设计工程意图","software-change":teachingMode.value?(openChange.value?'登记最终提交':'记录修改前版本'):isExample.value?'记录修改前版本，进入示例变更':'记录修改前版本，开始外部变更',"verification":"执行确定性验证","runtime-outcome":latest('RuntimeEvidence')?'开始效果评估':teachingMode.value?'前往业务运行':'录入修改后的运行证据',"next-change":"返回问题与证据"} as any)[activeStep.value])
onMounted(()=>{
 document.documentElement.classList.add('if-home-first')
 window.setTimeout(()=>document.documentElement.classList.remove('if-home-first'),600)
 void api('/ai/providers').then(providers=>{aiProviders.value=providers;createForm.value.ai_model=aiProviders.value.find(provider=>provider.id===createForm.value.ai_provider)?.default_model||''}).catch(()=>{aiTest.value='智能辅助服务商列表加载失败，请刷新后重试。'})
 void act(async()=>{
  sidebarCollapsed.value=readSidebarCollapsed(browserStorage())
  skills.value=await api('/skills');await refresh()
  const location=readSession<{projectId:string;step:string;area:string}>('location')
  if(location&&projects.value.some(p=>p.id===location.projectId)){
   projectId.value=location.projectId;activeStep.value=stages[location.step]?location.step:'project-context';followStage()
   if(activeAreas.value.includes(location.area))currentArea.value=location.area
   await refresh()
  }
 })
})
</script>

<template>
<div class="if-view-stage" :data-view="showLanding?'home':'workspace'">
<a class="skip-link" href="#workspace-main">跳到当前任务</a>
<Transition name="if-view" mode="out-in" @after-enter="afterViewEnter">
<HomeLanding v-if="showLanding" :busy="busy" :error="error"
  @experience="chooseExample" @demo="startNewPropertyDemo" @create="creating=true"
  @open-workspace="openWorkspace" @help="guideOpen=true">
  <div class="home-view home-resources">
    <HomeTeachingFramework/>

    <section id="practice-case" class="home-projects home-editorial" aria-labelledby="practice-title">
      <h2 id="practice-title">实践案例</h2>
      <p>从物业报修或校园活动报名开始，按四轮交付并验证每次改进。</p>
      <PracticeCaseShowcase :busy="busy" @property="chooseExample" @campus="chooseCampusExample()"/>
    </section>

    <div id="home-projects" class="home-lower-grid">
      <section class="home-projects" aria-labelledby="project-list-title">
        <div class="home-section-heading">
          <div>
            <h2 id="project-list-title">继续项目</h2>
            <p>打开已有项目，接着处理当前轮次的任务。</p>
          </div>
          <el-button v-if="projects.length>3" :aria-expanded="showAllProjects" aria-controls="home-project-list" @click="showAllProjects=!showAllProjects">{{showAllProjects?'收起项目':`查看全部项目（${projects.length}）`}}</el-button>
        </div>
        <div v-if="visibleHomeProjects.length" id="home-project-list" class="home-project-grid">
          <article v-for="p in visibleHomeProjects" :key="p.id" class="home-project-card">
            <div>
              <el-tag size="small" effect="plain">{{p.details?.v2_case?'教学案例':sourceTypes[p.source_type]||'项目'}}</el-tag>
              <span>{{p.repository?'已连接代码仓库':'未连接代码仓库'}}</span>
            </div>
            <h3>{{p.name}}</h3>
            <p>{{p.description||'尚未填写项目说明，可进入项目后补充。'}}</p>
            <button class="if-home-cta home-project-open" type="button" :disabled="busy" :aria-label="`进入项目 ${p.name}`" @click="enterProject(p.id)">进入项目 <span aria-hidden="true">→</span></button>
          </article>
        </div>
        <div v-else class="home-project-empty">
          <h3>还没有本地项目</h3>
          <p>可先体验物业管理或校园活动报名案例，也可创建自己的项目。</p>
        </div>
      </section>
      <section class="home-secondary" aria-label="辅助入口" :inert="busy">
        <button type="button" @click="creating=true"><b>创建新项目</b><span>带着自己的业务问题开始，按阶段积累材料和成果。</span></button>
        <button type="button" @click="guideOpen=true"><b>学习与操作帮助</b><span>了解八阶段任务、完成条件和常见问题。</span></button>
        <details class="small-examples">
          <summary>其他小型练习</summary>
          <p>通过可运行领域案例练习规则、代码与测试的对应关系。</p>
          <el-button :disabled="busy" @click="chooseCampusExample(true)">开始校园练习：并发修复</el-button>
          <EngineeringWorkspace project-id="" embedded @project-created="selectEngineeringProject"/>
        </details>
      </section>
    </div>
    <section id="project-outcomes" class="home-projects home-outcomes home-editorial" aria-labelledby="outcomes-title">
      <h2 id="outcomes-title">项目成果与工程记录</h2>
      <p>进入已有项目后，打开「查看全过程追溯」，沿着记录核对每一个判断。</p>
      <ul class="home-reading-grid">
        <li><h3>需求与工程约定</h3><p>对照原始材料、业务规则和设计约束，了解为什么改、需要保留什么。</p></li>
        <li><h3>代码与验证结果</h3><p>核对改动对应的规则、代码版本和测试结果，判断验收条件是否满足。</p></li>
        <li><h3>运行观察与复盘</h3><p>回看实际运行证据，记录效果差距和下一轮仍需处理的问题。</p></li>
      </ul>
      <button class="if-home-cta" type="button" :disabled="busy" @click="openWorkspace">前往工作台查看 <span aria-hidden="true">→</span></button>
    </section>
  </div>
</HomeLanding>
<div v-else class="shell" :class="{'sidebar-collapsed':sidebarCollapsed}">
 <aside aria-label="项目侧栏">
  <button class="sidebar-toggle" type="button" :aria-label="sidebarCollapsed?'展开项目侧栏':'收起项目侧栏'" :title="sidebarCollapsed?'展开项目侧栏':'收起项目侧栏'" :aria-expanded="!sidebarCollapsed" @click="toggleSidebar">{{sidebarCollapsed?'展开':'收起'}}</button>
  <div class="brand">
   <div class="brand-product"><img src="/intentflow-mark.svg" alt="" class="brand-img"><div class="brand-copy">IntentFlow<small>软件工程教学工作台</small></div></div>
   <div class="brand-school"><img src="/IntentFlow_Academy_Logo.svg" alt=""><span>信息与软件工程学院</span></div>
  </div>
  <div class="workspace-label">当前项目</div>
  <el-select ref="projectSelect" v-model="projectId" class="project-select" placeholder="请选择一个项目" aria-label="当前项目" popper-class="workspace-project-options" filterable :disabled="busy" @change="selectProject">
   <el-option v-for="p in projects" :key="p.id" :label="projectLabel(p)" :value="p.id">
    <div class="workspace-project-option"><strong>{{projectLabel(p)}}</strong><small>{{projectSummary(p)}}</small></div>
   </el-option>
  </el-select>
  <el-button :disabled="busy" class="new-project" @click="creating=true">新建项目</el-button>
  <section v-if="project" class="project-meta" aria-label="项目概况">
   <div class="project-meta-heading">
    <strong>{{project.details?.v2_case?'教学案例':sourceTypes[project.source_type]||'项目'}}</strong>
    <span class="project-meta-repo" :class="{'is-connected':project.repository}">{{project.repository?'仓库已连接':'无代码仓库'}}</span>
   </div>
   <div class="project-meta-iteration">
    <div><span>当前迭代</span><span><b>第 {{projectRound}} 轮</b> / 共 {{plannedIterations.length}} 轮</span></div>
    <div class="project-meta-track" aria-hidden="true">
     <span v-for="round in plannedIterations" :key="round.number" :class="{'is-current':round.number===projectRound}"></span>
    </div>
   </div>
   <div class="project-meta-footer">
    <span>{{project.details.ai?.enabled?'智能辅助模式':'手工填写模式'}}</span>
    <button type="button" class="project-meta-delete" :disabled="busy" @click="openProjectDeletion">
     <svg aria-hidden="true" viewBox="0 0 24 24" fill="none"><path d="M5 7h14M9 7V4h6v3m-8 0 1 13h8l1-13M10 10v6m4-6v6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
     删除项目
    </button>
   </div>
  </section>
  <button class="sidebar-help" @click="guideOpen=true">学习与操作指南</button>
  <button type="button" class="sidebar-ai" :disabled="busy" aria-label="AI 接口" @click="openAI()">
   <span class="workspace-ai-mark" aria-hidden="true">AI</span>
   <span><strong>AI 接口</strong><small>{{aiStatus}}</small></span>
   <span class="sidebar-ai-arrow" aria-hidden="true">↗</span>
  </button>
  <div class="sidebar-footer"><span class="dot"></span> 学习、实践与复盘<br><small>IntentFlow · {{ appVersion }}</small></div>
  <div class="collapsed-sidebar-actions">
   <span :title="project?.name||'尚未选择项目'">{{project?'当前项目':'未选项目'}}</span>
   <button type="button" aria-label="展开侧栏并选择项目" title="展开侧栏并选择项目" @click="expandSidebar(true)">项目</button>
   <button type="button" aria-label="创建新项目" title="创建新项目" @click="creating=true">新建</button>
   <button v-if="project" type="button" class="delete-project" aria-label="删除当前项目" title="删除当前项目" :disabled="busy" @click="openProjectDeletion">删除</button>
   <button type="button" aria-label="打开学习与操作指南" title="打开学习与操作指南" @click="guideOpen=true">帮助</button>
   <button type="button" aria-label="打开 AI 接口" :disabled="busy" @click="openAI()">AI</button>
  </div>
 </aside>
 <main id="workspace-main" tabindex="-1" v-loading="busy" :element-loading-text="agentPending?'正在读取材料并请求智能模型…':'正在处理，请稍候…'" :aria-busy="busy"><header><div class="breadcrumb">{{project?.name||'软件工程实践'}}<template v-if="project"> · {{stages[activeStep]}}</template></div><div class="header-actions"><el-button :disabled="busy" @click="returnHome">返回首页</el-button><el-button @click="guideOpen=true">操作帮助</el-button><el-button class="workspace-header-ai" :disabled="busy" @click="openAI()">AI 接口</el-button><el-button :disabled="!projectId" @click="traceOpen=true">查看全过程追溯</el-button></div></header><el-alert v-if="error&&!reviewOpen" :title="error" type="error" role="alert" show-icon @close="error=''"/><span class="motion-status" role="status" aria-live="polite">{{busy?(agentPending?'正在请求智能模型，候选生成后仍需人工确认…':'正在处理，请稍候…'):''}}</span>

   <section v-if="!project" class="empty-state workspace-overview">
     <div class="workspace-hero" @pointermove="moveWorkspaceCore" @pointerleave="resetWorkspaceCore" @pointercancel="resetWorkspaceCore">
       <div class="workspace-hero-content">
         <p class="workspace-hero-kicker">IntentFlow 工程实践</p>
         <h1>从真实需求<br>到可信交付</h1>
         <p class="workspace-welcome-lede">用四轮实践把证据、决策、代码与验证连成可以回查的工程记录。</p>
         <div class="workspace-hero-actions">
           <button type="button" class="workspace-overview-action workspace-primary" :disabled="busy" @click="chooseExample">体验物业案例 <span aria-hidden="true">→</span></button>
           <button type="button" class="workspace-overview-action" :disabled="busy" @click="creating=true">创建自己的项目 <span aria-hidden="true">＋</span></button>
         </div>
       </div>
       <WorkspaceCoreVisual ref="workspaceCore" />
     </div>
    <p v-if="projectId && busy">正在读取项目资料…</p>
    <template v-else>
       <div class="workspace-overview-bottom">
         <section class="workspace-overview-section" aria-labelledby="workspace-method-title">
           <h2 id="workspace-method-title">一条需求怎样变成交付</h2>
           <div class="workspace-method-actions">
             <button type="button" @click="guideOpen=true"><b>教学全过程</b><small>查看四轮八阶段与任务入口</small></button>
             <button type="button" @click="openAI()"><b>AI 接口</b><small>测试模型连接或配置新项目</small></button>
           </div>
         </section>
         <section class="workspace-overview-section workspace-projects-preview" aria-labelledby="workspace-projects-title">
           <h2 id="workspace-projects-title">继续已有项目</h2>
           <ul v-if="projects.length">
             <li v-for="p in homeProjects(projects, false)" :key="p.id">
               <button type="button" :disabled="busy" @click="enterProject(p.id)"><span class="workspace-project-option"><strong>{{projectLabel(p)}}</strong><small>{{projectSummary(p)}}</small></span><span aria-hidden="true">→</span></button>
             </li>
           </ul>
           <p v-else>创建或体验案例后，可从这里继续。</p>
           <button v-if="projects.length" type="button" class="workspace-overview-action" :disabled="busy" @click="expandSidebar(true)">选择其他项目</button>
         </section>
       </div>
       <section class="workspace-overview-section" aria-labelledby="workspace-cases-title">
         <h2 id="workspace-cases-title">从案例开始</h2>
         <PracticeCaseShowcase :busy="busy" @property="chooseExample" @campus="chooseCampusExample"/>
       </section>
    </template>
  </section>
  <template v-else><section class="iteration-roadmap" aria-label="敏捷迭代计划"><div class="iteration-heading"><div><div class="eyebrow">敏捷交付路线</div><h2>{{plannedIterations.length}} 轮迭代计划</h2></div><p>每轮 {{agilePlan?.length_weeks||2}} 周；实际执行第 {{agilePlan?.current_iteration||1}} 轮</p></div><ol><li v-for="item in plannedIterations" :key="item.number" :class="{current:item.number===(agilePlan?.current_iteration||1),selected:item.number===selectedIteration}"><button type="button" :aria-pressed="item.number===selectedIteration" aria-controls="iteration-preview" @click="selectRound(item.number)"><span>第 {{item.number}} 轮 <small v-if="item.number===(agilePlan?.current_iteration||1)">{{project.details?.teaching_round_status==='COMPLETED'?'已结束':'正在执行'}}</small></span><b>{{item.title}}</b><span class="iteration-goal">{{item.goal}}</span><em>查看本轮材料</em></button></li></ol><div id="iteration-preview" class="iteration-preview" aria-live="polite"><div class="iteration-preview-heading"><div><span>第 {{selectedIteration}} 轮 · 材料预览</span><h3>{{selectedIterationPlan?.title}}</h3></div><small>{{selectedIteration===(agilePlan?.current_iteration||1)?'当前执行轮次':'计划轮次'}}</small></div><p>{{selectedIterationPlan?.goal}}</p><p class="iteration-preview-note">仅可阅读当前或已结束轮次的独立材料；后续材料在开启对应轮次后释放。</p><ul><li v-for="focus in selectedReading.focus" :key="focus">{{focus}}</li></ul><div v-if="iterationMaterials.length&&(!teachingMode||selectedIteration<(agilePlan?.current_iteration||1))" class="iteration-materials"><h4>{{teachingMode?'已开放教学材料 · 来源分别标注':'本项目已有材料 · 跨轮参考'}}</h4><details v-for="material in iterationMaterials" :key="material.id"><summary>{{material.title}}</summary><pre v-if="material.data?.origin?.endsWith('.json')" class="iteration-json">{{material.data.content}}</pre><MarkdownContent v-else-if="typeof material.data?.content==='string'" :source="material.data.content"/><NaturalData v-else :value="material.data"/></details></div><section v-if="previewSnapshot" class="frozen-round-preview"><h4>第 {{selectedIteration}} 轮已冻结成果 · 只读</h4><p>结束提交：{{previewSnapshot.round.snapshot.code_commit}}</p><p>{{previewSnapshot.round.summary}}</p><details v-for="a in previewSnapshot.artifacts" :key="a.id"><summary>{{a.title}}</summary><NaturalData :value="a.data"/></details></section><p v-if="!iterationMaterials.length" class="iteration-preview-empty">该轮材料尚未开放，或没有已加载材料。完成前一轮并显式开启后才能读取。</p></div></section><nav class="workflow-bar unified-journey" aria-label="当前迭代的项目流程"><button v-for="(s,i) in workflow.steps" :key="s.id" :class="[s.status,{active:s.id===activeStep}]" :aria-current="s.id===activeStep?'step':undefined" :disabled="busy" @click="selectStep(s.id)"><span>{{Number(i)+1}}</span><b>{{stages[s.id]||s.title}}</b><small>{{stageStatus(s)}}</small></button></nav>   <section class="coach stage-overview" v-if="activeStep!=='next-change'" aria-label="当前阶段任务"><div class="coach-icon">{{stepNumber}}</div><div class="coach-copy"><div class="eyebrow">第 {{agilePlan?.current_iteration||1}} 轮 · 当前任务</div><h2>{{guide.goal}}</h2><p>{{guide.how}}</p><strong>完成条件：{{lesson.done}}</strong><form v-if="activeStep==='project-context'&&!canAct&&!project?.repository&&!project?.description" class="inline-project-description" @submit.prevent="saveProjectDescription"><label>先补充项目说明<textarea v-model="projectDescription" rows="3" placeholder="说明主要用户、当前流程和这次想改进什么" required/></label><el-button native-type="submit" type="primary" :disabled="!projectDescription.trim()">保存项目说明</el-button></form></div><div class="coach-progress"><b>{{completedCount}} / 8</b><span>项阶段成果已完成</span><el-progress :percentage="progressPercent" :show-text="false"/><el-button type="primary" :loading="busy" :disabled="(!canAct&&!stageCompleted)||busy||(isCampus&&activeStep==='verification'&&!openChange?.data.implementation_submitted)" @click="primary">{{startLabel}}</el-button><span v-if="!canAct&&!stageCompleted" class="blocked-help">请先完成前序阶段并补齐资料。<button v-if="previousStage" @click="selectStep(previousStage.id)">前往{{stages[previousStage.id]}}</button></span></div></section>   <details v-if="caseBrief && activeStep==='project-context'" class="case-background">
    <summary>案例背景与来源</summary>
    <p>{{caseBrief.original}}</p>
    <p><b>实践任务</b> {{caseBrief.assignment}}</p>
    <p><b>如何核对</b> {{caseBrief.evidence}}</p>
    <small>{{caseBrief.boundary}}</small>
    <a :href="caseBrief.source.url" target="_blank" rel="noopener noreferrer">{{caseBrief.source.label}} <span aria-hidden="true">↗</span></a>
   </details>
   <section v-if="aiStageAvailable && canAct && !stageCompleted && !currentDraft" class="workspace-stage-ai" aria-label="本阶段 AI">
    <span class="workspace-ai-mark" aria-hidden="true">AI</span>
    <div><b>{{project.details?.ai?.enabled?'本阶段可用 AI 起草':'给本阶段接入 AI'}}</b><p>{{project.details?.ai?.enabled?'由你核对材料和候选，再确认正式结果。':'配置模型后可生成当前阶段候选。'}}</p></div>
    <el-button v-if="project.details?.ai?.enabled" :disabled="busy" @click="beginAnalysis(true)">改用手工填写</el-button>
    <el-button v-else :disabled="busy" @click="openAI()">配置接口</el-button>
   </section>
<details v-if="project.details.ai?.enabled" class="agent-run-details" :open="agentPending||runs.some((r:any)=>r.mode==='llm'&&r.workflow_step===activeStep)"><summary>查看本阶段智能体运行记录</summary><AgentRunTrace :runs="runs" :suggestions="suggestions" :artifacts="artifacts" :step="activeStep" :pending="agentPending" :round="teachingMode?agilePlan?.current_iteration:undefined"/></details>
   <section v-if="latest('Verification')&&['verification','runtime-outcome'].includes(activeStep)" class="student-verification" aria-label="本轮验证结果"><h2>本轮代码验证：{{latest('Verification')?.data.status==='PASS'?'通过':'未通过'}}</h2><p>{{latest('Verification')?.data.status==='PASS'?'当前代码版本已经通过验证，接下来用运行证据检查实际效果。测试通过不等于用户问题已经解决。':'请先对照预期与实际定位失败，修改后重新验证；不要把失败或未知当作完成。'}}</p><details><summary>逐项查看验证依据</summary><div v-for="(row,index) in latest('Verification')?.data.evidence_matrix||[]" :key="index"><b>{{row.intent_clause}}</b><p>{{statusNames[row.result]||naturalScalar(row.result)}}</p></div><NaturalData :value="latest('Verification')?.data"/></details></section>
   <LearningWorkspace v-if="project" :key="`${projectId}:${projectRound}:${activeStep}`" :project-id="projectId" :round="projectRound" :stage="activeStep"
    :contract-hash="project.details?.decision_selection?.contract_hash" :closed="teachingMode&&project.details?.teaching_round_status==='COMPLETED'"
    :teaching-mode="teachingMode" :example="!!project.details?.v2_case||project.source_type==='benchmark'" :repository="project.repository"
    :formal-completed="stageCompleted" :busy="busy" :materials-key="learningMaterialsKey"
    @action="studentAction" @material="teachingPanel?.showMaterial($event)" @changed="act(refresh)" @navigate="selectStep"/><PropertyCasePanel ref="propertyPanel" v-if="isProperty" :key="projectId" :project-id="projectId" :stage="activeStep" :artifacts="artifacts" @changed="act(refresh)" @navigate="selectStep" @forked="enterProject"/>
   <CampusCasePanel ref="campusPanel" v-else-if="isCampus" :key="projectId" :project-id="projectId" :stage="activeStep" :artifacts="artifacts" @changed="act(refresh)" @navigate="selectStep" @forked="enterProject"/>
   <section v-if="stageCompleted&&showCompleted" class="property-card completed-stage-result"><h3>本阶段已完成成果</h3><article v-for="item in completedStageArtifacts" :key="item.id"><h4>{{item.title}}</h4><MaterialDocument v-if="item.kind==='Evidence'" :title="item.title" :data="item.data"/><NaturalData v-else :value="item.data"/></article><el-button v-if="canAct" @click="beginAnalysis()">创建本阶段新修订</el-button></section><details v-if="activeStep!=='next-change'" class="unified-analysis" :class="{'property-workflow':teachingMode}" :open="!hasEngineering||['project-context','problem-evidence'].includes(activeStep)"><summary>{{analysisTitle}}</summary>


   <div v-if="assembled.missing?.length&&!stageCompleted" class="gate-warning"><b>开始分析前需要补充资料</b><span v-for="m in assembled.missing" :key="m">缺少 {{m}}</span></div>
   <section class="workspace-grid"><article class="stage-card"><h2>本阶段参考资料</h2><p>分析前先核对这些资料是否准确、完整。</p><div v-if="!assembled.sources?.length" class="quiet">项目说明和代码仓库已准备</div><details class="source-item" v-for="o in assembled.sources" :key="o.id"><summary>{{o.title}}</summary><MaterialDocument :title="o.title" :data="o.data"/></details><el-collapse><el-collapse-item title="查看详细输入要求"><p>必需资料：{{sourceListNames(definition?.required_input)}}</p><p>可选资料：{{sourceListNames(definition?.optional_input)}}</p></el-collapse-item></el-collapse></article>
    <article class="stage-card"><h2>本阶段要完成什么</h2><p>{{lesson.done}}</p><div class="trace-chip">使用方法，{{skillNames[definition?.skill]||'确定性验证'}}</div><div class="trace-chip">参考内容，{{definition?.ai_context?.join('，')||'代码版本与测试结果'}}</div></article>
    <article class="stage-card"><h2>填写方式</h2><template v-if="project.details.ai?.enabled"><el-tag>智能模型先填写</el-tag><p>{{providerNames[project.details.ai.provider]||'智能模型服务'}}，{{project.details.ai.model}}</p><div v-for="s in suggestions.filter((x:any)=>x.workflow_step===activeStep)" :key="s.id" class="suggestion"><b>{{statusNames[s.status]||s.status}}</b><span>模型已生成候选内容，最终以你的确认结果为准。</span></div></template><template v-else><el-tag type="info">你来手工填写</el-tag><p>系统会提供结构化表单，不需要接口密钥。</p></template><p class="policy">无论哪种方式，都必须由你检查并确认后才会进入下一步。</p></article>
    <article class="stage-card output-card"><h2>本步确认结果</h2><div v-for="o in artifacts.filter(x=>x.workflow_step===activeStep&&x.current_iteration!==false&&x.current_result!==false)" :key="o.id" class="output-item"><small>{{labels[o.kind]||'工程记录'}}</small><b>{{o.title}}</b><el-tag size="small">{{statusNames[o.status]||naturalScalar(o.status)}}</el-tag><div v-if="o.kind==='Verification'" class="matrix-row" v-for="(row,index) in o.data.evidence_matrix" :key="index"><b>{{row.level.replace('L','第')}}级</b><span>{{row.intent_clause}}</span><em>{{statusNames[row.result]||naturalScalar(row.result)}}</em></div><details><summary>查看完整内容</summary><MaterialDocument v-if="o.kind==='Evidence'" :title="o.title" :data="o.data"/><NaturalData v-else :value="o.data"/></details></div><div v-if="!artifacts.some(x=>x.workflow_step===activeStep&&x.current_iteration!==false&&x.current_result!==false)" class="quiet">确认当前任务后，正式结果会显示在这里</div></article></section>
   <section v-if="activeStep==='software-change'&&openChange&&!isCampus" class="action-context"><div><b>已记录修改前版本</b><span>{{openChange.data.baseline_commit}}</span></div><el-button type="primary" :disabled="teachingMode&&!openChange.data.implementation_submitted" @click="selectStep('verification')">修改已提交，进入验证</el-button></section><section v-if="activeStep==='verification'&&(!isCampus||(latest('Verification')&&project.details.ai?.enabled))" class="action-context verification-actions"><template v-if="isExample&&openChange"><div><b>示例项目快捷操作</b><span>无需打开开发工具，系统会应用预置的并发安全修复并创建提交。</span></div><el-button type="primary" @click="applyDemoFix">一键应用演示修复</el-button></template><el-input v-else-if="!isCampus" v-model="finalRef" placeholder="最终提交编号；留空表示当前版本"/><el-button v-if="latest('Verification')&&project.details.ai?.enabled" @click="explainVerification">解释验证结果（不改变判定）</el-button></section>

   </details>
   <EngineeringWorkspace v-if="!teachingMode" :key="projectId" v-show="activeAreas.length" :project-id="projectId" :repository="project?.repository" :area="currentArea" :sections="activeAreas" :artifacts="artifacts" embedded @navigate="navigateEngineering" @trace="engineeringTrace=$event" @project-created="selectEngineeringProject" @changed="act(refresh)"/>
  </template></main></div>
</Transition>

<AISettings v-model="aiSettingsOpen" :project="aiTarget" :draft="aiDraft" @saved="applyAISettings" @prepared="prepareAISettings"/>
<ProjectCreateDialog v-model="creating" v-model:form="createForm" :busy="busy" :error="error" :ai-providers="aiProviders" :review-close="reviewClose" @create="createProject" @configure-ai="openAI(true)"/>
<StageReviewDialog v-model="reviewOpen" v-model:fields="fields" v-model:checks="checks"
 :teaching-mode="teachingMode" :has-candidate="!!candidate" :busy="busy" :error="error" :run="run" :skill="skill"
 :stage="activeStep" :round="teachingMode?projectRound:undefined" :agent-pending="agentPending"
 :runs="runs" :suggestions="suggestions" :artifacts="artifacts" :walkthrough-inputs="walkthroughInputs"
 :field-entries="fieldEntries" :review-validation="reviewValidation" :command-issues="commandIssues"
 :reference-filled="referenceFilled" :missing-fields="missingFields" :draft-stored="draftStored" :can-finish="canFinish"
 :review-close="reviewClose" @fill-reference="fillReference" @clear-reference="clearReference"
 @save-requirement="saveRequirementDraft" @save-draft="saveReviewDraft" @finish="finish"/>
<el-dialog v-model="evidenceOpen" :title="'为“'+project?.name+'”添加原始证据'" :close-on-click-modal="false" :before-close="reviewClose"><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-form label-position="top"><el-form-item label="标题"><el-input v-model="evidenceForm.title"/></el-form-item><el-form-item label="类型"><el-select v-model="evidenceForm.type"><el-option v-for="t in evidenceTypes" :key="t.value" :value="t.value" :label="t.label"/></el-select></el-form-item><el-form-item label="内容"><el-input v-model="evidenceForm.content" type="textarea" :rows="8"/></el-form-item></el-form><template #footer><span>未保存内容只在此项目和当前标签页保留。</span><el-button :disabled="busy" @click="evidenceOpen=false">暂存并关闭</el-button><el-button type="primary" :loading="busy" :disabled="busy||!evidenceForm.title.trim()||!evidenceForm.content.trim()" @click="saveEvidence">保存证据</el-button></template></el-dialog>
<el-dialog v-model="runtimeOpen" title="录入变更后运行证据" :close-on-click-modal="false" :before-close="reviewClose"><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-form label-position="top"><el-form-item label="对应验证"><el-select v-model="runtimeForm.verification_id"><el-option v-for="v in artifacts.filter(x=>x.kind==='Verification')" :key="v.id" :label="v.title" :value="v.id"/></el-select></el-form-item><el-form-item label="标题"><el-input v-model="runtimeForm.title"/></el-form-item><el-form-item label="观察"><el-input v-model="runtimeForm.content" type="textarea"/></el-form-item><NumberEntries v-model="runtimeForm.metrics" label="运行指标（可选）"/></el-form><template #footer><el-button type="primary" :loading="busy" :disabled="busy||!runtimeForm.metrics||!runtimeForm.title.trim()||!runtimeForm.content.trim()||!runtimeForm.verification_id" @click="saveRuntime">保存运行证据</el-button></template></el-dialog>
<el-drawer v-model="traceOpen" title="项目全过程追溯" size="min(1100px,96vw)">
 <el-tabs v-model="traceTab">
  <el-tab-pane label="当前项目记录" name="records"><AgentRunTrace :runs="runs" :suggestions="suggestions" :artifacts="artifacts"/><h2>分析与确认记录</h2><div class="trace-row" v-for="o in artifacts" :key="o.id"><span>{{o.sources.map(id=>artifacts.find(x=>x.id===id)?.title||'已有项目记录').join('、')||'原始输入'}}</span><b>→</b><button>{{labels[o.kind]||'工程记录'}}，{{o.title}}</button></div><h2>规则、代码与测试</h2><div v-for="o in engineeringTrace.objects" :key="o.id" class="trace-row"><span>{{o.title}}</span><b>→</b><span>第 {{o.number}} 次修订</span></div><h2>当前关系</h2><NaturalData :value="engineeringTrace.relations"/><h2>版本与操作记录</h2><p>时间均为北京时间。</p><details v-for="e in engineeringTrace.events" :key="e.id"><summary>{{formatDateTime(e.created_at)}}，{{naturalScalar(e.kind)}}</summary><NaturalData :value="e.details"/></details></el-tab-pane>
  <el-tab-pane label="跨轮来源时间线" name="timeline" lazy>
   <LearningTimeline v-if="traceOpen" :project-id="projectId" @navigate="openTimelineSource"/>
  </el-tab-pane>
 </el-tabs>
</el-drawer>
<el-dialog v-model="timelineSourceOpen" :title="timelineSourceTitle" width="min(860px,100vw)" class="material-reader-dialog" append-to-body>
 <p v-if="timelineSourceCommit">固定提交 <code style="overflow-wrap:anywhere">{{timelineSourceCommit}}</code></p>
 <p v-if="timelineSourceError" role="alert">{{timelineSourceError}}</p>
 <pre v-else-if="timelineSourceLines" style="white-space:pre-wrap;overflow-wrap:anywhere">{{timelineSourceLines}}</pre>
 <NaturalData v-else-if="timelineSource" :value="timelineSource"/>
</el-dialog>
<el-button v-if="projectId&&activeStep==='problem-evidence'" class="floating-evidence" type="primary" @click="openEvidence">添加原始证据</el-button>
<el-dialog v-model="deletionOpen" title="删除项目" width="min(500px,94vw)" :close-on-click-modal="false" :close-on-press-escape="!deleting" :show-close="!deleting" :before-close="reviewClose">
 <p class="delete-project-name">确定删除项目“<strong>{{deletionTarget?.name}}</strong>”？</p>
 <el-alert title="删除后无法在界面中恢复" type="warning" show-icon :closable="false"/>
 <p>该项目的需求、证据、分析草稿、版本记录、学习记录和运行记录将一并删除。</p>
 <p>关联的本地代码仓库和源文件将保留。</p>
 <el-alert v-if="deletionError" :title="deletionError" type="error" role="alert" show-icon :closable="false"/>
 <template #footer><el-button :disabled="deleting" @click="deletionOpen=false">取消</el-button><el-button type="danger" :loading="deleting" :disabled="busy&&!deleting" @click="confirmProjectDeletion">{{deleting?'正在删除':'确认删除'}}</el-button></template>
</el-dialog>
<LearningGuide v-model="guideOpen" :project-name="project?.name" :current-round="projectRound" :current-stage="activeStep" :teaching="teachingMode" :closed="project?.details?.teaching_round_status==='COMPLETED'" :steps="workflow.steps" @navigate="navigateFromGuide" @open-workspace="guideOpen=false;openWorkspace()" @open-ai="guideOpen=false;openAI()"/>
</div>
</template>
