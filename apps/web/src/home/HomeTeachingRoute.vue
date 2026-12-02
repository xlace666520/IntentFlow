<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import HomeGlyph from './HomeGlyph.vue'
import { rounds, stages } from './teaching'

const props = defineProps<{ activeId: string; selectedId?: string }>()
const emit = defineEmits<{
  preview: [id: string | null]
  select: [id: string]
}>()

const focusedId = ref<string | null>(null)
const hoveredId = ref<string | null>(null)
const previewId = computed(() => hoveredId.value ?? focusedId.value)
watch(previewId, (id) => emit('preview', id))

function hover(id: string | null, event: PointerEvent) {
  if (event.pointerType !== 'touch') hoveredId.value = id
}

function focus(id: string, event: FocusEvent) {
  focusedId.value = (event.currentTarget as HTMLButtonElement).matches(':focus-visible') ? id : null
}

const groups = [
  { kind: 'round', count: '4', label: '轮演进', note: '教学框架 · 不表示实际项目进度', items: rounds },
  { kind: 'stage', count: '8', label: '工程阶段', note: '每一轮都经历八个工程阶段', items: stages },
] as const

type RouteGroupKind = (typeof groups)[number]['kind']
type IndicatorState = { left: number; top: number; width: number; height: number; visible: boolean }

const indicators = reactive<Record<RouteGroupKind, IndicatorState>>({
  round: { left: 0, top: 0, width: 0, height: 0, visible: false },
  stage: { left: 0, top: 0, width: 0, height: 0, visible: false },
})
const listElements = new Map<RouteGroupKind, HTMLElement>()
const itemElements = new Map<string, HTMLElement>()
let resizeObserver: ResizeObserver | undefined

function setListRef(kind: RouteGroupKind, element: Element | null) {
  if (element instanceof HTMLElement) listElements.set(kind, element)
  else listElements.delete(kind)
}

function setItemRef(id: string, element: Element | null) {
  if (element instanceof HTMLElement) itemElements.set(id, element)
  else itemElements.delete(id)
}

function synchronizeIndicator() {
  const activeKind: RouteGroupKind | null = rounds.some(item => item.id === props.activeId)
    ? 'round'
    : stages.some(item => item.id === props.activeId)
      ? 'stage'
      : null
  for (const kind of ['round', 'stage'] as const) {
    const state = indicators[kind]
    const list = listElements.get(kind)
    const item = itemElements.get(props.activeId)
    if (!list || !item || activeKind !== kind) {
      state.visible = false
      continue
    }
    const listRect = list.getBoundingClientRect()
    if (!listRect.width || !listRect.height) {
      state.visible = false
      continue
    }
    const itemRect = item.getBoundingClientRect()
    Object.assign(state, {
      left: itemRect.left - listRect.left,
      top: itemRect.top - listRect.top,
      width: itemRect.width,
      height: itemRect.height,
      visible: true,
    })
  }
}

function indicatorStyle(kind: RouteGroupKind) {
  const state = indicators[kind]
  return {
    opacity: state.visible ? 1 : 0,
    width: `${state.width}px`,
    height: `${state.height}px`,
    transform: `translate3d(${state.left}px, ${state.top}px, 0)`,
  }
}

watch(() => props.activeId, () => nextTick(synchronizeIndicator), { flush: 'post' })
onMounted(() => {
  resizeObserver = new ResizeObserver(synchronizeIndicator)
  listElements.forEach(element => resizeObserver?.observe(element))
  nextTick(synchronizeIndicator)
})
onBeforeUnmount(() => resizeObserver?.disconnect())
</script>

