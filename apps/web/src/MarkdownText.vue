<script setup lang="ts">
import type {MarkdownInline} from './markdown'
defineProps<{parts?:MarkdownInline[]}>()
</script>

<template>
 <template v-for="(part,index) in parts" :key="index">
  <strong v-if="part.kind==='strong'">{{part.text}}</strong>
  <code v-else-if="part.kind==='code'">{{part.text}}</code>
  <template v-else>{{part.text}}</template>
 </template>
</template>
