<script setup lang="ts">
import {computed,onBeforeUnmount,onMounted,ref,watch} from 'vue'
import {writingGuide,contractReadingHint} from './walkthroughGuidance'

type FieldSchema={title:string;type?:string;items?:{type?:string}}
type FieldEntry=[string,FieldSchema]
type Source={title:string;content:string}
const props=defineProps<{inputs:any;fieldEntries:FieldEntry[]}>()

const fieldIndex=ref(0),phase=ref(0),hovering=ref(false),paused=ref(false)
let timer:ReturnType<typeof setInterval>|undefined
const phases=[{title:'明确问题',hint:'先确定这一项要回答什么，不急着抄材料。'},{title:'提取证据',hint:'只记录材料中能直接核对的事实。'},{title:'形成答案',hint:'把多条事实归纳成自己的判断，并保留未知项。'}]
const field=computed(()=>props.fieldEntries[fieldIndex.value]||['',{title:'本阶段结论'}] as FieldEntry)
const sourceList=computed<Source[]>(()=>{
 const inputs=props.inputs||{},result:Source[]=[]
 const project=inputs.project_context?.project
 if(project?.description)result.push({title:'项目说明',content:String(project.description)})
 for(const item of inputs.sources||[])if(typeof item.data?.content==='string')result.push({title:item.title||'原始材料',content:item.data.content})
 const repository=inputs.project_context?.repository
 if(repository?.readme)result.push({title:'仓库说明',content:String(repository.readme)})
 return result
})
const fieldRules:Record<string,{question:string;keywords:RegExp;logic:string}>={
 stakeholders:{question:'谁使用系统、谁执行流程、谁会受到变化影响？',keywords:/居民|客服|维修|学生|组织者|用户|角色|人员/,logic:'按职责而不是按姓名罗列角色，避免漏掉执行者和受影响者。'},
 system_boundary:{question:'系统负责什么？本轮明确不负责什么？',keywords:/范围|本轮|不在|不能保证|系统|负责/,logic:'用“包含什么 + 不包含什么”画清责任边界，不把目标写成承诺。'},
 core_modules:{question:'哪些模块真正承载本轮流程？',keywords:/模块|\.py|代码|读取|管理/,logic:'把模块与职责配对，不只抄文件名。'},
 repository_structure:{question:'从哪里能找到业务代码、测试和材料？',keywords:/文件|目录|tests|materials|\.py/,logic:'只保留理解和验证本轮任务所需的结构。'},
 business_objects:{question:'流程围绕哪些角色、记录和状态展开？',keywords:/报修|工单|报名|活动|记录|时间|状态|居民/,logic:'选择在流程中有身份、状态或数据关系的核心对象。'},
 workflow:{question:'事情按什么顺序发生？正常和例外路径是什么？',keywords:/路径|提交|受理|派单|处理|报名|候补|确认|取消/,logic:'按“角色 + 动作 + 结果”串起主路径，再补关键例外。'},
 constraints:{question:'哪些规则和保护行为不能被这次修改破坏？',keywords:/保持|只能|不能|不得|兼容|权限|状态/,logic:'把目标限制、权限规则和已有兼容要求分开记录。'},
 unknown_questions:{question:'材料没有回答、必须进一步核实的是什么？',keywords:/待确认|尚未|需要|是否|真实|观察/,logic:'未知项要写成可调查的问题，不能用猜测补齐。'},
 problem_statement:{question:'实际结果与期望结果之间的可观察差距是什么？',keywords:/问题|不知道|未显示|询问|期望|实际/,logic:'先写可复现差距，再讨论原因；原因未经验证要标成假设。'},
 supporting_evidence:{question:'哪些材料能直接支持这个问题确实存在？',keywords:/访谈|日志|问题单|记录|测试|观察/,logic:'同时保留来源和可核对事实，不用结论代替证据。'},
 allowed_scope:{question:'本轮需求允许改动哪些仓库相对路径？',keywords:/允许修改|修改范围/,logic:'对照本轮工程约定，只列本轮需要改动的模块；不把机器上的绝对路径写入修改范围。'},
 protected_scope:{question:'哪些文件和继承行为必须保持不变？',keywords:/保护路径|保护范围/,logic:'保留本轮约定的保护路径，新增测试放入允许的学习测试目录；不能通过删除测试放宽验收。'},
 preservation_tests:{question:'用哪些命令检查既有角色权限和保护行为？',keywords:/保护行为测试/,logic:'按本轮约定逐行记录JSON参数数组；填写命令不代表已经执行，结果需关联固定提交。'},
 acceptance_tests:{question:'怎样同时验证本轮新增需求和已释放的前轮回归？',keywords:/验收测试/,logic:'使用本轮验收命令，区分新增场景与继承回归；不要把整套测试通过当作长期使用效果。'},
 invariant_tests:{question:'哪些状态、只读和保存恢复条件始终不能被破坏？',keywords:/不变量测试/,logic:'将不变量对应到已登记断言和执行命令；失败时修订实现，不删除约束。'},
 field_target:{question:'本轮指标如何计量，实际值来自哪份运行记录？',keywords:/指标/,logic:'核对指标名称、目标与固定提交运行来源；目标值不是实际值，未运行不能写成达标。'},
}
const rule=computed(()=>fieldRules[field.value[0]]||(/unknown/.test(field.value[0])?fieldRules.unknown_questions:{question:`“${field.value[1].title}”需要由哪些事实支持？`,keywords:/问题|范围|用户|流程|规则|结果|证据/,logic:'先引用可核对事实，再写归纳判断；没有依据的部分标为待确认。'}))
const evidence=computed(()=>{
 const hint=contractReadingHint(field.value[0])
 if(hint)return {title:'本轮工程设计与验收材料',excerpt:hint}
 const candidates=sourceList.value
 const source=candidates.find(item=>rule.value.keywords.test(item.title))||candidates.find(item=>rule.value.keywords.test(item.content))||candidates[0]
 if(!source)return{title:'尚无可用材料',excerpt:'请先补充项目说明、访谈、日志或仓库信息。'}
 const lines=source.content.replace(/\r\n?/g,'\n').split('\n').map(line=>line.replace(/^\s*#{1,6}\s*/, '').trim()).filter(Boolean)
 const excerpt=lines.find(line=>rule.value.keywords.test(line))||lines[0]||source.content
 return{title:source.title,excerpt:excerpt.length>180?excerpt.slice(0,180)+'…':excerpt}
})
const guide=computed(()=>writingGuide(field.value[0],field.value[1]))
const progress=computed(()=>Math.round(((fieldIndex.value*phases.length+phase.value+1)/Math.max(1,props.fieldEntries.length*phases.length))*100))
function stop(){if(timer)clearInterval(timer);timer=undefined}
function advance(){if(hovering.value||paused.value)return;if(phase.value<phases.length-1){phase.value++;return}phase.value=0;fieldIndex.value=(fieldIndex.value+1)%Math.max(1,props.fieldEntries.length)}
function play(){stop();timer=setInterval(advance,3000)}
function focusModule(index:number){hovering.value=true;fieldIndex.value=index;phase.value=0}
function focusPhase(index:number){hovering.value=true;phase.value=index}
function resume(){hovering.value=false;play()}
function togglePause(){paused.value=!paused.value}
function selectModule(index:number){paused.value=true;fieldIndex.value=index;phase.value=0}
function selectPhase(index:number){paused.value=true;phase.value=index}
watch(()=>props.inputs,()=>{fieldIndex.value=0;phase.value=0;paused.value=false;play()})
onMounted(play)
onBeforeUnmount(stop)
</script>

<template>
 <section class="analysis-walkthrough" aria-label="自动分析过程演示">
  <header><h3>从材料到答案</h3><div class="analysis-playback"><span class="analysis-auto">{{paused?'演示已暂停':'自动演示'}}<template v-if="inputs?.project_context?.case_contract"> · 第{{inputs.project_context.case_contract.round}}轮</template></span><button type="button" @click="togglePause" :aria-pressed="paused">{{paused?'继续':'暂停'}}</button></div></header>
  <div class="analysis-progress" aria-hidden="true"><i :style="{width:progress+'%'}"/></div>
  <div class="analysis-modules" aria-label="分析模块"><button v-for="(item,index) in fieldEntries" :key="item[0]" :class="{active:fieldIndex===index}" @click="selectModule(index)" @mouseenter="focusModule(index)" @mouseleave="resume" @focus="focusModule(index)" @blur="resume">{{item[1].title}}</button></div>
  <ol class="analysis-phase-list"><li v-for="(item,index) in phases" :key="item.title" :class="{active:phase===index,done:phase>index}"><button :aria-label="item.title" @click="selectPhase(index)" @mouseenter="focusPhase(index)" @mouseleave="resume" @focus="focusPhase(index)" @blur="resume"><span aria-hidden="true">{{index+1}}</span>{{item.title}}</button></li></ol>
  <div class="analysis-stage" :key="field[0]+'-'+phase" aria-live="polite">
   <template v-if="phase===0"><b>{{field[1].title}}</b><p class="analysis-question">{{rule.question}}</p></template>
   <template v-else-if="phase===1"><b>依据：{{evidence.title}}</b><blockquote>{{evidence.excerpt}}</blockquote><p>材料没有说明的内容仍需确认。</p></template>
   <template v-else><b>组织你的答案</b><ol class="analysis-writing-steps"><li>先定位依据与来源，标明可核对的位置。</li><li>{{rule.logic}}</li><li>用下面的结构组织自己的结论，补充范围、未知与验证方法。</li></ol><p class="analysis-writing-structure">{{guide.structure}}</p><p class="analysis-writing-check"><strong>自查：</strong>{{guide.check}}</p></template>
  </div>
  <footer><span>仅展示作答方法；候选请主动打开查看。演示不会填写表单、勾选确认或执行测试。</span></footer>
 </section>
</template>
