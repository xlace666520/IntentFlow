<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref,watch,nextTick} from 'vue'
import {ElMessage,ElMessageBox} from 'element-plus'
import {readApiResponse} from './apiResponse'
import {decodeField,needsValue,editableFields,restoreFields,supplementFields,undoSupplement,commandErrors} from './forms'
import EngineeringWorkspace from './EngineeringWorkspace.vue'
import HomeLanding from './home/HomeLanding.vue'
import HomeTeachingFramework from './home/HomeTeachingFramework.vue'
import PropertyCasePanel from './PropertyCasePanel.vue'
import StudentCoach from './StudentCoach.vue'
import LearningWorkspace from './LearningWorkspace.vue'
import LearningGuide from './LearningGuide.vue'
import AISettings from './AISettings.vue'
import WorkspaceCoreVisual from './WorkspaceCoreVisual.vue'
import PracticeCaseShowcase from './PracticeCaseShowcase.vue'
import {practiceCases} from './practiceCases'
import {stages,areas,stageForArea} from './journey'
import {formatDateTime,stageGuidance} from './presentation'
import NumberEntries from './NumberEntries.vue'
import MarkdownContent from './MarkdownContent.vue'
import MaterialDocument from './MaterialDocument.vue'
import NaturalData from './NaturalData.vue'
import AnalysisWalkthrough from './AnalysisWalkthrough.vue'
import {naturalScalar} from './naturalData'
import AgentRunTrace from './AgentRunTrace.vue'
import CandidateViewer from './CandidateViewer.vue'
import TextEntries from './TextEntries.vue'
import {readSession,writeSession,removeSession,removeProjectSession} from './session'
import {iterationGoals,iterationTitle,iterationReading,propertyIterationGoals,requiredIterations} from './agile'
import {homeProjects,readSidebarCollapsed,writeSidebarCollapsed} from './uiLayout'
declare const __INTENTFLOW_VERSION__: string
const appVersion=__INTENTFLOW_VERSION__
const sidebarCollapsed=ref(false),projectSelect=ref<any>(null)
function browserStorage(){try{return window.localStorage}catch{return null}}
function toggleSidebar(){sidebarCollapsed.value=!sidebarCollapsed.value;writeSidebarCollapsed(browserStorage(),sidebarCollapsed.value)}
async function expandSidebar(focusProject=false){sidebarCollapsed.value=false;writeSidebarCollapsed(browserStorage(),false);if(focusProject){await nextTick();projectSelect.value?.focus?.()}}
const propertyPanel=ref<InstanceType<typeof PropertyCasePanel>|null>(null)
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
const guideOpen=ref(false), aiSettingsOpen=ref(false), aiTargetId=ref('')
const deletionOpen=ref(false),deleting=ref(false),deletionError=ref(''),deletionTarget=ref<{id:string;name:string}|null>(null)
watch(projectId,()=>{selectedIteration.value=1})
const run=ref<any>(null),skill=ref<any>(null),fields=ref<Record<string,string>>({}),checks=ref<boolean[]>([])
const referenceFilled=ref<string[]>([])
const referenceValues=ref<Record<string,string>>({})
const draftRevision=ref(0),reviewValidation=ref<any[]>([]),showCompleted=ref(false)
const stageCompleted=computed(()=>definition.value?.status==='completed')
const completedStageArtifacts=computed(()=>artifacts.value.filter(a=>a.workflow_step===activeStep.value&&a.current_iteration!==false&&a.current_result!==false))
const reviewSourcePanel=ref<HTMLElement|null>(null)
const finalRef=ref(''),projectDescription=ref(''),createForm=ref({name:'',description:'',mode:'property',repository:'',branch:'',base_commit:'',problem_statement:'',raw_materials:'',manifest_path:'',iteration_count:4,iteration_length_weeks:2,iteration_goals:[...propertyIterationGoals],ai_enabled:false,ai_provider:'bigmodel',ai_model:'glm-4-flash-250414',api_key:''})
watch(creating,visible=>{if(!visible){createForm.value.api_key='';createForm.value.ai_enabled=false}})
const evidenceForm=ref({title:'',type:'User Feedback',content:''}),runtimeForm=ref({title:'',verification_id:'',content:'',metrics:'{}'})
watch(evidenceForm,value=>{if(projectId.value)writeSession(`evidence:${projectId.value}`,value)},{deep:true,flush:'sync'})
watch(runtimeForm,value=>{if(projectId.value)writeSession(`runtime:${projectId.value}`,value)},{deep:true,flush:'sync'})
const project=computed(()=>projects.value.find(p=>p.id===projectId.value)),definition=computed(()=>workflow.value.steps?.find((s:any)=>s.id===activeStep.value))
const aiTarget=computed(()=>projects.value.find(p=>p.id===aiTargetId.value))
const aiDraft=computed(()=>({enabled:createForm.value.ai_enabled,provider:createForm.value.ai_provider,model:createForm.value.ai_model,api_key:createForm.value.api_key}))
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
const exampleProject=computed(()=>[...projects.value].reverse().find(p=>p.details?.example_kind==='property-management'))
const isExample=computed(()=>project.value?.details?.dataset_name==='intentflow-examples'&&project.value?.details?.instance_id==='campus-activity-001')
const caseBrief=computed(()=>isProperty.value?practiceCases.property:isExample.value?practiceCases.campus:undefined)
const agilePlan=computed(()=>project.value?.details?.agile)
const plannedIterations=computed(()=>agilePlan.value?.iterations||requiredIterations.map(item=>({...item,length_weeks:2})))
const projectRound=computed(()=>agilePlan.value?.current_iteration||1)
watch(()=>project.value?.details?.teaching_round,(number,old)=>{if(number)selectedIteration.value=number;if(number&&old!==undefined&&number!==old){previewMaterials.value=[];activeStep.value='project-context';evidenceForm.value={title:'',type:'User Feedback',content:''};runtimeForm.value={title:'',verification_id:'',content:'',metrics:'{}'};void loadInput()}},{flush:'post'})
const selectedIterationPlan=computed(()=>plannedIterations.value.find((item:any)=>item.number===selectedIteration.value)||plannedIterations.value[0])
const previewMaterials=ref<any[]>([]),previewSnapshot=ref<any>(null)
const selectedReading=computed(()=>isProperty.value?{focus:[selectedIterationPlan.value?.goal||''],propertyFiles:[]}:iterationReading[selectedIteration.value]||{focus:['根据上一轮的反馈和证据，确定可验证的改进目标。'],propertyFiles:[]})
const iterationMaterials=computed(()=>{
 const evidence=selectedIteration.value===(agilePlan.value?.current_iteration||1)?artifacts.value.filter(item=>item.kind==='Evidence'):previewMaterials.value
 if(!isProperty.value)return evidence
 return evidence.filter(item=>item.data?.teaching_round===selectedIteration.value)
})
const completedCount=computed(()=>workflow.value.steps?.filter((s:any)=>s.status==='completed').length||0)
const progressPercent=computed(()=>Math.round(completedCount.value/8*100))
const labels:Record<string,string>={Context:'正式项目上下文',Problem:'正式问题',Specification:'正式需求规格',EngineeringIntent:'正式工程意图',ChangeRecord:'变更记录',Verification:'验证结果',RuntimeEvidence:'运行证据',EngineeringEvaluation:'工程评估',Evidence:'原始证据',CandidateProblem:'候选问题',ChangeProposal:'变更提案',Requirement:'需求'}
const sourceTypes:Record<string,string>={blank:'空白项目',git:'版本库项目',benchmark:'基准案例',property:'物业管理示例',case:'教学案例'}
const statusNames:Record<string,string>={GENERATED:'已生成',ACCEPTED:'已接受',EDITED:'已编辑',REJECTED:'已拒绝',CONFIRMED:'已确认',PASS:'通过',WARNING:'警告',OPEN:'待完成',VERIFIED:'已验证'}
const enumNames:Record<string,string>={GO:'通过',OBSERVE:'观察',REJECT:'拒绝',CLOSE:'结束',ADJUST:'调整',ROLLBACK:'回退到上一版本',BLOCKING:'本轮阻断问题',BACKLOG:'后续积压事项',OBSERVATION:'待观察事项'}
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
 if(!isProperty.value&&hasEngineering.value&&tasks.length){if(tasks.every((t:any)=>t.state==='已完成'))return '已有成果';if(tasks.some((t:any)=>t.state==='待复验'))return '需要复验';return tasks.some((t:any)=>t.state==='可开始')?'有待办任务':'待前序成果'}
 return s.status==='completed'?'已完成约定成果':s.status==='blocked'?'待补充资料':'可开始'
}
const guide=computed(()=>{
 const base=guideText[activeStep.value]||guideText['project-context']
 if(!isProperty.value)return base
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
async function chooseExample(){if(!exampleProject.value){await act(async()=>{const p=await api('/projects','POST',{name:practiceCases.property.title,description:practiceCases.property.assignment,mode:'property'});projectId.value=p.id;activeStep.value='project-context';await refresh()});return}projectId.value=exampleProject.value.id;activeStep.value='project-context';finalRef.value='';await act(refresh)}
async function chooseCampusExample(){
 await act(async()=>{
  const created=await api('/projects','POST',{name:practiceCases.campus.title,description:practiceCases.campus.assignment,mode:'case'})
  projectId.value=created.id
  activeStep.value='project-context'
  finalRef.value=''
  followStage()
  await refresh()
 })
}
function startNewPropertyDemo(){createForm.value={...createForm.value,name:`青禾社区物业智能演示 ${new Date().toLocaleString('zh-CN',{hour12:false})}`,description:'在脚手架上完成物业报修核心闭环，保留需求、设计、实现、测试和运行证据。',mode:'property',problem_statement:'',raw_materials:'',iteration_count:4,iteration_length_weeks:2,iteration_goals:[...propertyIterationGoals],ai_enabled:false,api_key:''};openAI(true)}
async function selectStep(id:string){if(busy.value)return;showCompleted.value=false;activeStep.value=id;followStage();await act(loadInput);await nextTick();document.querySelector('.stage-overview')?.scrollIntoView({block:'nearest'})}
function projectType(p:any){
 if(p.details?.example_kind==='property-management')return '物业管理示例'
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
function applyAISettings(id:string,settings:{enabled:boolean;provider:string;model:string;has_key:boolean}){
 const target=projects.value.find(p=>p.id===id)
 if(target)target.details={...target.details,ai:settings}
 ElMessage.success('已保存 AI 接口设置')
}
function prepareAISettings(draft:{enabled:boolean;provider:string;model:string;api_key:string}){
 Object.assign(createForm.value,{ai_enabled:draft.enabled,ai_provider:draft.provider,ai_model:draft.model,api_key:draft.api_key})
 creating.value=true
}
async function navigateFromGuide(round:number,id:string){
 guideOpen.value=false
 if(isProperty.value&&(round<projectRound.value||project.value?.details?.teaching_round_status==='COMPLETED')){
  await selectRound(round,true)
  document.getElementById('iteration-preview')?.scrollIntoView({block:'start'})
 }else{
  await selectStep(id)
 }
}
function onModeChange(mode:string){if(['case','property'].includes(mode)&&!createForm.value.name.trim()){createForm.value.name=mode==='property'?'我的物业管理实践':'校园报名旧示例';createForm.value.description=mode==='property'?'完成居民提交、客服受理派单、维修处理和居民确认的最小可用版本。':'跟随页面引导完成四轮敏捷迭代'}if(['case','property'].includes(mode)){createForm.value.iteration_count=4;createForm.value.iteration_length_weeks=2;createForm.value.iteration_goals=mode==='property'?[...propertyIterationGoals]:iterationGoals(4)}}
function resizeIterationGoals(){createForm.value.iteration_goals=iterationGoals(createForm.value.iteration_count,createForm.value.iteration_goals)}
async function createProject(){await act(async()=>{const body={...createForm.value,api_key:createForm.value.ai_enabled?createForm.value.api_key:'',base_commit:createForm.value.base_commit||'HEAD',raw_materials:createForm.value.raw_materials.split(/\r?\n/).map(item=>item.trim()).filter(Boolean)};const p=await api('/projects','POST',body);projectId.value=p.id;activeStep.value='project-context';creating.value=false;await refresh();ElMessage.success('项目已创建，请先核对项目背景')})}
function openEvidence(){evidenceOpen.value=true}
function openRuntime(){runtimeForm.value.verification_id=runtimeForm.value.verification_id||latest('Verification')?.id||'';runtimeOpen.value=true}
async function saveEvidence(){await act(async()=>{await api(`/projects/${projectId.value}/evidence`,'POST',evidenceForm.value);removeSession(`evidence:${projectId.value}`);evidenceForm.value={title:'',type:'User Feedback',content:''};evidenceOpen.value=false;await refresh()})}
async function saveProjectDescription(){await act(async()=>{await api(`/projects/${projectId.value}`,'PATCH',{description:projectDescription.value.trim()});projectDescription.value='';await refresh();ElMessage.success('项目说明已保存，可以开始项目理解')})}
async function beginAnalysis(manual=false){
 if(busy.value)return
 draftRevision.value=0
 reviewValidation.value=[]
 if(currentDraft.value){
  await act(async()=>{await resume(currentDraft.value)})
  return
 }
 agentPending.value=!manual&&!!project.value?.details?.ai?.enabled
 try{
  await act(async()=>{
   run.value=await api(`/projects/${projectId.value}/workflow/${activeStep.value}/runs`,'POST',{mode:agentPending.value?'llm':'manual'})
   skill.value=skills.value.find(s=>s.id===run.value.skill_id)
   fields.value=restoreFields(fieldEntries.value)
   referenceFilled.value=[]
   referenceValues.value={}
   checks.value=skill.value.checklist.map(()=>false)
   reviewOpen.value=true
   await refresh()
  })
 }finally{agentPending.value=false}
}

function fieldTitle(key:string,schema:any){return ({preservation_tests:'保护行为测试（每行 JSON 参数数组）',acceptance_tests:'验收测试（每行 JSON 参数数组）',invariant_tests:'不变量测试（每行 JSON 参数数组）'} as any)[key]||schema.title}
const commandIssues=computed(()=>Object.fromEntries(fieldEntries.value.filter(([,schema])=>schema.type==='array'&&schema.items?.type==='array').map(([key])=>[key,commandErrors(fields.value[key]||'')])))
function errorField(path:string){const key=path.split(/[.\[]/)[0];return skill.value?.output_schema?.properties?.[key]?.title||path}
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
 const remote=isProperty.value?await api(`/projects/${projectId.value}/runs/${r.id}/draft`):null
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
async function saveReviewDraft(){if(!isProperty.value){reviewOpen.value=false;return}await act(async()=>{const saved=await api(`/projects/${projectId.value}/runs/${run.value.id}/draft`,'PUT',{revision:draftRevision.value,fields:fields.value,checks:checks.value,referenceValues:referenceValues.value});draftRevision.value=saved.revision;reviewValidation.value=saved.validation_errors||[];writeSession(`review:${projectId.value}:${run.value.id}`,{fields:fields.value,checks:checks.value,revision:saved.revision,referenceFilled:referenceFilled.value,referenceValues:referenceValues.value});reviewOpen.value=false;ElMessage.success('草稿已保存，可继续审阅。')})}
const reviewClose=(done:()=>void)=>{if(!busy.value)done()}
async function saveRequirementDraft(){await act(async()=>{const output=Object.fromEntries(fieldEntries.value.map(([k,s])=>[k,decodeField(fields.value[k]||'',s)]));await api(`/projects/${projectId.value}/property/requirement-draft`,'POST',{requirement_run_id:run.value.id,output});reviewOpen.value=false;await refresh();await propertyPanel.value?.reload();ElMessage.success('草稿已保存，请体验后记录发现，再回到表单正式确认。')})}
async function selectRound(number:number,includeCurrentFrozen=false){
 if(busy.value)return;selectedIteration.value=number;previewMaterials.value=[];previewSnapshot.value=null
 if(!isProperty.value||number>projectRound.value||(number===projectRound.value&&(!includeCurrentFrozen||project.value?.details?.teaching_round_status!=='COMPLETED')))return
 const pid=projectId.value
 await act(async()=>{const [materials,snapshot]=await Promise.all([api(`/projects/${pid}/property/rounds/${number}/materials`),api(`/projects/${pid}/teaching/rounds/${number}`)]);if(projectId.value===pid&&selectedIteration.value===number){previewMaterials.value=materials;previewSnapshot.value=snapshot}})
}
const previousStage=computed(()=>workflow.value.steps[stepNumber.value-2])
const startLabel=computed(()=>stageCompleted.value?'查看已完成成果':currentDraft.value?'继续审阅草稿':actionLabel.value)
watch([projectId,activeStep,currentArea],()=>{if(projectId.value){writeSession('location',{projectId:projectId.value,step:activeStep.value,area:currentArea.value})}},{flush:'post'})

async function finish(decision:'accept'|'reject'){await act(async()=>{if(decision==='reject')await ElMessageBox.confirm('放弃后，此草稿中的填写内容将不再用于本次分析。若想稍后继续，请选择“暂存并关闭”。','放弃本次内容',{confirmButtonText:'确认放弃',cancelButtonText:'继续编辑',type:'warning'});const output=decision==='reject'?{}:Object.fromEntries(fieldEntries.value.map(([k,s])=>[k,decodeField(fields.value[k]||'',s)]));await api(`/projects/${projectId.value}/runs/${run.value.id}/review`,'POST',{decision,output,checklist:checks.value});removeSession(`review:${projectId.value}:${run.value.id}`);reviewOpen.value=false;await refresh(true);ElMessage.success(decision==='accept'?'已确认正式输出':'候选已拒绝')})}
async function startChange(){const intent=latest('EngineeringIntent');if(!intent)return;await act(async()=>{await api(`/projects/${projectId.value}/changes`,'POST',{intent_id:intent.id,branch:''});await refresh();ElMessage.success('修改前版本已记录，请在本阶段完成并提交代码修改')})}
async function applyDemoFix(){await act(async()=>{const result=await api(`/projects/${projectId.value}/demo/apply-fix`,'POST');finalRef.value=result.commit;ElMessage.success(result.changed?'演示修复已应用并提交，可以执行验证了':'演示修复已经存在，可以执行验证了');await refresh()})}
async function verify(){const change=openChange.value;if(!change)return;await act(async()=>{await ElMessageBox.confirm('将在固定提交的临时副本执行真实测试。本机执行不是安全沙箱，请只运行你信任的项目。','确定性验证',{confirmButtonText:'执行验证',cancelButtonText:'取消'});await api(`/projects/${projectId.value}/changes/${change.id}/verify`,'POST',{final_commit:finalRef.value||'HEAD',execute_tests:true});await refresh(true)})}
async function saveRuntime(){await act(async()=>{await api(`/projects/${projectId.value}/runtime`,'POST',{...runtimeForm.value,metrics:JSON.parse(runtimeForm.value.metrics)});removeSession(`runtime:${projectId.value}`);runtimeForm.value={title:'',verification_id:'',content:'',metrics:'{}'};runtimeOpen.value=false;await refresh(true)})}
async function explainVerification(){const v=latest('Verification');if(!v)return;await act(async()=>{await api(`/projects/${projectId.value}/verification/explain`,'POST',{verification_id:v.id});await refresh()})}
function primary(){if(stageCompleted.value){showCompleted.value=true;void nextTick().then(()=>document.querySelector('.completed-stage-result')?.scrollIntoView({block:'start'}));return}if(['project-context','problem-evidence','specification','engineering-intent'].includes(activeStep.value))return beginAnalysis();if(activeStep.value==='software-change')return isProperty.value&&openChange.value?propertyPanel.value?.finalize():startChange();if(activeStep.value==='verification')return verify();if(activeStep.value==='runtime-outcome'){if(!latest('RuntimeEvidence')){if(isProperty.value)return studentAction('experiment');openRuntime();return}return beginAnalysis()}activeStep.value='problem-evidence';return loadInput()}
const actionLabel=computed(()=>({"project-context":"开始项目理解","problem-evidence":"开始问题分析","specification":"开始形成需求规格","engineering-intent":"开始设计工程意图","software-change":isProperty.value?(openChange.value?'登记最终提交':'记录修改前版本'):isExample.value?'记录修改前版本，进入示例变更':'记录修改前版本，开始外部变更',"verification":"执行确定性验证","runtime-outcome":latest('RuntimeEvidence')?'开始效果评估':isProperty.value?'前往业务运行':'录入修改后的运行证据',"next-change":"返回问题与证据"} as any)[activeStep.value])
onMounted(()=>{
 document.documentElement.classList.add('if-home-first')
 window.setTimeout(()=>document.documentElement.classList.remove('if-home-first'),600)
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
      <p>挑一个具体问题开始：从头交付物业报修流程，或接手校园报名代码、修复超额报名。</p>
      <PracticeCaseShowcase :busy="busy" @property="chooseExample" @campus="chooseCampusExample"/>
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
          <p>可先体验完整物业示例，或创建自己的项目。</p>
        </div>
      </section>
      <section class="home-secondary" aria-label="辅助入口" :inert="busy">
        <button type="button" @click="creating=true"><b>创建新项目</b><span>带着自己的业务问题开始，按阶段积累材料和成果。</span></button>
        <button type="button" @click="guideOpen=true"><b>学习与操作帮助</b><span>了解八阶段任务、完成条件和常见问题。</span></button>
        <details class="small-examples">
          <summary>其他小型练习</summary>
          <p>通过可运行领域案例练习规则、代码与测试的对应关系。</p>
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
  <div class="sidebar-footer"><span class="dot"></span> 学习、实践与复盘<br><small>IntentFlow · {{appVersion}}</small></div>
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
  <template v-else><section class="iteration-roadmap" aria-label="敏捷迭代计划"><div class="iteration-heading"><div><div class="eyebrow">敏捷交付路线</div><h2>{{plannedIterations.length}} 轮迭代计划</h2></div><p>每轮 {{agilePlan?.length_weeks||2}} 周；实际执行第 {{agilePlan?.current_iteration||1}} 轮</p></div><ol><li v-for="item in plannedIterations" :key="item.number" :class="{current:item.number===(agilePlan?.current_iteration||1),selected:item.number===selectedIteration}"><button type="button" :aria-pressed="item.number===selectedIteration" aria-controls="iteration-preview" @click="selectRound(item.number)"><span>第 {{item.number}} 轮 <small v-if="item.number===(agilePlan?.current_iteration||1)">{{project.details?.teaching_round_status==='COMPLETED'?'已结束':'正在执行'}}</small></span><b>{{item.title}}</b><span class="iteration-goal">{{item.goal}}</span><em>查看本轮材料</em></button></li></ol><div id="iteration-preview" class="iteration-preview" aria-live="polite"><div class="iteration-preview-heading"><div><span>第 {{selectedIteration}} 轮 · 材料预览</span><h3>{{selectedIterationPlan?.title}}</h3></div><small>{{selectedIteration===(agilePlan?.current_iteration||1)?'当前执行轮次':'计划轮次'}}</small></div><p>{{selectedIterationPlan?.goal}}</p><p class="iteration-preview-note">仅可阅读当前或已结束轮次的独立材料；后续材料在开启对应轮次后释放。</p><ul><li v-for="focus in selectedReading.focus" :key="focus">{{focus}}</li></ul><div v-if="iterationMaterials.length&&(!isProperty||selectedIteration<(agilePlan?.current_iteration||1))" class="iteration-materials"><h4>{{isProperty?'已开放教学材料 · 来源分别标注':'本项目已有材料 · 跨轮参考'}}</h4><details v-for="material in iterationMaterials" :key="material.id"><summary>{{material.title}}</summary><MaterialDocument :title="material.title" :data="material.data"/></details></div><section v-if="previewSnapshot" class="frozen-round-preview"><h4>第 {{selectedIteration}} 轮已冻结成果 · 只读</h4><p>结束提交：{{previewSnapshot.round.snapshot.code_commit}}</p><p>{{previewSnapshot.round.summary}}</p><details v-for="a in previewSnapshot.artifacts" :key="a.id"><summary>{{a.title}}</summary><MaterialDocument v-if="a.kind==='Evidence'" :title="a.title" :data="a.data"/><NaturalData v-else :value="a.data"/></details></section><p v-if="!iterationMaterials.length" class="iteration-preview-empty">该轮材料尚未开放，或没有已加载材料。完成前一轮并显式开启后才能读取。</p></div></section><nav class="workflow-bar unified-journey" aria-label="当前迭代的项目流程"><button v-for="(s,i) in workflow.steps" :key="s.id" :class="[s.status,{active:s.id===activeStep}]" :aria-current="s.id===activeStep?'step':undefined" :disabled="busy" @click="selectStep(s.id)"><span>{{Number(i)+1}}</span><b>{{stages[s.id]||s.title}}</b><small>{{stageStatus(s)}}</small></button></nav>   <section class="coach stage-overview" v-if="activeStep!=='next-change'" aria-label="当前阶段任务"><div class="coach-icon">{{stepNumber}}</div><div class="coach-copy"><div class="eyebrow">第 {{agilePlan?.current_iteration||1}} 轮 · 当前任务</div><h2>{{guide.goal}}</h2><p>{{guide.how}}</p><strong>完成条件：{{lesson.done}}</strong><form v-if="activeStep==='project-context'&&!canAct&&!project?.repository&&!project?.description" class="inline-project-description" @submit.prevent="saveProjectDescription"><label>先补充项目说明<textarea v-model="projectDescription" rows="3" placeholder="说明主要用户、当前流程和这次想改进什么" required/></label><el-button native-type="submit" type="primary" :disabled="!projectDescription.trim()">保存项目说明</el-button></form></div><div class="coach-progress"><b>{{completedCount}} / 8</b><span>项阶段成果已完成</span><el-progress :percentage="progressPercent" :show-text="false"/><el-button type="primary" :loading="busy" :disabled="(!canAct&&!stageCompleted)||busy" @click="primary">{{startLabel}}</el-button><span v-if="!canAct&&!stageCompleted" class="blocked-help">请先完成前序阶段并补齐资料。<button v-if="previousStage" @click="selectStep(previousStage.id)">前往{{stages[previousStage.id]}}</button></span></div></section>
   <details v-if="caseBrief && activeStep==='project-context'" class="case-background">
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
   <details v-if="project.details.ai?.enabled" class="agent-run-details" :open="agentPending||runs.some((r:any)=>r.mode==='llm'&&r.workflow_step===activeStep)"><summary>查看本阶段智能体运行记录</summary><AgentRunTrace :runs="runs" :suggestions="suggestions" :artifacts="artifacts" :step="activeStep" :pending="agentPending" :round="isProperty?agilePlan?.current_iteration:undefined"/></details>
   <section v-if="latest('Verification')&&['verification','runtime-outcome'].includes(activeStep)" class="student-verification" aria-label="本轮验证结果"><h2>本轮代码验证：{{latest('Verification')?.data.status==='PASS'?'通过':'未通过'}}</h2><p>{{latest('Verification')?.data.status==='PASS'?'当前代码版本已经通过验证，接下来用运行证据检查实际效果。测试通过不等于用户问题已经解决。':'请先对照预期与实际定位失败，修改后重新验证；不要把失败或未知当作完成。'}}</p><details><summary>逐项查看验证依据</summary><div v-for="(row,index) in latest('Verification')?.data.evidence_matrix||[]" :key="index"><b>{{row.intent_clause}}</b><p>{{statusNames[row.result]||naturalScalar(row.result)}}</p></div><NaturalData :value="latest('Verification')?.data"/></details></section><StudentCoach v-if="project&&!isProperty" :key="projectId+activeStep" :project-id="projectId" :stage="activeStep" :example="isProperty||!!project.details?.v2_case||project.source_type==='benchmark'" :property="isProperty" :artifacts="artifacts" :repository="project.repository" :busy="busy" @action="studentAction" @material="propertyPanel?.showMaterial($event)" @navigate="selectStep" @changed="act(refresh)"/>
   <LearningWorkspace v-if="isProperty" :key="projectId+agilePlan?.current_iteration+activeStep" :project-id="projectId" :round="agilePlan?.current_iteration||1" :stage="activeStep" :closed="project.details?.teaching_round_status==='COMPLETED'" @material="propertyPanel?.showMaterial($event)"/><PropertyCasePanel ref="propertyPanel" v-if="isProperty" :key="projectId" :project-id="projectId" :stage="activeStep" :artifacts="artifacts" @changed="act(refresh)" @navigate="selectStep" @forked="enterProject"/><section v-if="stageCompleted&&showCompleted" class="property-card completed-stage-result"><h3>本阶段已完成成果</h3><article v-for="item in completedStageArtifacts" :key="item.id"><h4>{{item.title}}</h4><NaturalData :value="item.data"/></article><el-button v-if="canAct" @click="beginAnalysis">创建本阶段新修订</el-button></section><details v-if="activeStep!=='next-change'" class="unified-analysis" :class="{'property-workflow':isProperty}" :open="!hasEngineering||['project-context','problem-evidence'].includes(activeStep)"><summary>{{analysisTitle}}</summary>


   <div v-if="assembled.missing?.length&&!stageCompleted" class="gate-warning"><b>开始分析前需要补充资料</b><span v-for="m in assembled.missing" :key="m">缺少 {{m}}</span></div>
   <section class="workspace-grid"><article class="stage-card"><h2>本阶段参考资料</h2><p>分析前先核对这些资料是否准确、完整。</p><div v-if="!assembled.sources?.length" class="quiet">项目说明和代码仓库已准备</div><details class="source-item" v-for="o in assembled.sources" :key="o.id"><summary>{{o.title}}</summary><MaterialDocument :title="o.title" :data="o.data"/></details><el-collapse><el-collapse-item title="查看详细输入要求"><p>必需资料：{{sourceListNames(definition?.required_input)}}</p><p>可选资料：{{sourceListNames(definition?.optional_input)}}</p></el-collapse-item></el-collapse></article>
    <article class="stage-card"><h2>本阶段要完成什么</h2><p>{{lesson.done}}</p><div class="trace-chip">使用方法，{{skillNames[definition?.skill]||'确定性验证'}}</div><div class="trace-chip">参考内容，{{definition?.ai_context?.join('，')||'代码版本与测试结果'}}</div></article>
    <article class="stage-card"><h2>填写方式</h2><template v-if="project.details.ai?.enabled"><el-tag>智能模型先填写</el-tag><p>{{providerNames[project.details.ai.provider]||'智能模型服务'}}，{{project.details.ai.model}}</p><div v-for="s in suggestions.filter((x:any)=>x.workflow_step===activeStep)" :key="s.id" class="suggestion"><b>{{statusNames[s.status]||s.status}}</b><span>模型已生成候选内容，最终以你的确认结果为准。</span></div></template><template v-else><el-tag type="info">你来手工填写</el-tag><p>系统会提供结构化表单，不需要接口密钥。</p></template><p class="policy">无论哪种方式，都必须由你检查并确认后才会进入下一步。</p></article>
    <article class="stage-card output-card"><h2>本步确认结果</h2><div v-for="o in artifacts.filter(x=>x.workflow_step===activeStep&&x.current_iteration!==false&&x.current_result!==false)" :key="o.id" class="output-item"><small>{{labels[o.kind]||'工程记录'}}</small><b>{{o.title}}</b><el-tag size="small">{{statusNames[o.status]||naturalScalar(o.status)}}</el-tag><div v-if="o.kind==='Verification'" class="matrix-row" v-for="(row,index) in o.data.evidence_matrix" :key="index"><b>{{row.level.replace('L','第')}}级</b><span>{{row.intent_clause}}</span><em>{{statusNames[row.result]||naturalScalar(row.result)}}</em></div><details><summary>查看完整内容</summary><MaterialDocument v-if="o.kind==='Evidence'" :title="o.title" :data="o.data"/><NaturalData v-else :value="o.data"/></details></div><div v-if="!artifacts.some(x=>x.workflow_step===activeStep&&x.current_iteration!==false&&x.current_result!==false)" class="quiet">确认当前任务后，正式结果会显示在这里</div></article></section>
   <section v-if="activeStep==='software-change'&&openChange" class="action-context"><div><b>已记录修改前版本</b><span>{{openChange.data.baseline_commit}}</span></div><el-button type="primary" :disabled="isProperty&&!openChange.data.implementation_submitted" @click="selectStep('verification')">修改已提交，进入验证</el-button></section><section v-if="activeStep==='verification'" class="action-context verification-actions"><template v-if="isExample&&openChange"><div><b>示例项目快捷操作</b><span>无需打开开发工具，系统会应用预置的并发安全修复并创建提交。</span></div><el-button type="primary" @click="applyDemoFix">一键应用演示修复</el-button></template><el-input v-else v-model="finalRef" placeholder="最终提交编号；留空表示当前版本"/><el-button v-if="latest('Verification')&&project.details.ai?.enabled" @click="explainVerification">解释验证结果（不改变判定）</el-button></section>

   </details>
   <EngineeringWorkspace v-if="!isProperty" :key="projectId" v-show="activeAreas.length" :project-id="projectId" :repository="project?.repository" :area="currentArea" :sections="activeAreas" :artifacts="artifacts" embedded @navigate="navigateEngineering" @trace="engineeringTrace=$event" @project-created="selectEngineeringProject" @changed="act(refresh)"/>
  </template></main></div>
</Transition>

<el-dialog v-model="creating" class="project-create-dialog" title="创建 IntentFlow 项目" width="min(860px,96vw)" :close-on-click-modal="false" :before-close="reviewClose">
 <el-form :disabled="busy" label-position="top">
  <el-alert v-if="error" :title="error" type="error" :closable="false"/>
  <el-form-item label="你想从哪里开始？"><el-radio-group v-model="createForm.mode" @change="onModeChange"><el-radio-button value="property">物业管理示例</el-radio-button><el-radio-button value="case">校园报名旧示例</el-radio-button><el-radio-button value="blank">空白项目</el-radio-button><el-radio-button value="git">版本库项目</el-radio-button><el-radio-button value="benchmark">基准案例</el-radio-button></el-radio-group><div class="source-description">{{createForm.mode==='property'?'四轮体验物业报修改进：最小原型、前向部署访谈、数据需求、运行维护。':createForm.mode==='case'?'校园报名的小型并发修复练习，同样采用四轮计划。':createForm.mode==='git'?'从已有 Git 仓库开始，系统会读取目录、说明和历史。':createForm.mode==='benchmark'?'从符合格式的本地案例清单导入。':'从项目说明开始，代码仓库可以稍后连接。'}}</div></el-form-item>
  <div class="project-form-basics"><el-form-item label="项目名称"><el-input v-model="createForm.name" aria-label="项目名称" maxlength="200" placeholder="例如：青禾社区物业服务改进"/></el-form-item><el-form-item :label="createForm.mode==='property'?'本轮要解决的问题':'项目说明'"><el-input v-model="createForm.description" type="textarea" :rows="3" :placeholder="createForm.mode==='property'?'例如：让居民能查到报修工单的预计联系时间':'说明当前情况和希望改进的结果'"/></el-form-item></div>
  <template v-if="createForm.mode==='git'||createForm.mode==='blank'"><el-form-item :label="createForm.mode==='git'?'代码仓库网址或本地路径':'代码仓库（可选）'"><el-input v-model="createForm.repository"/></el-form-item><div class="form-two"><el-form-item label="分支（可选）"><el-input v-model="createForm.branch"/></el-form-item><el-form-item label="初始代码版本"><el-input v-model="createForm.base_commit" placeholder="留空表示使用当前版本"/></el-form-item></div></template>
  <el-form-item v-if="createForm.mode==='benchmark'" label="基准案例清单本地路径"><el-input v-model="createForm.manifest_path"/></el-form-item><el-form-item v-if="!['case','property'].includes(createForm.mode)" label="问题陈述"><el-input v-model="createForm.problem_statement" placeholder="用一句话说明当前结果与期望结果的差距"/></el-form-item><el-form-item v-if="!['case','property'].includes(createForm.mode)" label="原始材料（可选）"><TextEntries v-model="createForm.raw_materials" label="原始材料" placeholder="例如：访谈记录、运行日志或问题单"/></el-form-item>
  <h3 class="project-form-section">敏捷迭代计划</h3>
  <p v-if="['case','property'].includes(createForm.mode)" class="project-form-iteration-note">示例包含 4 轮实践，每轮 2 周。进入项目后可查看本轮材料、任务与验收条件。</p>
  <div v-else class="form-two"><el-form-item label="计划迭代轮数（至少 4 轮）"><el-select v-model="createForm.iteration_count" @change="resizeIterationGoals"><el-option v-for="n in [4,5,6,7,8]" :key="n" :value="n" :label="`${n} 轮`"/></el-select></el-form-item><el-form-item label="每轮周期"><el-select v-model="createForm.iteration_length_weeks"><el-option v-for="n in [1,2,3,4]" :key="n" :value="n" :label="`${n} 周`"/></el-select></el-form-item></div>
  <details class="project-iteration-details" :open="!['case','property'].includes(createForm.mode)">
   <summary>迭代目标</summary>
   <div class="iteration-editor" aria-label="迭代目标"><article v-for="(goal,index) in createForm.iteration_goals" :key="index"><span>第 {{index+1}} 轮</span><b>{{iterationTitle(index)}}</b><el-input v-if="!['case','property'].includes(createForm.mode)" v-model="createForm.iteration_goals[index]" :aria-label="`第 ${index+1} 轮目标`" placeholder="用一句话说明本轮要验证或交付什么"/><p v-else>{{goal}}</p></article></div>
  </details>
  <div class="project-form-ai">
   <div><b>AI 接口</b><p>{{createForm.ai_enabled?'已为此项目准备智能辅助，生成结果待人工确认。':'可先创建项目，再从工作台左栏配置模型。'}}</p></div>
   <el-button @click="openAI(true)">配置 AI 接口</el-button>
  </div>
 </el-form>
 <template #footer><el-button :disabled="busy" @click="creating=false">取消</el-button><el-button type="primary" :loading="busy" :disabled="busy||!createForm.name.trim()||(createForm.mode==='property'&&!createForm.description.trim())||(createForm.ai_enabled&&createForm.api_key.trim().length<8)" @click="createProject">创建并进入第 1 轮</el-button></template>
</el-dialog>
<el-dialog v-model="reviewOpen" :title="'确认'+(skill?.name||'分析结果')" width="min(1180px,96vw)" class="review-dialog" :close-on-click-modal="false" :before-close="reviewClose" :show-close="!busy" :close-on-press-escape="!busy">
 <el-alert v-if="!isProperty" :title="run?.inputs?.draft_source?run.inputs.draft_source:candidate?'请检查或修改候选内容。':'请填写并确认下面的内容。'" type="info" :closable="false" show-icon/>
 <el-alert v-if="error" :title="error" type="error" :closable="false"/><ul v-if="reviewValidation.length" class="candidate-errors"><li v-for="(e,i) in reviewValidation" :key="i">{{errorField(e.field)}}：{{e.message}}</li></ul>
 <AnalysisWalkthrough v-if="isProperty&&run?.suggestion" :inputs="walkthroughInputs" :field-entries="fieldEntries"/><details v-if="run?.mode==='llm'" class="agent-review-details"><summary>查看本次智能体运行记录</summary><AgentRunTrace :runs="runs" :suggestions="suggestions" :artifacts="artifacts" :active-run-id="run?.id" :step="activeStep" :pending="agentPending" :round="isProperty?agilePlan?.current_iteration:undefined"/></details><details v-else-if="run?.suggestion" class="reference-candidate"><summary>查看参考候选 · 只读</summary><CandidateViewer :value="run.suggestion"/></details>
 <div class="review-layout">
  <section ref="reviewSourcePanel" class="review-source-panel" aria-label="本次分析资料">
   <h3>分析资料 <small v-if="run?.inputs?.sources?.length">{{run.inputs.sources.length}} 份</small></h3>
   <details v-if="run?.inputs?.project_context?.project?.description" name="review-material" class="source-item" open><summary>项目说明</summary><MarkdownContent :source="run.inputs.project_context.project.description"/></details>
   <details v-for="(o,index) in run?.inputs?.sources" :key="o.id" name="review-material" class="source-item" :open="index===0&&!run?.inputs?.project_context?.project?.description"><summary>{{o.title}}</summary><MaterialDocument :title="o.title" :data="o.data"/></details>
   <template v-if="run?.inputs?.project_context?.engineering?.objects?.length"><h3>当前正式规则与设计约束</h3><details v-for="o in run.inputs.project_context.engineering.objects" :key="o.id"><summary>{{o.title}}，第 {{o.number}} 次修订</summary><NaturalData :value="o.content"/></details></template>
   <template v-if="run?.inputs?.project_context?.repository"><h3>项目说明文件</h3><MarkdownContent :source="run.inputs.project_context.repository.readme||'没有说明文档'"/><details><summary>查看项目文件（开发者）</summary><ul><li v-for="file in (run.inputs.project_context.repository.files||[]).filter((f:string)=>!f.startsWith('tests/'))" :key="file">{{file}}</li></ul><details v-if="run.inputs.project_context.repository.files?.some((f:string)=>f.startsWith('tests/'))"><summary>tests/ · {{run.inputs.project_context.repository.files.filter((f:string)=>f.startsWith('tests/')).length}} 个测试资源</summary><ul><li v-for="file in run.inputs.project_context.repository.files.filter((f:string)=>f.startsWith('tests/'))" :key="file">{{file}}</li></ul></details></details><details><summary>查看版本记录（开发者）</summary><pre>{{run.inputs.project_context.repository.history||'没有版本历史'}}</pre></details></template>
  </section>
  <el-form label-position="top" :disabled="busy" class="review-fields">
   <div class="review-section-title">填写结论</div>
   <div v-if="run?.suggestion" class="reference-actions"><span>先填写自己的判断。需要参考时，可补充空白字段。</span><el-button :disabled="busy" @click="fillReference">补充空白字段</el-button><el-button v-if="referenceFilled.length" plain :disabled="busy" @click="clearReference">撤销参考补全</el-button><span v-if="referenceFilled.length">已补充 {{referenceFilled.length }} 项</span></div>
    <el-form-item v-for="([key,schema]) in fieldEntries" :key="key" :label="fieldTitle(key,schema)" :required="needsValue(schema)"><el-select :aria-label="schema.title" v-if="schema.enum" v-model="fields[key]"><el-option v-for="v in schema.enum" :key="v" :value="v" :label="enumNames[v]||v"/></el-select><TextEntries v-else-if="schema.type==='array'&&schema.items?.type!=='array'" v-model="fields[key]" :label="schema.title" :placeholder="`添加${schema.title}`"/><div v-else-if="schema.type==='array'" class="command-input"><el-input :aria-label="schema.title" v-model="fields[key]" type="textarea" :autosize="{minRows:4,maxRows:16}" resize="vertical"/><p v-for="message in commandIssues[key]" :key="message" class="command-error" role="alert">{{message}}</p></div><el-input v-else :aria-label="schema.title" v-model="fields[key]"/><span v-if="key==='issue_scope'" class="field-help">本轮必须解决的问题选“本轮阻断问题”；范围外的后续工作选“后续积压事项”；证据不足、需继续观察的事项选“待观察事项”。</span><span v-if="schema.description" class="field-help">{{schema.description}}</span></el-form-item>
   <div class="review-check-panel"><div class="review-section-title review-check-title">确认质量</div><el-checkbox v-for="(c,i) in skill?.checklist" :key="c" v-model="checks[Number(i)]" class="review-check">{{c}}</el-checkbox></div>
  </el-form>
 </div>
 <template #footer><div class="review-remain" role="status"><span v-if="missingFields.length">未完成：{{missingFields.join('、')}}</span><span v-else-if="checks.some(x=>!x)">还有 {{checks.filter(x=>!x).length}} 项待确认</span><small v-if="!draftStored">当前浏览器无法暂存。</small></div><el-button v-if="isProperty&&run?.skill_id==='requirement-engineering'" :disabled="busy||missingFields.length>0" @click="saveRequirementDraft">保存草稿并去体验</el-button><el-button :disabled="busy" @click="saveReviewDraft">暂存并关闭</el-button><el-button :disabled="busy" type="danger" plain @click="finish('reject')">放弃</el-button><el-button type="primary" :loading="busy" :disabled="!canFinish" @click="finish('accept')">确认并进入下一步</el-button></template>
</el-dialog>
<el-dialog v-model="evidenceOpen" :title="'为“'+project?.name+'”添加原始证据'" :close-on-click-modal="false" :before-close="reviewClose"><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-form label-position="top"><el-form-item label="标题"><el-input v-model="evidenceForm.title"/></el-form-item><el-form-item label="类型"><el-select v-model="evidenceForm.type"><el-option v-for="t in evidenceTypes" :key="t.value" :value="t.value" :label="t.label"/></el-select></el-form-item><el-form-item label="内容"><el-input v-model="evidenceForm.content" type="textarea" :rows="8"/></el-form-item></el-form><template #footer><span>未保存内容只在此项目和当前标签页保留。</span><el-button :disabled="busy" @click="evidenceOpen=false">暂存并关闭</el-button><el-button type="primary" :loading="busy" :disabled="busy||!evidenceForm.title.trim()||!evidenceForm.content.trim()" @click="saveEvidence">保存证据</el-button></template></el-dialog>
<el-dialog v-model="runtimeOpen" title="录入变更后运行证据" :close-on-click-modal="false" :before-close="reviewClose"><el-alert v-if="error" :title="error" type="error" :closable="false"/><el-form label-position="top"><el-form-item label="对应验证"><el-select v-model="runtimeForm.verification_id"><el-option v-for="v in artifacts.filter(x=>x.kind==='Verification')" :key="v.id" :label="v.title" :value="v.id"/></el-select></el-form-item><el-form-item label="标题"><el-input v-model="runtimeForm.title"/></el-form-item><el-form-item label="观察"><el-input v-model="runtimeForm.content" type="textarea"/></el-form-item><NumberEntries v-model="runtimeForm.metrics" label="运行指标（可选）"/></el-form><template #footer><el-button type="primary" :loading="busy" :disabled="busy||!runtimeForm.metrics||!runtimeForm.title.trim()||!runtimeForm.content.trim()||!runtimeForm.verification_id" @click="saveRuntime">保存运行证据</el-button></template></el-dialog>
<el-drawer v-model="traceOpen" title="项目全过程追溯" size="70%"><AgentRunTrace :runs="runs" :suggestions="suggestions" :artifacts="artifacts"/><h2>分析与确认记录</h2><div class="trace-row" v-for="o in artifacts" :key="o.id"><span>{{o.sources.map(id=>artifacts.find(x=>x.id===id)?.title||'已有项目记录').join('、')||'原始输入'}}</span><b>→</b><button>{{labels[o.kind]||'工程记录'}}，{{o.title}}</button></div><h2>规则、代码与测试</h2><div v-for="o in engineeringTrace.objects" :key="o.id" class="trace-row"><span>{{o.title}}</span><b>→</b><span>第 {{o.number}} 次修订</span></div><h2>当前关系</h2><NaturalData :value="engineeringTrace.relations"/><h2>版本与操作记录</h2><p>时间均为北京时间。</p><details v-for="e in engineeringTrace.events" :key="e.id"><summary>{{formatDateTime(e.created_at)}}，{{naturalScalar(e.kind)}}</summary><NaturalData :value="e.details"/></details></el-drawer>
<el-button v-if="projectId&&activeStep==='problem-evidence'" class="floating-evidence" type="primary" @click="openEvidence">添加原始证据</el-button>
<el-dialog v-model="deletionOpen" title="删除项目" width="min(500px,94vw)" :close-on-click-modal="false" :close-on-press-escape="!deleting" :show-close="!deleting" :before-close="reviewClose">
 <p class="delete-project-name">确定删除项目“<strong>{{deletionTarget?.name}}</strong>”？</p>
 <el-alert title="删除后无法在界面中恢复" type="warning" show-icon :closable="false"/>
 <p>该项目的需求、证据、分析草稿、版本记录、学习记录和运行记录将一并删除。</p>
 <p>关联的本地代码仓库和源文件将保留。</p>
 <el-alert v-if="deletionError" :title="deletionError" type="error" role="alert" show-icon :closable="false"/>
 <template #footer><el-button :disabled="deleting" @click="deletionOpen=false">取消</el-button><el-button type="danger" :loading="deleting" :disabled="busy&&!deleting" @click="confirmProjectDeletion">{{deleting?'正在删除':'确认删除'}}</el-button></template>
</el-dialog>
<LearningGuide v-model="guideOpen" :project-name="project?.name" :current-round="projectRound" :teaching="isProperty"
 :closed="project?.details?.teaching_round_status==='COMPLETED'" :current-stage="activeStep" :steps="workflow.steps"
 @navigate="navigateFromGuide" @open-workspace="guideOpen=false;openWorkspace()" @open-ai="guideOpen=false;openAI()"/>
<AISettings v-model="aiSettingsOpen" :project="aiTarget" :draft="aiDraft" @saved="applyAISettings" @prepared="prepareAISettings"/>
</div>
</template>
