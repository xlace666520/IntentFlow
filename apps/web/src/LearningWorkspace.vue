<script setup lang="ts">
import {computed,nextTick,onMounted,ref,watch} from 'vue'
import {reflectionFeedback,studentLessons} from './studentGuide'
import {stages} from './journey'
import EvidenceSubmissionEditor from './EvidenceSubmissionEditor.vue'
import {readSession,removeSession,writeSession} from './session'
import './student.css'
const props=defineProps<{projectId:string;stage:string;round:number;closed:boolean;contractHash?:string;teachingMode?:boolean;example?:boolean;repository?:string;formalCompleted?:boolean;busy?:boolean;materialsKey?:string}>()
const emit=defineEmits<{(e:'material',id:string):void;(e:'action',action:string):void;(e:'changed'):void;(e:'navigate',stage:string):void}>()
const panel=ref<HTMLElement>(),guide=ref<any>(null),history=ref<any[]>([]),revision=ref(0),busy=ref(false),error=ref(''),message=ref(''),sampleOpen=ref(false)
const note=ref<Record<string,any>>({attempt:'',evidence:'',reflection:'',checked:[] as string[]})
const compatibility=ref<Record<string,any>>({})
const repositoryInput=ref(''),linking=ref(false),loading=ref(true),hints=ref<string[]>([])
const materialOpen=ref(false),materialText=ref(''),materialTitle=ref(''),materialError=ref('')
const draftKey=props.teachingMode?`student:${props.projectId}:${props.round}:${props.stage}`:`student:${props.projectId}:${props.stage}`
const actionNames:Record<string,string>={
 'project-context':'打开项目理解表单','problem-evidence':'打开问题分析表单',specification:'打开需求填写表单',
 'engineering-intent':'打开设计填写表单','software-change':'定位代码变更操作',verification:'定位测试与复验操作',
 'runtime-outcome':'定位运行观察与评估','next-change':'查看本轮追溯记录',
}
const localLesson=computed(()=>studentLessons[props.stage])
const nextStage=computed(()=>Object.keys(stages)[Object.keys(stages).indexOf(props.stage)+1])
const legacyAttempts=computed(()=>compatibility.value.attempts?.length?compatibility.value.attempts:compatibility.value.assessment?[compatibility.value.assessment]:[])
const currentChecks=computed(()=>note.value.checked.filter((id:string)=>guide.value?.notebook.self_checks.some((item:{id:string})=>item.id===id)))
const legacyChecks=computed(()=>props.teachingMode?[]:note.value.checked.flatMap((id:string)=>{
 if(currentChecks.value.includes(id))return []
 const index=Number(id.startsWith(`${props.stage}:`)?id.slice(props.stage.length+1):0)-1
 return [localLesson.value?.checks[index]??id]
}))
const citations=ref<any[]>([]),materialId=ref(''),lineFrom=ref(1),lineTo=ref(3),relation=ref('SUPPORTS'),reason=ref('')
const feedback=computed(()=>history.value.at(-1)?.content.feedback)
const titles:Record<string,string>={attempt:'我的判断',evidence:'证据与判断的对应关系',reflection:'我的反思与下一步',checked:'学习自查'}
const historyRound=ref(props.round),pastHistory=ref<any[]>([]),historyError=ref('')
const selected=computed(()=>guide.value?.materials.find((m:any)=>m.id===materialId.value))
const normalizedCitations=(items:any[])=>items.map(({id,version,line_from,line_to,relation,reason}:any)=>({id,version,line_from,line_to,relation,reason}))
const edited=computed(()=>{const last=history.value.at(-1)?.content;if(!last)return false;return ['attempt','evidence','reflection'].some(k=>note.value[k]!==last.answers[k])||JSON.stringify(currentChecks.value)!==JSON.stringify(last.answers.checked||[])||JSON.stringify(citations.value)!==JSON.stringify(normalizedCitations(last.citations))})
async function request(path:string,method='GET',body?:any){const r=await fetch(`/api/projects/${props.projectId}${path}`,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const value=await r.json();if(!r.ok)throw Error(typeof value.detail==='string'?value.detail:'学习记录操作失败');return value}
async function openMaterial(id:string, canonicalLines=false){
 if(props.teachingMode&&!canonicalLines){emit('material',id);return}
 materialText.value='';materialError.value='';materialTitle.value='原始证据';materialOpen.value=true
 try {
  const material=await request(`/learning/materials/${encodeURIComponent(id)}${canonicalLines?'?norm_policy=lf-v1':''}`)
  materialTitle.value=material.title
  materialText.value=material.lines.map((line:string,index:number)=>`${index+1}  ${line}`).join('\n')
 } catch(cause) {
  materialError.value=cause instanceof Error?cause.message:'原始证据读取失败'
 }
}
let guideRequest=0
async function loadGuide(){
 const requestNumber=++guideRequest
 try {
  const updated=await request(`/learning/guide/${props.stage}`)
  if(requestNumber!==guideRequest)return
  guide.value=updated
  if(!updated.materials.some((material:any)=>material.id===materialId.value))materialId.value=updated.materials[0]?.id||''
 } catch (cause) {
  if(requestNumber===guideRequest)error.value=cause instanceof Error?cause.message:'学习引导刷新失败'
 }
}
watch(()=>[props.contractHash,props.materialsKey],loadGuide)
function grow(event:Event){resize(event.target as HTMLTextAreaElement)}
function resize(el:HTMLTextAreaElement){el.style.height='auto';el.style.height=Math.max(112,el.scrollHeight+2)+'px'}
function focusQuestion(id:string){const el=document.getElementById(`answer-${props.projectId}-${props.stage}-${id}`);el?.focus();el?.scrollIntoView({block:'center',behavior:'smooth'})}
onMounted(async()=>{
 try {
  const [,notes,records]=await Promise.all([loadGuide(),request('/learning'),request(`/learning/submissions/${props.stage}`)])
  history.value=records
  const saved=notes.find((item:any)=>item.stage===props.stage)
  const draft=readSession<{note:Record<string,any>;revision:number;citations?:any[]}>(draftKey)
  const last=records.at(-1)?.content
  const answers=draft?.note||saved?.content||last?.answers
  if(answers)note.value={attempt:answers.attempt||'',evidence:answers.evidence||'',reflection:answers.reflection||'',checked:answers.checked||[]}
  revision.value=draft?.revision??saved?.revision??0
  for(const field of ['assessment','attempts']){
   const value=draft?.note[field]??saved?.content[field]
   if(value)compatibility.value[field]=value
  }
  citations.value=normalizedCitations(draft?.citations??saved?.content.citations??last?.citations??[])
  if(draft)message.value='已恢复此标签页未保存的学习记录。'
  await nextTick()
  panel.value?.querySelectorAll<HTMLTextAreaElement>('textarea[data-answer]').forEach(resize)
 } catch (cause) {
  error.value=cause instanceof Error?cause.message:'学习记录读取失败'
 } finally {
  loading.value=false
 }
})
watch([note,citations],()=>{
 if(loading.value||props.closed)return
 writeSession(draftKey,{note:note.value,revision:revision.value,citations:citations.value})
 hints.value=[]
},{deep:true})
async function saveDraft(){const result=await request(`/learning/${props.stage}`,'PUT',{revision:revision.value,content:{...compatibility.value,...note.value,citations:citations.value}});revision.value=result.revision;removeSession(draftKey)}
async function save(){busy.value=true;error.value='';try{await saveDraft();message.value=props.teachingMode?'本阶段学习记录已保存。':'学习记录已保存到此项目，重新打开仍可继续。'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function link(){
 if(!repositoryInput.value.trim()||linking.value)return
 linking.value=true;error.value=''
 try {
  await request('/repository','POST',{repository:repositoryInput.value.trim()})
  emit('changed');message.value='仓库已连接，请确认已有初始提交。'
 } catch(cause) {
  error.value=cause instanceof Error?cause.message:'连接版本库失败'
 } finally {linking.value=false}
}
function cite(){if(!selected.value||reason.value.trim().length<10)return;citations.value.push({id:selected.value.id,version:selected.value.version,line_from:Number(lineFrom.value),line_to:Number(lineTo.value),relation:relation.value,reason:reason.value.trim()});reason.value=''}
async function submit(){busy.value=true;error.value='';try{await saveDraft();const value=await request(`/learning/submissions/${props.stage}`,'POST',{...note.value,checked:currentChecks.value,citations:citations.value});history.value.push(value);message.value='本次答案和批改已保存，可修改后再次提交。'}catch(e:any){error.value=e.message}finally{busy.value=false}}
async function readHistory(){historyError.value='';try{pastHistory.value=await request(`/learning/submissions/${props.stage}?round=${historyRound.value}`)}catch(e:any){historyError.value=e.message}}
</script>
<template>
 <section ref="panel" class="property-card teaching-learning student-coach" :aria-label="teachingMode?'本轮学习引导与评分':'学生学习导航'">
  <template v-if="!teachingMode">
   <div class="student-heading"><div><span class="student-kicker">{{example?'示例带练':'自建项目学习支架'}}</span><h2>{{guide?.question}}</h2></div></div>
   <details class="course-start" :open="stage==='project-context'&&!revision"><summary>开始前：学习目标与准备</summary><p>第一轮只做一条业务流程。没有代码时可以先完成前四阶段，进入实现前准备可运行的仓库。</p></details>
   <ol v-if="localLesson" class="student-steps"><li v-for="(step,index) in (example?localLesson.steps:localLesson.ownSteps)" :key="step"><span>{{index+1}}</span><div>{{step}}</div></li></ol>
   <div class="student-actions">
    <el-button :disabled="props.busy" @click="emit('action',stage==='next-change'?'trace':'work')">{{actionNames[stage]}}</el-button>
    <el-button v-if="!example&&['project-context','problem-evidence'].includes(stage)" :disabled="props.busy" @click="emit('action','evidence')">添加原始证据</el-button>
   </div>
   <p class="student-status">{{formalCompleted?'本阶段已有工程记录，请继续核对操作结果与学习自查。':'本阶段尚无对应工程记录。'}}</p>
   <details v-if="!example&&!repository&&['project-context','engineering-intent','software-change'].includes(stage)" class="student-support"><summary>没有代码仓库，怎样继续？</summary><p>先提交可运行的初始代码，再连接本地版本库。</p><label>本地版本库路径<input v-model="repositoryInput" aria-label="本地版本库路径" placeholder="例如：项目所在文件夹" :disabled="linking"/></label><el-button :loading="linking" :disabled="!repositoryInput.trim()" @click="link">连接我的版本库</el-button></details>
  </template>
  <template v-if="guide?.notebook"><h3 v-if="teachingMode">{{guide.question}}</h3><p><b>本轮任务：</b>{{guide.display_task}}</p><p v-if="guide.inherited.length"><b>继承能力：</b>{{guide.inherited.join('；')}}</p>
   <details v-if="guide.materials.length" class="reading-guide" open><summary>先阅读这些材料</summary><ol><li v-for="m in guide.materials" :key="m.id"><button class="material-link" @click="openMaterial(m.id)">{{m.title}}</button><small> · {{m.version}}</small></li></ol></details>
   <details class="student-notebook learning-answer" :open="teachingMode?!closed:!revision"><summary>{{teachingMode||example?'主观题作答与批改':'学习记录'}}</summary>
    <fieldset :disabled="closed||busy||loading" class="learning-questions"><legend>建议先独立作答；需要参考时可查看内置样例</legend>
     <div class="sample-toolbar"><span>样例只用于参考回答结构，不会填入或覆盖你的答案。</span><el-button plain @click="sampleOpen=true">查看示例</el-button></div>
     <div v-for="q in guide.notebook.sections" :key="q.id" class="learning-question">
      <label :for="`answer-${projectId}-${stage}-${q.id}`"><b>{{q.title}}</b><span class="question-copy">{{q.question}}</span><span class="answer-guide"><b>建议按顺序回答</b><span v-for="(step,i) in q.steps" :key="step">{{Number(i)+1}}. {{step}}</span></span></label>
      <textarea :id="`answer-${projectId}-${stage}-${q.id}`" v-model="note[q.id]" data-answer :aria-label="titles[q.id]" rows="4" maxlength="10000" :placeholder="q.placeholder" @input="grow"/>
      <template v-if="q.id==='evidence'"><details class="citation-details"><summary>添加证据定位（材料、行号与支持关系）</summary><label>引用材料<select v-model="materialId"><option v-for="m in guide.materials" :key="m.id" :value="m.id">{{m.title}}</option></select></label><details v-if="selected"><summary>查看引用材料片段</summary><pre>{{selected.excerpt}}</pre><el-button v-if="!teachingMode" @click="openMaterial(selected.id)">查看全文及行号</el-button></details><div class="citation-range"><label>起始行<input type="number" min="1" v-model.number="lineFrom"/></label><label>结束行<input type="number" min="1" v-model.number="lineTo"/></label><label>与判断的关系<select v-model="relation"><option value="SUPPORTS">支持</option><option value="CONFLICTS">冲突</option><option value="LIMITS">限制</option></select></label></div><label>引用理由<input v-model="reason" placeholder="说明该条证据怎样支持、冲突或限制判断（至少10字）"/></label><el-button :disabled="!materialId||reason.trim().length<10" @click="cite">添加证据引用</el-button></details><ul class="citation-list"><li v-for="(c,i) in citations" :key="i">{{guide.materials.find((m:any)=>m.id===c.id)?.title||'原材料当前不可用'}} · 第{{c.line_from}}—{{c.line_to}}行 · {{c.reason}} <button v-if="!closed" @click="citations.splice(Number(i),1)">移除</button></li></ul></template>
     </div>
     <div class="student-selfcheck"><b>学习自查（请用自己的成果逐项说明）</b><div v-for="check in guide.notebook.self_checks" :key="check.id" class="selfcheck-row"><label><input v-model="note.checked" type="checkbox" :value="check.id"/><span>{{check.label}}</span></label><details class="check-help"><summary :aria-label="`查看${check.label}的说明`">?</summary><span>{{check.help}}</span></details></div></div>
    </fieldset>
    <details v-if="!teachingMode&&!example&&localLesson" class="student-hint"><summary>查看写法对比</summary><div class="student-examples"><div><b>不充分</b><p>{{localLesson.bad}}</p></div><div><b>更具体</b><p>{{localLesson.good}}</p></div></div></details>
    <div class="student-actions learning-actions">
     <el-button v-if="!teachingMode&&!example" :disabled="loading||busy" @click="hints=reflectionFeedback(note.attempt,note.evidence,note.reflection)">检查我的记录</el-button>
     <el-button type="primary" :disabled="closed||busy||loading||!note.attempt.trim()||!note.reflection.trim()" @click="submit">{{teachingMode||example?'提交案例批改':'提交学习反馈'}}</el-button>
     <el-button :disabled="closed||busy||loading" @click="save">保存本阶段学习记录</el-button>
    </div>
    <ul v-if="hints.length" class="student-feedback" role="status"><li v-for="item in hints" :key="item">{{item}}</li></ul>
    <el-alert v-if="edited" title="学习记录已修改，请重新提交批改。下方显示上次提交的反馈。" type="warning" :closable="false"/>
    <article v-if="feedback" class="grading-card learning-feedback"><h4>{{edited?'上次旧版规则参考分':'旧版规则参考分'}} {{feedback.score}} / {{feedback.maximum}} · 第{{feedback.number}}次提交</h4><p>{{feedback.notice}}</p><section class="question-grades" aria-label="逐题批改结果"><article v-for="q in feedback.questions" :key="q.id"><div><b>{{guide.notebook.sections.find((s:any)=>s.id===q.id)?.title}}：{{q.score}} / {{q.maximum}}</b></div><p>{{q.comment}}</p><el-button v-if="!closed" plain @click="focusQuestion(q.id)">返回修改{{q.id==='attempt'?'问题一':q.id==='evidence'?'问题二':'问题三'}}</el-button></article></section><p v-if="feedback.comparison">前次 {{feedback.comparison.previous_score}} 分，本次 {{feedback.comparison.current_score}} 分；修改项：{{feedback.comparison.changed_fields.map((k:string)=>titles[k]||k).join('、')||'无'}}。{{feedback.comparison.same_rubric?'评价规则版本相同。':'评价规则版本不同，分数不能直接比较。'}}</p><details v-if="feedback.referencePoints.length"><summary>查看案例参考要点</summary><ul><li v-for="point in feedback.referencePoints" :key="point">{{point}}</li></ul></details><details><summary>提交与批改历史</summary><ol><li v-for="entry in history" :key="entry.id">第{{entry.content.feedback.number}}次 · {{entry.content.feedback.score}}分 · {{entry.content.feedback.rubric_version}}<details><summary>查看当时答案</summary><p>{{entry.content.answers.attempt}}</p><p>{{entry.content.answers.evidence}}</p><p>{{entry.content.answers.reflection}}</p></details></li></ol></details></article>
   </details>
   <EvidenceSubmissionEditor v-if="guide.submission_basis&&!loading" :project-id="projectId" :stage="stage"
    :basis="guide.submission_basis" :answers="{attempt:note.attempt,evidence:note.evidence,reflection:note.reflection,checked:currentChecks}"
    :materials="guide.materials" :executions="guide.execution_sources" :closed="closed" :legacy-draft="revision>0"
    @refresh="loadGuide" @material="openMaterial($event,true)"/>
   <details class="past-learning"><summary>回看各轮学习记录</summary><label>查看轮次<select v-model.number="historyRound" @change="readHistory"><option v-for="n in round" :value="n" :key="n">第{{n}}轮</option></select></label><el-button @click="readHistory">读取该轮记录</el-button><p v-if="historyError" role="alert">{{historyError}}</p><p v-if="!pastHistory.length">尚未读取记录，或该轮此阶段没有已提交作答。</p><article v-for="entry in pastHistory" :key="entry.id"><h4>第{{entry.content.round}}轮 · 第{{entry.content.feedback.number}}次 · {{entry.content.feedback.score}}分</h4><p>{{entry.content.answers.attempt}}</p><p>{{entry.content.answers.evidence}}</p><p>{{entry.content.answers.reflection}}</p><ul><li v-for="c in entry.content.citations" :key="c.id">{{c.title}} · {{c.version}} · 第{{c.line_from}}—{{c.line_to}}行：{{c.reason}}</li></ul><p>{{entry.content.feedback.notice}}</p></article></details>
   <details v-if="legacyAttempts.length||legacyChecks.length" class="past-learning">
    <summary>旧版学习自检记录（只读）</summary>
    <ul v-if="legacyChecks.length"><li v-for="check in legacyChecks" :key="check">{{check}}</li></ul>
    <details v-for="entry in legacyAttempts" :key="entry.number">
     <summary>第{{entry.number}}次 · {{entry.score}}分 · {{entry.level}}</summary>
     <article v-for="question in entry.questions" :key="question.id"><b>{{question.title}}：{{question.score}} / {{question.maximum}}</b><p>{{question.comment}}</p></article>
     <ul><li v-for="dimension in entry.dimensions" :key="dimension.name"><b>{{dimension.name}}：{{dimension.score}} / 25</b> {{dimension.comment}}</li></ul>
     <p>{{entry.next}}</p><p>{{entry.sourceHint}}</p>
     <ul v-if="entry.referencePoints?.length"><li v-for="point in entry.referencePoints" :key="point">{{point}}</li></ul>
    </details>
   </details>
   <div v-if="!teachingMode" class="student-next">
    <el-button v-if="nextStage" :disabled="props.busy" @click="emit('navigate',nextStage)">预习下一阶段：{{stages[nextStage]}}</el-button>
    <el-button v-else :disabled="props.busy" @click="emit('navigate','problem-evidence')">带着新问题开始下一轮</el-button>
   </div>
  </template><p v-else-if="!error" role="status">正在读取本轮学习引导…</p><p v-if="error" role="alert" class="learning-error">{{!guide && error === 'Failed to fetch' ? '未能读取本轮学习引导，请确认 IntentFlow 服务正在运行后重试。' : error}}</p><p v-if="message" role="status">{{message}}</p>
 </section>
 <el-dialog v-model="materialOpen" :title="materialTitle" width="min(860px,100vw)" class="material-reader-dialog" append-to-body>
  <p v-if="materialError" role="alert">{{materialError}}</p>
  <pre v-else style="max-height:60vh;overflow:auto">{{materialText}}</pre>
 </el-dialog>
 <el-dialog v-model="sampleOpen" title="内置作答样例" width="min(760px,94vw)" class="sample-dialog" append-to-body><template v-if="guide?.notebook"><p class="sample-context">第{{guide.round}}轮 · {{guide.stage_name}}</p><p class="sample-notice">{{guide.notebook.sample_notice}}</p><div class="sample-answer-list"><article v-for="q in guide.notebook.sections" :key="q.id"><h3>{{q.title}}</h3><p>{{guide.notebook.sample[q.id]}}</p></article></div><details v-if="guide.notebook.structured_example"><summary>结构化判断与引文拆解示范</summary><p>{{guide.notebook.structured_example.exemplar_claim}}</p><p>{{guide.notebook.structured_example.exemplar_citation.source_id}} · 第 {{guide.notebook.structured_example.exemplar_citation.line_from}}–{{guide.notebook.structured_example.exemplar_citation.line_to}} 行</p><p>{{guide.notebook.structured_example.exemplar_citation.reason}}</p></details></template><template #footer><el-button type="primary" @click="sampleOpen=false">关闭示例</el-button></template></el-dialog>
</template>
<style scoped>
.teaching-learning .learning-questions{min-width:0;border:0;padding:0;margin:14px 0}.teaching-learning label{display:grid;gap:8px;margin:14px 0 8px}.learning-question{margin:20px 0}.learning-question>textarea{width:100%;box-sizing:border-box;resize:vertical;min-height:112px;padding:12px;font:inherit;line-height:1.7;border:1px solid var(--if-border-default);border-radius:7px;background:#fff}.question-copy{display:block;color:var(--if-text-secondary)}.answer-guide{display:grid;gap:5px;padding:14px;background:var(--if-surface-secondary);border-radius:7px}.sample-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px;background:var(--if-primary-subtle);border-radius:7px}.material-link{border:0;background:none;color:var(--if-primary-emphasis);font:inherit;cursor:pointer;text-align:left}.citation-details{margin-top:12px;padding:10px;border:1px solid var(--if-border-subtle);border-radius:7px}.citation-details input,.citation-details select,.past-learning select{width:100%;box-sizing:border-box;padding:10px;font:inherit;border:1px solid var(--if-border-default);border-radius:7px}.citation-range{display:grid;grid-template-columns:1fr 1fr 2fr;gap:12px}.teaching-learning .selfcheck-row>label{display:flex;align-items:flex-start;gap:10px}.selfcheck-row input{width:auto}.learning-actions{display:flex;gap:10px;flex-wrap:wrap}.learning-actions .el-button{margin:0}.learning-error{color:var(--if-danger,#b42318)}pre{white-space:pre-wrap;overflow-wrap:anywhere}.past-learning{margin-top:18px}.learning-feedback h4{margin-top:0}@media(max-width:600px){.citation-range{grid-template-columns:1fr}.sample-toolbar{align-items:flex-start;flex-direction:column}}
</style>
