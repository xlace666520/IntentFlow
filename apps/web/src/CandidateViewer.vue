<script setup lang="ts">
import {computed,ref} from 'vue'
import NaturalData from './NaturalData.vue'
import {naturalLabel,orderedCandidateEntries} from './naturalData'
const props=defineProps<{value:unknown}>()
const expanded=ref(true),fullscreen=ref(false)
const entries=computed(()=>orderedCandidateEntries(props.value))
</script>
<template>
 <section class="candidate-viewer" aria-label="完整模型候选">
  <div class="candidate-reading-actions"><el-button size="small" @click="expanded=true">展开全部</el-button><el-button size="small" @click="expanded=false">收起全部</el-button><el-button size="small" @click="fullscreen=true">全屏阅读</el-button></div>
  <div v-if="expanded" class="candidate-content"><section v-for="([key,value]) in entries" :key="key" class="candidate-field" :data-candidate-field="key"><h4>{{naturalLabel(key)}}</h4><NaturalData :value="value" :field-key="key"/></section></div>
  <p v-else>候选正文已收起，点击“展开全部”可继续阅读。</p>
  <details class="candidate-raw"><summary>查看原始JSON（技术详情）</summary><pre>{{JSON.stringify(value,null,2)}}</pre></details>
 </section>
 <el-dialog v-model="fullscreen" title="完整模型候选 · 只读" fullscreen append-to-body class="candidate-reader-dialog" :close-on-click-modal="false">
  <div class="candidate-content"><section v-for="([key,value]) in entries" :key="key" class="candidate-field" :data-candidate-field="key"><h4>{{naturalLabel(key)}}</h4><NaturalData :value="value" :field-key="key"/></section></div>
  <template #footer><el-button type="primary" @click="fullscreen=false">关闭阅读</el-button></template>
 </el-dialog>
</template>
<style scoped>
.candidate-reading-actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}.candidate-reading-actions .el-button{margin:0}.candidate-content{min-width:0;overflow-wrap:anywhere}.candidate-field{padding:12px 0;border-bottom:1px solid var(--if-border-subtle);min-width:0}.candidate-field h4{margin:0 0 9px;color:var(--if-text-primary)}.candidate-content :deep(.natural-data){max-height:none;overflow:visible;white-space:pre-wrap}.candidate-content :deep(ul){padding-left:24px}.candidate-content :deep(li){padding:2px 0;border:0;border-radius:0;background:none}.candidate-raw pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:none;overflow:visible}
</style>
