<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import HomeCoreVisual from './HomeCoreVisual.vue'
import HomeModuleDetails from './HomeModuleDetails.vue'
import HomeTeachingRoute from './HomeTeachingRoute.vue'
import { rounds, stages } from './teaching'
import './home.css'

defineProps<{ busy: boolean; error: string }>()
const emit = defineEmits<{
  experience: []
  demo: []
  create: []
  openWorkspace: []
  help: []
}>()

type PreviewSource = 'model' | 'route'
const previews = ref<Record<PreviewSource, string | null>>({ model: null, route: null })
const selectedId = ref('project-context')
const activeId = computed(() => previews.value.route ?? previews.value.model ?? selectedId.value)
const activeItem = computed(() => [...rounds, ...stages].find(item => item.id === activeId.value))
const previewClearTimers: Partial<Record<PreviewSource, ReturnType<typeof setTimeout>>> = {}
const modelElement = ref<HTMLElement>()
let lightMotion: MediaQueryList | undefined

function moveModelLight(event: PointerEvent) {
  if (event.pointerType !== 'mouse' || !modelElement.value) return
  lightMotion ??= window.matchMedia('(hover: hover) and (pointer: fine) and (min-width: 701px) and (prefers-reduced-motion: no-preference)')
  if (!lightMotion.matches) return
  const bounds = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const x = (event.clientX - bounds.left) / bounds.width - 0.5
  const y = (event.clientY - bounds.top) / bounds.height - 0.5
  modelElement.value.style.setProperty('--hero-light-x', `${x * 16}%`)
  modelElement.value.style.setProperty('--hero-light-y', `${y * 10}%`)
}

function showPreview(source: PreviewSource, id: string | null) {
  if (previewClearTimers[source]) clearTimeout(previewClearTimers[source])
  previewClearTimers[source] = undefined
  if (id) {
    previews.value[source] = id
    return
  }
  previewClearTimers[source] = setTimeout(() => {
    previews.value[source] = null
    previewClearTimers[source] = undefined
  }, 110)
}

function selectModule(id: string) {
  for (const timer of Object.values(previewClearTimers)) {
    if (timer) clearTimeout(timer)
  }
  for (const source of Object.keys(previewClearTimers) as PreviewSource[]) {
    previewClearTimers[source] = undefined
  }
  selectedId.value = id
  previews.value = { model: id, route: id }
}

onBeforeUnmount(() => {
  for (const timer of Object.values(previewClearTimers)) {
    if (timer) clearTimeout(timer)
  }
})
</script>

