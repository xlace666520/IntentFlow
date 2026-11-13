<script setup lang="ts">
import {computed,ref} from 'vue'
import CandidateViewer from './CandidateViewer.vue'
import {stages} from './journey'
import {formatDateTime} from './presentation'
type Run={id:string;workflow_step:string;mode:string;status:string;created_at:string;inputs?:any;suggestion?:any;sources?:string[];result_ids?:string[]}
type Suggestion={skill_run_id:string;provider:string;model:string;status:string;output:any;rationale?:string;input_snapshot_hash:string}
type Artifact={id:string;kind:string;title:string;data?:any}
const props=defineProps<{runs:Run[];suggestions:Suggestion[];artifacts:Artifact[];step?:string;pending?:boolean;activeRunId?:string;round?:number}>()
const showHistory=ref(false)
const stageRuns=computed(()=>props.runs.filter(r=>r.mode==='llm'&&(!props.step||r.workflow_step===props.step)).slice().sort((a,b)=>b.created_at.localeCompare(a.created_at)))
const roundOf=(r:Run)=>r.inputs?.project_context?.project?.details?.teaching_round
const primary=computed(()=>stageRuns.value.find(r=>props.activeRunId?r.id===props.activeRunId:props.round===undefined||roundOf(r)===props.round))
const previous=computed(()=>stageRuns.value.filter(r=>r.id!==primary.value?.id))
const visibleRuns=computed(()=>[...(primary.value?[primary.value]:[]),...(showHistory.value?previous.value:[])])
const suggestionFor=(r:Run)=>props.suggestions.find(s=>s.skill_run_id===r.id)
const attempts=(r:Run):any[]=>r.inputs?.generation_attempts||[]
const failedAttempts=(r:Run)=>attempts(r).filter(a=>a.parse_error||a.schema_errors?.length||a.business_errors?.length)
const candidateFor=(r:Run)=>suggestionFor(r)?.output??attempts(r).at(-1)?.output??r.suggestion
const hasCandidate=(r:Run)=>candidateFor(r)&&Object.keys(candidateFor(r)).length>0
const resultsFor=(r:Run)=>props.artifacts.filter(a=>(r.result_ids||[]).includes(a.id))
const latestArtifact=(kind:string)=>[...props.artifacts].reverse().find(a=>a.kind===kind)
const sourceTitles=(r:Run)=>(r.inputs?.sources||[]).map((s:any)=>s.title).filter(Boolean).join('、')||'本次未关联独立材料'
const runStatus:Record<string,string>={GENERATING:'模型生成中',DRAFT:'候选待审阅',ACCEPTED:'已人工确认',REJECTED:'已人工拒绝',ERROR:'生成未通过'}
const suggestionStatus:Record<string,string>={GENERATED:'尚待人工确认',ACCEPTED:'原样采纳',EDITED:'人工修改后采纳',REJECTED:'人工拒绝'}
function checkSummary(r:Run){const all=attempts(r),last=all.at(-1);if(!last)return '未记录生成检查详情';const schema=last.parse_error?'响应解析未通过':last.schema_errors?.length?'格式检查未通过':Array.isArray(last.schema_errors)?'格式检查通过':'未记录格式检查';const scope=last.business_errors?.length?'范围检查未通过':Array.isArray(last.business_errors)?'范围检查通过':'未记录范围检查';return `生成${all.length}次；${schema}；${scope}`}
</script>
<template>
 <section class="agent-run-trace" aria-label="智能体运行记录">
  <header><h2>智能体运行记录</h2><span>请求、候选与可核对结果</span></header>
  <p v-if="pending" class="agent-run-pending" role="status">正在整理项目资料并请求模型，候选生成后可审阅。</p>
  <p v-if="!primary&&!pending" class="agent-run-empty">当前阶段尚无模型运行记录。</p>
  <el-button v-if="previous.length" class="run-history-toggle" size="small" @click="showHistory=!showHistory">{{showHistory?'收起历史运行':`查看历史运行（${previous.length}）`}}</el-button>
  <article v-for="item in visibleRuns" :key="item.id" class="agent-run-card" :data-run-id="item.id">
   <div class="agent-run-heading"><div><b>{{roundOf(item)?`第${roundOf(item)}轮 · `:''}}{{stages[item.workflow_step]||item.workflow_step}}</b><small>{{formatDateTime(item.created_at)}}{{item.id!==primary?.id?' · 历史记录':''}}</small></div><span :class="{'agent-run-error':item.status==='ERROR'}">{{runStatus[item.status]||item.status}}</span></div>
   <ol class="agent-run-steps">
    <li><b>1 · 收到任务</b><p>{{item.inputs?.project_context?.project?.description||'项目未填写任务说明'}}</p></li>
    <li><b>2 · 读取资料</b><p>{{sourceTitles(item)}}</p><small v-if="item.inputs?.project_context?.version_basis?.baseline_id">需求版本：{{item.inputs.project_context.version_basis.baseline_id}}</small></li>
    <li><b>3 · 生成候选</b><p v-if="suggestionFor(item)">{{suggestionFor(item)?.provider}} / {{suggestionFor(item)?.model}}</p><p class="candidate-check-summary">{{checkSummary(item)}}</p>
     <details v-if="hasCandidate(item)" class="model-candidate"><summary>查看模型候选</summary><CandidateViewer :key="item.id" :value="candidateFor(item)"/></details><p v-else>尚未获得可读候选，可重新生成或继续手动填写。</p>
     <details v-if="failedAttempts(item).length" class="generation-failures"><summary>失败与重试详情 · {{failedAttempts(item).length}}次</summary><article v-for="attempt in failedAttempts(item)" :key="attempt.attempt"><h4>第{{attempt.attempt}}次</h4><p v-if="attempt.parse_error">响应解析：{{attempt.parse_error}}</p><ul><li v-for="e in attempt.schema_errors||[]" :key="e">格式：{{e}}</li><li v-for="(e,i) in attempt.business_errors||[]" :key="i">{{e.field}}：{{e.message}}</li></ul><details><summary>查看该次原始响应（技术详情）</summary><pre>{{attempt.raw_response||JSON.stringify(attempt.output,null,2)}}</pre></details></article></details>
     <p v-if="suggestionFor(item)?.rationale">可核对依据摘要：{{suggestionFor(item)?.rationale}}</p>
    </li>
    <li><b>4 · 人工审阅</b><p>{{suggestionFor(item)?suggestionStatus[suggestionFor(item)!.status]||suggestionFor(item)!.status:runStatus[item.status]||item.status}}</p></li>
    <li><b>5 · 正式结果</b><p>{{resultsFor(item).map(a=>a.title).join('、')||'尚无人工确认的正式产物。'}}</p></li>
   </ol>
  </article>
  <section v-if="!step&&visibleRuns.length" class="agent-module-chain" aria-label="模块协同结果"><h3>与其他模块的协同</h3><p>模型候选经人工审阅才成为正式产物；代码验证和业务运行由工具独立执行。</p><ul><li><b>人工决策</b><span>{{props.artifacts.filter(a=>['Specification','EngineeringIntent','EngineeringEvaluation'].includes(a.kind)).map(a=>a.title).join('、')||'尚无正式决策'}}</span></li><li><b>工具验证</b><span>{{latestArtifact('Verification')?.title||'尚未执行'}}{{latestArtifact('Verification')?.data?.status?' · '+latestArtifact('Verification')?.data?.status:''}}</span></li><li><b>业务运行</b><span>{{latestArtifact('RuntimeEvidence')?.title||'尚未执行'}}</span></li></ul></section>
 </section>
</template>
