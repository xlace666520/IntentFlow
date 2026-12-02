<script setup lang="ts">
import HomeGlyph from './HomeGlyph.vue'
import type { TeachingItem } from './teaching'

defineProps<{ item?: TeachingItem }>()
</script>

<template>
  <section id="home-model-description" class="if-home-inspector" aria-label="学习结构说明">
    <div class="if-home-inspector-copy" aria-live="polite" aria-atomic="true">
      <h2 class="if-home-inspector-title">
        <HomeGlyph :name="item && !item.id.startsWith('round-') ? item.id : 'project-context'" />
        {{ item?.title ?? '八阶段工程流程' }}
      </h2>
      <p>{{ item?.summary ?? '每一轮都从真实问题出发，经过理解、设计和实现，再用测试与运行观察检查效果。' }}</p>
      <dl v-if="item" class="if-home-inspector-fields">
        <div><dt>输入</dt><dd>{{ item.input }}</dd></div>
        <div><dt>任务</dt><dd>{{ item.task }}</dd></div>
        <div><dt>产出</dt><dd>{{ item.output }}</dd></div>
      </dl>
    </div>
    <a class="if-home-inspector-link" href="#teaching-framework">查看学习路线 <span aria-hidden="true">↗</span></a>
  </section>
</template>
