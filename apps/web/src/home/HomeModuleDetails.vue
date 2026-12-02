<script setup lang="ts">
import HomeGlyph from './HomeGlyph.vue'
import type { TeachingItem } from './teaching'

defineProps<{ item?: TeachingItem }>()

const fields = [
  { key: 'input', label: '输入', icon: 'M4 3h6l2 2h4v9H4zM7 8h6m-6 3h4' },
  { key: 'task', label: '任务', icon: 'M4 5h13M4 10h13M4 15h13M8 3v4m5 1v4m-6 1v4' },
  { key: 'output', label: '产出', icon: 'M4 4h12v12H4zM7 10l2 2 4-5' },
] as const
</script>

<template>
  <section id="home-model-description" class="if-home-inspector" aria-label="学习结构说明">
    <div class="if-home-inspector-content" aria-live="polite" aria-atomic="true">
      <Transition name="if-inspector"
        @before-enter="$event.removeAttribute('aria-hidden')"
        @before-leave="$event.setAttribute('aria-hidden', 'true')">
        <div :key="item?.id ?? 'overview'" class="if-home-inspector-copy">
          <h2 class="if-home-inspector-title">
            <HomeGlyph :name="item && !item.id.startsWith('round-') ? item.id : 'project-context'" />
            {{ item?.title ?? '八阶段工程流程' }}
          </h2>
          <p>{{ item?.summary ?? '每一轮都从真实问题出发，经过理解、设计和实现，再用测试与运行观察检查效果。' }}</p>
          <dl v-if="item" class="if-home-inspector-fields">
            <div v-for="field in fields" :key="field.key" :class="`is-${field.key}`">
              <dt>
                <span class="if-home-inspector-marker" aria-hidden="true">
                  <svg viewBox="0 0 20 20" fill="none">
                    <path :d="field.icon" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"/>
                  </svg>
                </span>
                {{ field.label }}
              </dt>
              <dd>{{ item[field.key] }}</dd>
            </div>
          </dl>
        </div>
      </Transition>
    </div>
    <a class="if-home-inspector-link" href="#teaching-framework">查看学习路线 <span aria-hidden="true">↗</span></a>
  </section>
</template>
