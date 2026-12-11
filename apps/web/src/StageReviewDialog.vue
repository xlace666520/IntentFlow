<script setup lang="ts">
import {needsValue} from './forms'
import AnalysisWalkthrough from './AnalysisWalkthrough.vue'
import AgentRunTrace from './AgentRunTrace.vue'
import CandidateViewer from './CandidateViewer.vue'
import MarkdownContent from './MarkdownContent.vue'
import MaterialDocument from './MaterialDocument.vue'
import NaturalData from './NaturalData.vue'
import TextEntries from './TextEntries.vue'

const reviewOpen=defineModel<boolean>({required:true})
const fields=defineModel<Record<string,string>>('fields',{required:true})
const checks=defineModel<boolean[]>('checks',{required:true})
const props=defineProps<{
 busy:boolean; error:string; teachingMode:boolean; hasCandidate:boolean
 run:any; skill:any; stage:string; round?:number; agentPending:boolean
 runs:any[]; suggestions:any[]; artifacts:{id:string;kind:string;title:string;data?:any}[]
 walkthroughInputs:any; fieldEntries:[string,any][]; commandIssues:Record<string,string[]>
 reviewValidation:{field:string;message:string}[]; referenceFilled:string[]
 missingFields:string[]; draftStored:boolean; canFinish:boolean; reviewClose:(done:()=>void)=>void
}>()
const emit=defineEmits<{
 'fill-reference':[]; 'clear-reference':[]; 'save-requirement':[]; 'save-draft':[]
 finish:[decision:'accept'|'reject']
}>()

