<script setup lang="ts">
const props = defineProps<{content:{status:string;is_post_freeze_supplement:boolean;attempt_no:number;
  items:{claim_id:string;verdict:string;gap:string;next_action:string;source_refs:string[]}[];
  provider_advice:{provider_status:string;suggestions:string[];error_summary:string}}; busy:boolean;
  citations:{citation_id:string;title:string;line_from?:number;line_to?:number;code_commit?:string}[]}>()
const emit = defineEmits<{retry:[attempt:number]}>()
const labels:Record<string,string> = {SUPPORTED:'规则支持',CONFLICTED:'与材料冲突',LIMITED:'存在适用限制',
  INSUFFICIENT:'证据不足',REVIEW_REQUIRED:'需要人工检视'}
function referenceLabels(ids:string[]){
 return props.citations.filter(citation=>ids.includes(citation.citation_id)).map(citation=>
  `${citation.title} · ${citation.line_from===undefined?citation.code_commit:`第 ${citation.line_from}–${citation.line_to} 行`}`)
}
</script>

<template>
 <section class="evidence-feedback" aria-label="证据反馈">
  <p>材料版本、位置及执行记录已校验。</p>
  <p v-if="content.is_post_freeze_supplement">冻结后补充分析，冻结结论保持原值。</p>
  <h4>受控主题核对</h4>
  <article v-for="item in content.items" :key="item.claim_id">
   <b>{{labels[item.verdict]||item.verdict}}</b><p>{{item.gap}}</p><p>{{item.next_action}}</p>
   <small v-if="item.source_refs.length">关联引用：{{referenceLabels(item.source_refs).join('、')}}</small>
  </article>
  <section v-if="content.provider_advice.provider_status!=='DISABLED'" aria-label="模型补充建议">
   <h4>模型补充建议</h4>
   <p v-if="content.provider_advice.provider_status==='PENDING'">建议正在生成，可稍后读取提交记录。</p>
   <p v-if="content.provider_advice.error_summary">{{content.provider_advice.error_summary}}</p>
   <ul v-if="content.provider_advice.suggestions.length"><li v-for="suggestion in content.provider_advice.suggestions" :key="suggestion">{{suggestion}}</li></ul>
   <el-button v-if="['FAILED','PENDING'].includes(content.provider_advice.provider_status)" :disabled="props.busy"
    @click="emit('retry',content.attempt_no)">重新请求模型建议</el-button>
  </section>
 </section>
</template>
