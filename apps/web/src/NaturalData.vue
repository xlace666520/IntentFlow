<script setup lang="ts">
import {computed} from 'vue'
import {naturalEntries,naturalLabel,naturalScalar,commandDisplay} from './naturalData'
const props=defineProps<{value:unknown;fieldKey?:string}>()
const commands=computed(()=>commandDisplay(props.fieldKey,props.value))
const isArray=computed(()=>Array.isArray(props.value))
const isObject=computed(()=>!!props.value&&typeof props.value==='object'&&!isArray.value)
const entries=computed(()=>isObject.value?naturalEntries(props.value as Record<string,unknown>):[])
const complex=(value:unknown)=>!!value&&typeof value==='object'
</script>

<template>
 <div class="natural-data">
  <pre v-if="commands!==undefined" class="test-command-display"><code>{{commands}}</code></pre>
  <ul v-else-if="isArray"><li v-for="(item,index) in (value as unknown[])" :key="index"><NaturalData v-if="complex(item)" :value="item"/><span v-else>{{naturalScalar(item)}}</span></li></ul>
  <dl v-else-if="entries.length" class="natural-data-fields">
   <div v-for="([key,item]) in entries" :key="key" class="natural-data-row">
    <dt>{{naturalLabel(key)}}</dt>
    <dd><NaturalData v-if="complex(item)" :value="item" :field-key="key"/><span v-else>{{naturalScalar(item)}}</span></dd>
   </div>
  </dl>
  <p v-else-if="isObject">相关记录已保存。</p>
  <p v-else>{{naturalScalar(value)}}</p>
 </div>
</template>

<style scoped>.test-command-display{box-sizing:border-box;width:100%;margin:8px 0;padding:12px;border:1px solid var(--if-border-default);border-radius:6px;background:var(--if-surface-secondary);white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.7 Consolas,monospace}.test-command-display code{font:inherit;color:inherit;background:none;padding:0}</style>