<template>
  <div class="if-home">
    <header class="if-home-header">
      <div class="if-home-identity">
        <a class="if-home-wordmark" href="#project-philosophy" aria-label="IntentFlow 项目理念">
          <img src="/intentflow-mark.svg" width="41" height="41" alt="">
          <span>IntentFlow</span>
        </a>
        <div class="if-home-academy">
          <img src="/IntentFlow_Academy_Logo.svg" width="47" height="47" alt="">
          <span>信息与软件工程学院</span>
        </div>
      </div>
      <nav class="if-home-nav" aria-label="首页导航">
        <a href="#project-philosophy">项目理念</a>
        <a href="#teaching-framework">教学框架</a>
        <a href="#practice-case">实践案例</a>
        <a href="#home-projects">产品体验</a>
        <a href="#project-outcomes">项目成果</a>
      </nav>
      <button class="if-home-workbench" type="button" :disabled="busy" @click="emit('openWorkspace')">
        进入工作台 <span aria-hidden="true">→</span>
      </button>
    </header>

    <main id="workspace-main" class="if-home-main" tabindex="-1" :aria-busy="busy">
      <div class="if-home-first-screen">
        <svg class="if-home-atmosphere" viewBox="0 0 1600 900" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <linearGradient id="if-home-ray" x1="0" x2="1" y1="0" y2="1" gradientUnits="objectBoundingBox">
              <stop offset="0" stop-color="#a5c9ff" stop-opacity=".38"/>
              <stop offset=".44" stop-color="#4d8eff" stop-opacity=".14"/>
              <stop offset="1" stop-color="#4d8eff" stop-opacity="0"/>
            </linearGradient>
            <linearGradient id="if-home-flow">
              <stop offset="0" stop-color="#3b8ffe" stop-opacity="0"/>
              <stop offset=".42" stop-color="#3b8ffe" stop-opacity=".30"/>
              <stop offset="1" stop-color="#77aaff" stop-opacity=".02"/>
            </linearGradient>
            <linearGradient id="if-home-horizon">
              <stop offset="0" stop-color="#66a5ff" stop-opacity=".03"/>
              <stop offset=".24" stop-color="#78b4ff" stop-opacity=".58"/>
              <stop offset=".50" stop-color="#ceeaff" stop-opacity=".96"/>
              <stop offset=".76" stop-color="#78b4ff" stop-opacity=".48"/>
              <stop offset="1" stop-color="#66a5ff" stop-opacity=".03"/>
            </linearGradient>
            <filter id="if-home-beam-blur"><feGaussianBlur stdDeviation="24"/></filter>
            <filter id="if-home-horizon-blur"><feGaussianBlur stdDeviation="5"/></filter>
          </defs>
          <path d="M252-115 399-130 957 632 759 634Z" fill="url(#if-home-ray)" filter="url(#if-home-beam-blur)"/>
          <g fill="none" stroke="url(#if-home-flow)">
            <path d="M-90 570C386 672 526 449 821 411c386-50 461-279 807-304"/>
            <path d="M-70 600c482 115 616-158 906-185 363-34 481-245 790-256"/>
            <path d="M-70 631c462 76 628-171 932-215 363-52 468-206 763-214"/>
            <path d="M-70 665c462 69 635-198 936-245 330-52 484-176 769-178"/>
            <path d="M-65 701c481 36 664-216 958-280 348-75 468-132 743-133"/>
          </g>
          <path d="M-28 883C381 722 1151 724 1628 882" fill="none" stroke="url(#if-home-horizon)" stroke-width="14" filter="url(#if-home-horizon-blur)"/>
          <path d="M-28 883C381 722 1151 724 1628 882" fill="none" stroke="url(#if-home-horizon)" stroke-width="1.65"/>
        </svg>

        <p v-if="error" class="if-home-error" role="alert">{{ error }}</p>
        <div class="if-home-hero">
          <section class="if-home-narrative" aria-labelledby="home-title">
            <div class="if-home-intro" @pointermove="moveModelLight">
              <div class="if-home-kicker">INTENTFLOW</div>
              <h1 id="home-title">意图驱动的<br>软件工程<span>学习范式</span></h1>
              <p class="if-home-lede">从真实问题出发，在 <strong>四轮演进 × 八阶段实践</strong> 中完成需求分析、工程实现与验证，用证据判断软件有没有变得更好。</p>
            </div>
            <div class="if-home-actions">
              <button class="if-home-cta if-home-cta-primary" type="button" :disabled="busy" @click="emit('experience')">
                体验物业管理完整示例 <span aria-hidden="true">→</span>
              </button>
              <a class="if-home-cta" href="#teaching-framework">了解学习路线</a>
            </div>
            <div class="if-home-start-links" aria-label="项目入口">
              <button class="if-home-start-card" type="button" aria-labelledby="home-create-label" aria-describedby="home-create-description" :disabled="busy" @click="emit('create')">
                <span class="if-home-start-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none">
                    <path d="M12 4v16M4 12h16" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                  </svg>
                </span>
                <span class="if-home-start-copy"><b id="home-create-label">创建自己的项目</b><small id="home-create-description">从真实问题出发，开始新的工程实践。</small></span>
                <span class="if-home-start-arrow" aria-hidden="true">→</span>
              </button>
              <a class="if-home-start-card" href="#home-projects">
                <span class="if-home-start-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none">
                    <path d="M3.5 7.5h6l2 2h9v9.5a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V7.5Z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
                    <path d="M3.5 10h17" stroke="currentColor" stroke-opacity=".55"/>
                  </svg>
                </span>
                <span class="if-home-start-copy"><b>继续项目</b><small>回到已有项目，继续当前工程任务。</small></span>
                <span class="if-home-start-arrow" aria-hidden="true">→</span>
              </a>
            </div>
          </section>

          <div ref="modelElement" class="if-home-model">
            <HomeCoreVisual :rounds="rounds" :stages="stages" :active-id="activeId" :selected-id="selectedId"
              @preview="showPreview('model', $event)" @select="selectModule"/>
          </div>
          <HomeModuleDetails :item="activeItem"/>
        </div>

        <div class="if-home-route">
          <HomeTeachingRoute :active-id="activeId" :selected-id="selectedId" @preview="showPreview('route', $event)" @select="selectModule"/>
        </div>
        <a class="if-home-explore" href="#project-philosophy">
          <svg viewBox="0 0 26 34" width="25" height="32" fill="none" aria-hidden="true">
            <rect x="4.5" y="2.5" width="17" height="28" rx="8.5" stroke="currentColor" stroke-width="1.35"/>
            <path d="M13 7v6" stroke="currentColor" stroke-width="1.35" stroke-linecap="round"/>
          </svg>
          向下探索项目 <span aria-hidden="true">⌄</span>
        </a>
      </div>

      <div class="if-home-resources">
        <slot/>
        <div class="if-home-extra-links">
          <button type="button" :disabled="busy" @click="emit('demo')">开始新的物业智能演示</button>
          <button type="button" @click="emit('help')">学习与操作指南</button>
        </div>
      </div>
    </main>
  </div>
</template>
