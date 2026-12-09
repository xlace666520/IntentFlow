<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {codeRecordView} from './codeRecordPresentation'
const props=withDefaults(defineProps<{projectId:string;round:number;caseRoute?:'property'|'case'}>(),{caseRoute:'property'})
const emit=defineEmits<{(e:'changed'):void}>()
const files=ref<Record<string,string>>({}),preview=ref<any>(null),busy=ref(false),error=ref(''),message=ref(''),newPath=ref('')
const records=ref<any[]>([])
const recordItems=computed(()=>records.value.map(record=>({...record,view:codeRecordView(record)})))
async function readRecords(){records.value=await request('/records')}
const dirty=computed(()=>!!preview.value&&JSON.stringify(files.value)!==JSON.stringify(preview.value.content.files))
async function request(path:string,method='GET',body?:any){const response=await fetch(`/api/projects/${props.projectId}/${props.caseRoute}/code${path}`,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const value=await response.json();if(!response.ok)throw Error(typeof value.detail==='string'?value.detail:'修改未完成，请核对输入');return value}
async function load(){try{files.value=(await request('/files')).files;await readRecords()}catch(e:any){error.value=e.message}}
async function create(mode:'reference'|'model'|'manual'){busy.value=true;error.value='';message.value='';try{preview.value=await request('/preview','POST',{mode,files:mode==='manual'?files.value:{}});files.value={...preview.value.content.files};message.value='差异已生成，请审阅文件内容与修改范围。'}catch(e:any){error.value=e.message}finally{await readRecords().catch(()=>{});busy.value=false}}
async function apply(){if(!preview.value||dirty.value)return;busy.value=true;error.value='';try{preview.value=await request(`/${preview.value.id}/apply`,'POST',{confirmed:true});message.value=`已创建本地提交 ${preview.value.content.final_commit.slice(0,8)}，请登记最终提交。`;await readRecords();emit('changed')}catch(e:any){error.value=e.message}finally{busy.value=false}}
function add(){const name=newPath.value.trim();if(name&&!files.value[name])files.value[name]='';newPath.value=''}
onMounted(load)
</script>
<template><section class="code-change-workspace" aria-label="页面代码修改"><h4>第 {{round}} 轮参考与代码修改</h4><p>查看本轮参考方案、请求模型修改，或直接编辑允许范围的文件；审阅差异后应用并提交。</p><div class="code-actions"><el-button :disabled="busy" @click="create('reference')">查看本轮参考修改</el-button><el-button :disabled="busy" @click="create('model')">由模型生成修改</el-button><el-button :disabled="busy" @click="create('manual')">预览手动修改</el-button></div><details class="code-editor"><summary>编辑文件内容</summary><label v-for="(_,name) in files" :key="name">{{name}}<textarea v-model="files[name]" :aria-label="`代码 ${name}`" rows="14" spellcheck="false"/></label><div class="new-code-file"><input v-model="newPath" placeholder="新增文件相对路径，例如 learner_tests/test_extra.py"/><el-button @click="add">添加文件</el-button></div></details><article v-if="preview" class="code-preview"><h4>修改差异 · {{preview.content.mode==='reference'?'参考方案':preview.content.mode==='model'?'模型候选':'手动修改'}}</h4><pre>{{preview.content.diff}}</pre><p v-if="dirty">内容已修改，请重新预览后应用。</p><el-button type="primary" :disabled="busy||dirty||preview.status==='APPLIED'" @click="apply">应用并创建本地提交</el-button></article><details v-if="records.length" class="code-generation-records"><summary>代码候选与失败记录 · {{records.length}}项</summary>
 <article v-for="record in recordItems" :key="record.id" class="code-history-record" :data-record-id="record.id">
  <h4>{{record.view.status}}</h4>
  <dl class="code-record-meta">
   <dt>记录时间（北京时间）</dt><dd><time :datetime="record.created_at">{{record.view.time}}</time></dd>
   <dt>来源</dt><dd>{{record.view.source}}</dd>
   <dt>修改文件</dt><dd><ul v-if="record.view.files.length"><li v-for="name in record.view.files" :key="name"><code>{{name}}</code></li></ul><span v-else>{{record.kind==='CODE_GENERATION'?'未形成修改预览':'未记录修改文件'}}</span></dd>
   <dt>应用状态</dt><dd>{{record.view.application}}<code v-if="record.status==='APPLIED'&&record.content.final_commit"> · {{record.content.final_commit.slice(0,12)}}</code></dd>
  </dl>
  <p v-if="record.content.error" class="code-error">{{record.content.error}}</p>
  <p v-if="record.content.rationale">{{record.content.rationale}}</p>
  <details v-if="record.view.attempts.length" class="code-record-attempts"><summary>查看原始候选和检查结果</summary><pre>{{JSON.stringify(record.view.attempts,null,2)}}</pre></details>
  <p v-else class="code-record-empty">{{record.view.empty}}</p>
 </article>
 </details><p v-if="error" role="alert" class="code-error">{{error}}</p><p v-if="message" role="status">{{message}}</p></section></template>
<style scoped>.code-change-workspace{margin:20px 0;padding:18px;border:1px solid var(--if-border-default);border-radius:8px}.code-actions,.new-code-file{display:flex;flex-wrap:wrap;gap:10px}label{display:grid;gap:8px;margin:14px 0}textarea{width:100%;box-sizing:border-box;resize:vertical;padding:10px;font:14px/1.6 Consolas,monospace;border:1px solid var(--if-border-default);border-radius:6px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--if-surface-secondary);padding:15px;max-height:560px;overflow:auto}.code-error{color:#b42318}.new-code-file input{flex:1;min-width:180px}.code-history-record{margin:12px 0;padding:14px;border:1px solid var(--if-border-default);border-radius:7px}.code-history-record h4{margin:0 0 12px}.code-record-meta{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:8px 16px;margin:0 0 12px}.code-record-meta dt{font-weight:600}.code-record-meta dd{margin:0;overflow-wrap:anywhere}.code-record-meta ul{padding-left:18px;margin:0}.code-record-empty{color:var(--if-text-secondary);margin-bottom:0}@media(max-width:600px){.code-record-meta{grid-template-columns:1fr;gap:4px}.code-record-meta dd{margin-bottom:8px}}
</style>
