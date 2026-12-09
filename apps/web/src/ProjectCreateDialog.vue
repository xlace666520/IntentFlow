<script setup lang="ts">
import {computed,watch} from 'vue'
import {iterationGoals,iterationTitle,propertyIterationGoals} from './agile'
import TextEntries from './TextEntries.vue'

type CreateForm = {
 name:string; description:string; mode:string; repository:string; branch:string; base_commit:string
 problem_statement:string; raw_materials:string; manifest_path:string
 iteration_count:number; iteration_length_weeks:number; iteration_goals:string[]
 ai_enabled:boolean; ai_provider:string; ai_model:string; ai_endpoint:string; api_key:string
}
const creating=defineModel<boolean>({required:true})
const createForm=defineModel<CreateForm>('form',{required:true})
const props=defineProps<{busy:boolean;error:string;aiTest:string;aiProviders:AIProvider[];reviewClose:(done:()=>void)=>void}>()
const emit=defineEmits<{create:[];'test-connection':[];'configuration-changed':[]}>()

type AIProvider = {id:string;name:string;models:string[];default_model:string;custom_endpoint?:boolean;optional_api_key_on_loopback?:boolean}

const builtInCase=computed(()=>['property','campus'].includes(createForm.value.mode))
const campusGoals=[
 '实现活动报名、容量保护、防重复报名与本人取消。',
 '按试用反馈展示本人报名状态、报名序号和剩余名额。',
 '根据本轮数据比较人工确认与按序自动递补。',
 '处理容量调整、退选重报和旧记录恢复。',
]
const selectedAIProvider=computed(()=>props.aiProviders.find(provider=>provider.id===createForm.value.ai_provider))
const canUseAnonymousAI=computed(()=>{
 if(!selectedAIProvider.value?.optional_api_key_on_loopback)return false
 try {
  const endpoint=new URL(createForm.value.ai_endpoint)
  return ['http:','https:'].includes(endpoint.protocol)&&['localhost','127.0.0.1','[::1]'].includes(endpoint.hostname)
 } catch {return false}
})
const canUseAI=computed(()=>Boolean(selectedAIProvider.value&&createForm.value.ai_model.trim()
 &&(!selectedAIProvider.value.custom_endpoint||createForm.value.ai_endpoint.trim())
 &&(canUseAnonymousAI.value||createForm.value.api_key.trim())))
function changeAIProvider(){
 createForm.value.ai_model=selectedAIProvider.value?.default_model||''
 createForm.value.ai_endpoint=''
 createForm.value.api_key=''
}
watch(()=>[createForm.value.ai_provider,createForm.value.ai_model,createForm.value.ai_endpoint,createForm.value.api_key],()=>emit('configuration-changed'))

function onModeChange(mode:string){
 if(mode!=='campus'&&mode!=='property')return
 if(!createForm.value.name.trim()){
  createForm.value.name=mode==='property'?'我的物业管理实践':'我的校园活动报名实践'
  createForm.value.description=mode==='property'
   ?'完成居民提交、客服受理派单、维修处理和居民确认的最小可用版本。'
   :'完成学生报名与取消，再根据试用反馈改进查询、候补和维护。'
 }
 createForm.value.iteration_count=4
 createForm.value.iteration_length_weeks=2
 createForm.value.iteration_goals=mode==='property'?[...propertyIterationGoals]:[...campusGoals]
}

function resizeIterationGoals(){
 createForm.value.iteration_goals=iterationGoals(createForm.value.iteration_count,createForm.value.iteration_goals)
}
</script>

