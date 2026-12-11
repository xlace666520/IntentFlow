<script setup lang="ts">
import {computed} from 'vue'
import MarkdownContent from './MarkdownContent.vue'
import NaturalData from './NaturalData.vue'

const props=defineProps<{title:string;data?:Record<string,unknown>}>()
const data=computed(()=>props.data||{})
const round=computed(()=>data.value.teaching_round)
const source=computed(()=>data.value.source_label)
const version=computed(()=>data.value.material_version)
const content=computed(()=>data.value.content)
const json=computed(()=>typeof data.value.origin==='string'&&/\.json$/i.test(data.value.origin))
const metadata=computed(()=>round.value&&source.value&&version.value
 ? '所属：第'+round.value+'轮；材料版本：'+version.value+'；来源：'+source.value+'。'
 : undefined)
</script>

<template>
 <div class="material-document">
  <dl v-if="round||source||version" class="material-metadata" aria-label="资料信息">
   <div v-if="round"><dt>所属轮次</dt><dd>第 {{round}} 轮</dd></div>
   <div v-if="source"><dt>来源</dt><dd>{{source}}</dd></div>
   <div v-if="version"><dt>材料版本</dt><dd>{{version}}</dd></div>
  </dl>
  <pre v-if="json&&typeof content==='string'" class="material-json" tabindex="0" aria-label="JSON 材料"><code>{{content}}</code></pre>
  <MarkdownContent v-else-if="typeof content==='string'" :source="content" :document-title="title" :material-metadata="metadata"/>
  <NaturalData v-else :value="data"/>
 </div>
</template>
