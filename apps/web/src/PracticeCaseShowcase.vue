<script setup lang="ts">
import { practiceCases } from './practiceCases'

defineProps<{ busy: boolean }>()
const emit = defineEmits<{ property: []; campus: [] }>()
const { property, campus } = practiceCases
</script>

<template>
  <div class="practice-case-grid">
    <article class="practice-case-card practice-case-featured">
      <span class="practice-case-type">物业报修 · 四轮实践</span>
      <h3>{{ property.title }}</h3>
      <p>{{ property.original }}</p>
      <ol class="practice-case-flow" aria-label="首轮报修流程">
        <li>居民报修</li><li>客服派单</li><li>维修处理</li><li>居民确认</li>
      </ol>
      <p class="practice-case-evidence"><b>实践任务</b> {{ property.assignment }}</p>
      <p class="practice-case-evidence"><b>工程证据</b> {{ property.evidence }}</p>
      <a class="practice-case-source" :href="property.source.url" target="_blank" rel="noopener noreferrer">{{ property.source.label }} <span aria-hidden="true">↗</span></a>
      <button type="button" :disabled="busy" class="practice-case-action" @click="emit('property')">
        打开物业案例 <span aria-hidden="true">→</span>
      </button>
    </article>
    <article class="practice-case-card">
      <span class="practice-case-type">活动报名 · 并发修复</span>
      <h3>{{ campus.title }}</h3>
      <p>{{ campus.original }}</p>
      <p class="practice-case-sample-label">教学模拟 · 修复前</p>
      <dl class="practice-case-metrics" aria-label="教学模拟样本">
        <div><dt>活动限额</dt><dd>30</dd></div><div><dt>并发请求</dt><dd>42</dd></div><div><dt>报名成功</dt><dd>34</dd></div>
      </dl>
      <p class="practice-case-evidence"><b>实践任务</b> {{ campus.assignment }}</p>
      <a class="practice-case-source" :href="campus.source.url" target="_blank" rel="noopener noreferrer">{{ campus.source.label }} <span aria-hidden="true">↗</span></a>
      <button type="button" :disabled="busy" class="practice-case-action" @click="emit('campus')">
        开始校园练习 <span aria-hidden="true">→</span>
      </button>
    </article>
  </div>
</template>

<style scoped>
.practice-case-grid {display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:14px}
.practice-case-card {
  display:flex;min-width:0;flex-direction:column;align-items:flex-start;gap:12px;
  padding:clamp(16px,2vw,26px);border:1px solid var(--if-border-default);border-radius:var(--if-radius-lg);
  background:linear-gradient(155deg,#11253d,#0b192a);color:var(--if-brand-silver);
}
.practice-case-featured {border-color:#3d648e;background:radial-gradient(ellipse at 90% 0%,#1c3b5f,transparent 67%),#102339}
.practice-case-card h3 {margin:0;color:#edf5ff;font-size:clamp(1.1rem,2vw,1.5rem)}
.practice-case-card p {margin:0;color:#adc2d8;line-height:1.65}
.practice-case-type {color:#aacdf3;font-size:var(--if-font-size-sm);font-weight:650}
.practice-case-flow,.practice-case-metrics {display:grid;width:100%;gap:6px;margin:0;padding:0}
.practice-case-flow {grid-template-columns:repeat(4,minmax(0,1fr));list-style:none}
.practice-case-metrics {grid-template-columns:repeat(3,minmax(0,1fr))}
.practice-case-flow li,.practice-case-metrics div {
  min-width:0;padding:8px;border:1px solid #2a4561;border-radius:var(--if-radius-sm);
  background:#0c1d31;font-size:var(--if-font-size-sm);text-align:center;
}
.practice-case-metrics dt {color:#adc2d8;font-size:var(--if-font-size-xs)}
.practice-case-metrics dd {margin:0;color:#edf5ff;font-size:1.35rem;font-variant-numeric:tabular-nums}
.practice-case-evidence {font-size:var(--if-font-size-sm)}
.practice-case-evidence b {color:#dcecff}
.practice-case-card .practice-case-sample-label{color:#a8cae8;font-size:var(--if-font-size-xs)}
.practice-case-source{display:inline-block;margin-top:auto;color:#99cef1;font-size:var(--if-font-size-xs);text-underline-offset:3px;overflow-wrap:anywhere}
.practice-case-action {
  display:flex;align-items:center;gap:10px;min-height:40px;padding:6px 14px;
  border:1px solid #456b96;border-radius:var(--if-radius-sm);background:#173756;color:#edf5ff;font:inherit;cursor:pointer;
}
.practice-case-action:hover,.practice-case-action:focus-visible {border-color:var(--if-brand-ice);outline-offset:3px}
.practice-case-action:disabled {opacity:.65;cursor:wait}
@media(max-width:850px){.practice-case-grid{grid-template-columns:minmax(0,1fr)}}
@media(max-width:400px){.practice-case-flow{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>