const enumNames:Record<string,string>={GO:'通过',OBSERVE:'观察',REJECT:'拒绝',CLOSE:'结束',ADJUST:'调整',ROLLBACK:'回退到上一版本',BLOCKING:'本轮阻断问题',BACKLOG:'后续积压事项',OBSERVATION:'待观察事项'}
function fieldTitle(key:string,schema:any){return ({preservation_tests:'保护行为测试（每行 JSON 参数数组）',acceptance_tests:'验收测试（每行 JSON 参数数组）',invariant_tests:'不变量测试（每行 JSON 参数数组）'} as any)[key]||schema.title}
function errorField(path:string){const key=path.split(/[.\[]/)[0];return props.skill?.output_schema?.properties?.[key]?.title||path}
</script>

<template>
<el-dialog v-model="reviewOpen" :title="'确认'+(skill?.name||'分析结果')" width="min(1180px,96vw)" class="review-dialog" :close-on-click-modal="false" :before-close="reviewClose" :show-close="!busy" :close-on-press-escape="!busy">
 <el-alert v-if="!teachingMode" :title="run?.inputs?.draft_source?run.inputs.draft_source:hasCandidate?'请检查或修改候选内容。':'请填写并确认下面的内容。'" type="info" :closable="false" show-icon/>
 <el-alert v-if="error" :title="error" type="error" :closable="false"/><ul v-if="reviewValidation.length" class="candidate-errors"><li v-for="(e,i) in reviewValidation" :key="i">{{errorField(e.field)}}：{{e.message}}</li></ul>
 <AnalysisWalkthrough v-if="teachingMode&&run?.suggestion" :inputs="walkthroughInputs" :field-entries="fieldEntries"/><details v-if="run?.mode==='llm'" class="agent-review-details"><summary>查看本次智能体运行记录</summary><AgentRunTrace :runs="runs" :suggestions="suggestions" :artifacts="artifacts" :active-run-id="run?.id" :step="stage" :pending="agentPending" :round="round"/></details><details v-else-if="run?.suggestion" class="reference-candidate"><summary>查看参考候选 · 只读</summary><CandidateViewer :value="run.suggestion"/></details>
 <div class="review-layout">
  <section class="review-source-panel" aria-label="本次分析资料">
   <h3>分析资料 <small v-if="run?.inputs?.sources?.length">{{run.inputs.sources.length}} 份</small></h3>
   <details v-if="run?.inputs?.project_context?.project?.description" name="review-material" class="source-item" open><summary>项目说明</summary><MarkdownContent :source="run.inputs.project_context.project.description"/></details>
   <details v-for="(o,index) in run?.inputs?.sources" :key="o.id" name="review-material" class="source-item" :open="index===0&&!run?.inputs?.project_context?.project?.description"><summary>{{o.title}}</summary><MaterialDocument :title="o.title" :data="o.data"/></details>
   <template v-if="run?.inputs?.project_context?.engineering?.objects?.length"><h3>当前正式规则与设计约束</h3><details v-for="o in run.inputs.project_context.engineering.objects" :key="o.id"><summary>{{o.title}}，第 {{o.number}} 次修订</summary><NaturalData :value="o.content"/></details></template>
   <template v-if="run?.inputs?.project_context?.repository"><h3>项目说明文件</h3><MarkdownContent :source="run.inputs.project_context.repository.readme||'没有说明文档'"/><details><summary>查看项目文件（开发者）</summary><ul><li v-for="file in (run.inputs.project_context.repository.files||[]).filter((f:string)=>!f.startsWith('tests/'))" :key="file">{{file}}</li></ul><details v-if="run.inputs.project_context.repository.files?.some((f:string)=>f.startsWith('tests/'))"><summary>tests/ · {{run.inputs.project_context.repository.files.filter((f:string)=>f.startsWith('tests/')).length}} 个测试资源</summary><ul><li v-for="file in run.inputs.project_context.repository.files.filter((f:string)=>f.startsWith('tests/'))" :key="file">{{file}}</li></ul></details></details><details><summary>查看版本记录（开发者）</summary><pre>{{run.inputs.project_context.repository.history||'没有版本历史'}}</pre></details></template>
  </section>
  <el-form label-position="top" :disabled="busy" class="review-fields">
   <div class="review-section-title">填写结论</div>
   <div v-if="run?.suggestion" class="reference-actions"><span>模型或参考候选已生成，请先独立填写；需要参考时可补充空白字段。</span><el-button :disabled="busy" @click="emit('fill-reference')">补充空白字段</el-button><el-button plain :disabled="busy||!referenceFilled.length" @click="emit('clear-reference')">撤销参考补全</el-button><span v-if="referenceFilled.length">已补充 {{referenceFilled.length}} 项</span></div>
    <el-form-item v-for="([key,schema]) in fieldEntries" :key="key" :label="fieldTitle(key,schema)" :required="needsValue(schema)"><el-select :aria-label="schema.title" v-if="schema.enum" v-model="fields[key]"><el-option v-for="v in schema.enum" :key="v" :value="v" :label="enumNames[v]||v"/></el-select><TextEntries v-else-if="schema.type==='array'&&schema.items?.type!=='array'" v-model="fields[key]" :label="schema.title" :placeholder="`添加${schema.title}`"/><div v-else-if="schema.type==='array'" class="command-input"><el-input :aria-label="schema.title" v-model="fields[key]" type="textarea" :autosize="{minRows:4,maxRows:16}" resize="vertical"/><p v-for="message in commandIssues[key]" :key="message" class="command-error" role="alert">{{message}}</p></div><el-input v-else :aria-label="schema.title" v-model="fields[key]"/><span v-if="key==='issue_scope'" class="field-help">本轮必须解决的问题选“本轮阻断问题”；范围外的后续工作选“后续积压事项”；证据不足、需继续观察的事项选“待观察事项”。</span><span v-if="schema.description" class="field-help">{{schema.description}}</span></el-form-item>
   <div class="review-check-panel"><div class="review-section-title review-check-title">确认质量</div><el-checkbox v-for="(c,i) in skill?.checklist" :key="c" v-model="checks[Number(i)]" class="review-check">{{c}}</el-checkbox></div>
  </el-form>
 </div>
 <template #footer><div class="review-remain" role="status"><span v-if="missingFields.length">未完成：{{missingFields.join('、')}}</span><span v-else-if="checks.some(x=>!x)">还有 {{checks.filter(x=>!x).length}} 项待确认</span><small v-if="!draftStored">当前浏览器无法暂存。</small></div><el-button v-if="teachingMode&&run?.skill_id==='requirement-engineering'" :disabled="busy||missingFields.length>0" @click="emit('save-requirement')">保存草稿并去体验</el-button><el-button :disabled="busy" @click="emit('save-draft')">暂存并关闭</el-button><el-button :disabled="busy" type="danger" plain @click="emit('finish','reject')">放弃</el-button><el-button type="primary" :loading="busy" :disabled="!canFinish" @click="emit('finish','accept')">确认并进入下一步</el-button></template>
</el-dialog>
</template>