<template>
  <section id="teaching-route" class="teaching-route" aria-labelledby="teaching-route-title">
    <h2 id="teaching-route-title" class="teaching-route-title">四轮敏捷迭代教学路线</h2>
    <div
      v-for="group in groups"
      :key="group.kind"
      class="route-group"
      :class="`route-${group.kind}s`"
    >
      <div class="route-intro">
        <span class="route-count">{{ group.count }}</span>
        <div>
          <strong>{{ group.label }}</strong>
          <p>{{ group.note }}</p>
        </div>
      </div>
      <div class="route-list-shell">
      <span class="route-indicator" :style="indicatorStyle(group.kind)" aria-hidden="true" />
      <ol :ref="element => setListRef(group.kind, element as Element | null)" class="route-list" :aria-label="`${group.count} ${group.label}`">
        <li v-for="(item, index) in group.items" :key="item.id">
          <button
            :ref="element => setItemRef(item.id, element as Element | null)"
            :data-route-id="item.id"
            type="button"
            class="route-item"
            :class="{ 'is-active': activeId === item.id }"
            :aria-pressed="selectedId === item.id"
            @pointerenter="hover(item.id, $event)"
            @pointerleave="hover(null, $event)"
            @focus="focus(item.id, $event)"
            @blur="focusedId = null"
            @click="emit('select', item.id)"
          >
            <svg
              v-if="group.kind === 'round'"
              class="route-layer-icon"
              viewBox="0 0 56 42"
              width="56"
              height="42"
              aria-hidden="true"
            >
              <defs>
                <linearGradient :id="`route-glass-${item.id}`" x1="0" x2="1" y1="0" y2="1">
                  <stop stop-color="#121f36" />
                  <stop offset=".54" stop-color="#365579" />
                  <stop offset="1" stop-color="#8dbff9" />
                </linearGradient>
              </defs>
              <g
                v-for="layer in index + 1"
                :key="layer"
                :transform="`translate(0 ${14 - (layer - 1) * 4.65})`"
                :opacity="layer === index + 1 ? 1 : .34 + layer * .13"
              >
                <path
                  d="M28 4 51 15.5 28 27 5 15.5Z"
                  :fill="`url(#route-glass-${item.id})`"
                  stroke="#9fc9ff"
                  stroke-width="1.07"
                  stroke-linejoin="round"
                />
                <path d="M5 15.5 28 27 51 15.5" stroke="#c0dcff" stroke-opacity=".9" stroke-width=".78" fill="none" />
              </g>
            </svg>
            <HomeGlyph v-else class="route-stage-icon" :name="item.id" />
            <span>{{ item.title }}</span>
          </button>
        </li>
      </ol>
      </div>
    </div>
  </section>
</template>