<template>
<el-dialog v-model="creating" class="project-create-dialog" title="创建 IntentFlow 项目" width="min(860px,96vw)" :close-on-click-modal="false" :before-close="reviewClose">
 <el-form :disabled="busy" label-position="top">
  <el-alert v-if="error" :title="error" type="error" :closable="false"/>
  <el-alert title="物业管理和校园活动报名均提供完整四轮教学任务。" type="info" :closable="false"/>
  <el-form-item label="你想从哪里开始？"><el-radio-group v-model="createForm.mode" @change="onModeChange"><el-radio-button value="property">物业管理示例</el-radio-button><el-radio-button value="campus">校园活动报名</el-radio-button><el-radio-button value="blank">空白项目</el-radio-button><el-radio-button value="git">版本库项目</el-radio-button><el-radio-button value="benchmark">基准案例</el-radio-button></el-radio-group><div class="source-description">{{createForm.mode==='property'?'四轮体验物业报修改进：最小原型、前向部署访谈、数据需求、运行维护。':createForm.mode==='campus'?'四轮改进校园活动报名：报名取消、状态查询、候补递补和容量维护。':createForm.mode==='git'?'从已有 Git 仓库开始，系统会读取目录、说明和历史。':createForm.mode==='benchmark'?'从符合格式的本地案例清单导入。':'从项目说明开始，代码仓库可以稍后连接。'}}</div></el-form-item>
  <div class="form-two"><el-form-item label="项目名称"><el-input v-model="createForm.name" aria-label="项目名称" placeholder="例如：青禾社区物业服务改进"/></el-form-item><el-form-item :label="createForm.mode==='property'?'本次用户请求':'项目说明'"><el-input v-model="createForm.description" :type="createForm.mode==='property'?'textarea':'text'" :rows="3" :placeholder="createForm.mode==='property'?'说明居民遇到的问题和希望智能体完成的任务':'一句话说明要改进什么'"/></el-form-item></div>
  <template v-if="createForm.mode==='git'||createForm.mode==='blank'"><el-form-item :label="createForm.mode==='git'?'代码仓库网址或本地路径':'代码仓库（可选）'"><el-input v-model="createForm.repository"/></el-form-item><div class="form-two"><el-form-item label="分支（可选）"><el-input v-model="createForm.branch"/></el-form-item><el-form-item label="初始代码版本"><el-input v-model="createForm.base_commit" placeholder="留空表示使用当前版本"/></el-form-item></div></template>
  <el-form-item v-if="createForm.mode==='benchmark'" label="基准案例清单本地路径"><el-input v-model="createForm.manifest_path"/></el-form-item><el-form-item v-if="!builtInCase" label="问题陈述"><el-input v-model="createForm.problem_statement" placeholder="用一句话说明当前结果与期望结果的差距"/></el-form-item><el-form-item v-if="!builtInCase" label="原始材料（可选）"><TextEntries v-model="createForm.raw_materials" label="原始材料" placeholder="例如：访谈记录、运行日志或问题单"/></el-form-item>
  <h3 class="project-form-section">敏捷迭代计划</h3>
  <el-alert v-if="builtInCase" title="示例固定为 4 轮，每轮 2 周；创建后可在工作台查看完整路线。" type="info" :closable="false"/>
  <div v-else class="form-two"><el-form-item label="计划迭代轮数（至少 4 轮）"><el-select v-model="createForm.iteration_count" @change="resizeIterationGoals"><el-option v-for="n in [4,5,6,7,8]" :key="n" :value="n" :label="`${n} 轮`"/></el-select></el-form-item><el-form-item label="每轮周期"><el-select v-model="createForm.iteration_length_weeks"><el-option v-for="n in [1,2,3,4]" :key="n" :value="n" :label="`${n} 周`"/></el-select></el-form-item></div>
  <div class="iteration-editor" aria-label="迭代目标"><article v-for="(goal,index) in createForm.iteration_goals" :key="index"><span>第 {{index+1}} 轮</span><b>{{iterationTitle(index)}}</b><el-input v-if="!builtInCase" v-model="createForm.iteration_goals[index]" :aria-label="`第 ${index+1} 轮目标`" placeholder="用一句话说明本轮要验证或交付什么"/><p v-else>{{goal}}</p></article></div>
  <h3 class="project-form-section">智能辅助（可选）</h3>
  <p v-if="createForm.mode==='property'" class="demo-mode-note">启用后会调用真实模型生成分析候选；案例材料与工单为模拟数据，正式结论仍需人工确认。</p>
  <el-switch v-model="createForm.ai_enabled" active-text="使用智能辅助" inactive-text="使用手工模式"/>
  <template v-if="createForm.ai_enabled">
   <el-alert title="启用后请先测试连接。密钥仅保存在本机独立密钥目录中。" type="info" :closable="false"/>
   <div class="form-two">
    <el-form-item label="服务商"><el-select v-model="createForm.ai_provider" :disabled="busy" @change="changeAIProvider"><el-option v-for="provider in aiProviders" :key="provider.id" :value="provider.id" :label="provider.name"/></el-select></el-form-item>
    <el-form-item label="模型"><el-select v-model="createForm.ai_model" :disabled="busy" filterable allow-create default-first-option><el-option v-for="model in selectedAIProvider?.models" :key="model" :value="model" :label="model"/></el-select></el-form-item>
    <el-form-item v-if="selectedAIProvider?.custom_endpoint" label="服务地址"><el-input v-model="createForm.ai_endpoint" :disabled="busy" placeholder="http://localhost:11434/v1"/></el-form-item>
    <el-form-item :label="createForm.ai_provider==='bigmodel'?'智谱接口密钥':canUseAnonymousAI?'接口密钥（选填）':'接口密钥'"><el-input v-model="createForm.api_key" :disabled="busy" type="password" show-password/></el-form-item>
   </div>
   <el-button :disabled="busy||!canUseAI" @click="emit('test-connection')">测试连接</el-button><span class="success-text">{{aiTest}}</span>
  </template>
 </el-form>
 <template #footer><el-button :disabled="busy" @click="creating=false">取消</el-button><el-button type="primary" :loading="busy" :disabled="busy||!createForm.name.trim()||(createForm.mode==='property'&&!createForm.description.trim())||(createForm.ai_enabled&&!canUseAI)" @click="emit('create')">创建并进入第 1 轮</el-button></template>
</el-dialog>
</template>
