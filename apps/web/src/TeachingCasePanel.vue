<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import MarkdownContent from './MarkdownContent.vue'
import IndependentTask from './IndependentTask.vue'
import './property.css'

type Material = { id: string; title: string; data: { content?: string; material_version?: string; source_label?: string } }
type Completion = { ready?: boolean; checks: Array<{ id: string; label: string; passed: boolean }> }
const props = defineProps<{
  label: string; stage: string; round: number; busy: boolean; closed: boolean;
  materials: Material[]; completion: Completion; frozenSummary?: string; projectId?:string; fullyFrozen?:boolean;
}>()
const emit = defineEmits<{ close: [summary: string]; next: [] }>()
const openedId = ref('')
const drawer = ref(false)
const challenge = ref(false)
const summary = ref('')
const material = computed(() => props.materials.find(item => item.id === openedId.value))

function showMaterial(id: string) {
  openedId.value = id
  drawer.value = true
}

watch(() => props.round, () => {
  drawer.value = false
  openedId.value = ''
  summary.value = ''
})
defineExpose({ showMaterial })
</script>

<template>
  <section class="property-case" v-loading="busy" :aria-label="label">
    <slot name="intro" />
    <details class="property-materials" :open="stage==='project-context'||stage==='problem-evidence'">
      <summary>第 {{ round }} 轮资料室 · {{ materials.length }} 项</summary>
      <p>仅显示本轮资料。后续轮次资料在开启后释放。</p>
      <div class="material-grid">
        <button v-for="item in materials" :key="item.id" @click="showMaterial(item.id)">
          <b>{{ item.title }}</b><span>第 {{ round }} 轮 · 阅读</span>
        </button>
      </div>
    </details>
    <slot />
    <article v-if="stage==='next-change'||closed" class="property-card">
      <h3>复盘并结束第 {{ round }} 轮</h3>
      <ul><li v-for="check in completion.checks" :key="check.id">{{ check.passed?'已满足':'未满足' }} · {{ check.label }}</li></ul>
      <label v-if="!closed" class="property-field">成果、证据、限制和遗留问题
        <textarea v-model="summary" rows="5" placeholder="至少20字，说明成果、证据、限制与后续计划" />
      </label>
      <p v-else>{{ frozenSummary }}</p>
      <el-button v-if="!closed" type="primary" :disabled="!completion.ready||summary.trim().length<20" @click="emit('close',summary)">
        确认总结并结束本轮
      </el-button>
      <el-button v-if="closed&&round<4" type="primary" @click="emit('next')">开启第 {{ round+1 }} 轮并释放材料</el-button>
      <p v-if="closed&&round===4">四轮教学任务已完成，可回看各轮成果与后续计划。</p>
      <el-button v-if="fullyFrozen&&projectId" type="primary" @click="challenge=true">进入四轮后独立排障挑战</el-button>
    </article>
  </section>
  <el-drawer v-model="drawer" :title="material?.title||'本轮材料'" size="min(760px,96vw)">
    <p>第 {{ round }} 轮 · {{ material?.data.source_label||'人工提供' }} · {{ material?.data.material_version }}</p>
    <MarkdownContent :source="material?.data.content||''" />
  </el-drawer>
  <el-drawer v-if="fullyFrozen&&projectId" v-model="challenge" title="四轮后独立排障挑战" size="min(850px,96vw)">
    <IndependentTask v-if="challenge" :key="projectId" :project-id="projectId"/>
  </el-drawer>
</template>