<style scoped>
.teaching-route {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 43fr) minmax(0, 57fr);
  min-width: 0;
  padding: clamp(9px, 1.1vw, 18px) clamp(12px, 1.55vw, 28px);
  border: 1px solid rgb(151 194 252 / 35%);
  border-radius: 18px;
  background-color: #091426;
  background-image: linear-gradient(180deg, #152338 0%, #091322 30%, #081322 75%, #15263f 100%);
  box-shadow: inset 0 1px 0 rgb(197 226 255 / 17%), inset 0 -9px 25px rgb(118 173 248 / 13%), 0 12px 22px rgb(0 0 0 / 20%);
  color: #edf5ff;
  scroll-margin-block-start: 1rem;
}
.teaching-route-title {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
.route-group {
  display: grid;
  align-items: center;
  gap: clamp(9px, 1.2vw, 24px);
  grid-template-columns: max-content minmax(0, 1fr);
  min-width: 0;
}
.route-rounds {
  padding-inline-end: clamp(10px, 1.4vw, 25px);
}
.route-stages {
  padding-inline-start: clamp(10px, 1.4vw, 25px);
  border-inline-start: 1px solid rgb(137 177 229 / 36%);
}
.route-intro {
  display: flex;
  align-items: center;
  gap: clamp(7px, .85vw, 15px);
  white-space: nowrap;
}
.route-count {
  color: #c8dfff;
  font-size: clamp(2.65rem, 3.45vw, 4.35rem);
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  line-height: .94;
}
.route-intro strong {
  color: #f2f6ff;
  font-size: clamp(.875rem, 1.1vw, 1.225rem);
  font-weight: 650;
  letter-spacing: .045em;
}
.route-intro p {
  margin: .24rem 0 0;
  color: #acbed8;
  font-size: clamp(.64rem, .72vw, .79rem);
  line-height: 1.35;
}
.route-list-shell {
  position: relative;
  display: flex;
  min-width: 0;
  align-items: stretch;
}
.route-indicator {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 0;
  border: 1px solid rgb(175 214 255 / 26%);
  border-radius: 7px;
  background: linear-gradient(180deg, rgb(125 181 255 / 18%), rgb(82 137 211 / 10%));
  box-shadow: inset 0 1px 0 rgb(222 240 255 / 18%), 0 4px 12px rgb(38 91 164 / 12%);
  pointer-events: none;
  will-change: transform, width, height, opacity;
  transition:
    transform var(--if-motion-route) var(--if-ease-standard),
    width var(--if-motion-route) var(--if-ease-standard),
    height var(--if-motion-route) var(--if-ease-standard),
    opacity var(--if-motion-fast) var(--if-ease-standard);
}
.route-list {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  align-items: stretch;
  width: 100%;
  min-width: 0;
  margin: 0;
  padding: 0;
  list-style: none;
}
.route-rounds .route-list {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.route-list > li {
  position: relative;
  min-width: 0;
}
.route-rounds .route-list > li:not(:last-child)::after {
  position: absolute;
  top: 22px;
  right: -2px;
  width: 5px;
  height: 5px;
  border-top: 1px solid #9fb5d2;
  border-right: 1px solid #9fb5d2;
  transform: rotate(45deg);
  content: '';
  pointer-events: none;
}
.route-item {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-rows: 34px auto;
  justify-items: center;
  align-items: center;
  gap: 4px;
  width: 100%;
  min-height: 54px;
  padding: 2px 2px 5px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #d9e7f8;
  font: inherit;
  font-weight: 520;
  font-size: clamp(.69rem, .84vw, .92rem);
  line-height: 1.25;
  text-align: center;
  word-break: keep-all;
  white-space: nowrap;
  cursor: pointer;
  transition:
    color var(--if-motion-standard) var(--if-ease-standard),
    filter var(--if-motion-standard) var(--if-ease-standard),
    transform var(--if-motion-standard) var(--if-ease-standard);
}
.route-item.is-active,
.route-item:hover {
  color: #fff;
  filter: brightness(1.08);
  transform: translateY(-1px);
}
.route-item:focus-visible {
  position: relative;
  z-index: 1;
  outline: 2px solid #d8ecff;
  outline-offset: 1px;
  box-shadow: 0 0 0 4px #13243e;
}
.route-stage-icon {
  width: clamp(19px, 1.55vw, 28px);
  height: clamp(19px, 1.55vw, 28px);
}
.route-layer-icon {
  width: clamp(37px, 3.55vw, 58px);
  height: auto;
  margin-top: -4px;
  filter: drop-shadow(0 2px 3px rgb(99 170 255 / 33%));
  transition: filter 160ms ease;
}
.route-item.is-active .route-layer-icon {
  filter: drop-shadow(0 2px 5px rgb(141 202 255 / 67%));
}
@media (max-width: 1100px) {
  .teaching-route { grid-template-columns: 1fr; }
  .route-rounds { padding-inline-end: 0; padding-block-end: 7px; }
  .route-stages { padding-inline-start: 0; padding-block-start: 7px; border-inline-start: 0; border-block-start: 1px solid rgb(137 177 229 / 36%); }
  .route-group { grid-template-columns: minmax(153px, .2fr) minmax(0, 1fr); }
  .route-rounds .route-list { max-width: 500px; }
}
@media (min-width: 1101px) and (max-width: 1400px) {
  .route-stages .route-intro p { max-width: 9.5em; white-space: normal; }
}
@media (max-width: 720px) {
  .route-group { grid-template-columns: 1fr; gap: 4px; }
  .route-intro { gap: 9px; }
  .route-count { font-size: 2.05rem; }
  .route-intro p { font-size: .72rem; }
  .route-item { min-height: 52px; font-size: .75rem; }
  .route-list { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (prefers-reduced-motion: reduce) {
  .route-item, .route-layer-icon, .route-indicator { transition: none; }
  .route-item.is-active, .route-item:hover { transform: none; }
}
</style>
