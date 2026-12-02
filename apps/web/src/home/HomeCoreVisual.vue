<script setup lang="ts">
import { computed, ref } from 'vue'
import HomeGlyph from './HomeGlyph.vue'
import { buildHomeScene, sceneSize } from './homeScene'
import type { TeachingItem } from './teaching'

const props = defineProps<{
  rounds: readonly TeachingItem[]
  stages: readonly TeachingItem[]
  activeId: string
  selectedId?: string
}>()

const emit = defineEmits<{
  preview: [id: string | null]
  select: [id: string]
}>()

const roundNotes = ['从零到一，交付原型', '试用产品，听取反馈', '依据数据，判断改进', '观察运行，持续演进']
const pieces = computed(() => buildHomeScene(props.rounds, props.stages).map(piece => ({
  ...piece,
  glint: piece.kind === 'round' ? bevelGlint(piece) : null,
})))
const controls = computed(() => {
  const inPaintOrder = pieces.value.map((piece, depth) => ({ piece, depth }))
  return [
    ...inPaintOrder.filter(({ piece }) => piece.kind === 'round'),
    ...inPaintOrder.filter(({ piece }) => piece.kind === 'stage'),
  ]
})
const contactPieces = computed(() => pieces.value.filter(piece => piece.kind === 'round' && piece.index >= 2))
const focusedId = ref<string | null>(null)
const hoveredId = ref<string | null>(null)

type Piece = ReturnType<typeof buildHomeScene<TeachingItem>>[number]
type Point = Piece['label']

const svgPoints = (points: readonly Point[]) => points.map(point => point.join(',')).join(' ')
const percent = (value: number, total: number) => (100 * value / total).toFixed(3) + '%'

function contractionStyle(piece: Piece, isControl = false) {
  if (piece.kind !== 'stage') return undefined
  const factor = isControl ? 100 / sceneSize.width : 1
  const unit = isControl ? 'cqw' : 'px'
  const travel = 0.045 * factor
  return {
    '--stage-breath-x': `${(sceneSize.width / 2 - piece.label[0]) * travel}${unit}`,
    '--stage-breath-y': `${(278 - piece.label[1]) * travel}${unit}`,
  }
}

function controlStyle(piece: Piece, depth: number) {
  const { left, top, width, height } = piece.bounds
  const hit = piece.hit.map(([x, y]) => percent(x - left, width) + ' ' + percent(y - top, height))
  return {
    ...contractionStyle(piece, true),
    left: percent(left, sceneSize.width),
    top: percent(top, sceneSize.height),
    width: percent(width, sceneSize.width),
    height: percent(height, sceneSize.height),
    zIndex: depth,
    clipPath: 'polygon(' + hit.join(', ') + ')',
    '--model-label-x': percent(piece.label[0] - left, width),
    '--model-label-y': percent(piece.label[1] - top, height),
    '--model-label-angle': piece.labelAngle + 'deg',
  }
}

function mixPoint(from: Point, to: Point, fraction: number): Point {
  return [from[0] + (to[0] - from[0]) * fraction, from[1] + (to[1] - from[1]) * fraction]
}

function bevelGlint(piece: Piece) {
  const [back, right, near, left] = piece.faces.top
  const longSideFacesRight = piece.labelAngle < 0
  const start = mixPoint(back, longSideFacesRight ? right : left, .5)
  const end = mixPoint(longSideFacesRight ? left : right, near, .5)
  return mixPoint(start, end, [.78, .72, .69, .76][piece.index])
}

function floorReflection(piece: Piece) {
  const [left, corner, right] = piece.feet
  return [
    left, corner, right,
    [right[0] - 2, right[1] + 36],
    [corner[0], corner[1] + 37],
    [left[0] + 2, left[1] + 36],
  ] as const
}

function updateHover(event: PointerEvent, id: string | null) {
  if (event.pointerType === 'touch') return
  hoveredId.value = id
  emit('preview', id ?? focusedId.value)
}

function updateFocus(event: FocusEvent, id: string | null) {
  focusedId.value = (event.currentTarget as HTMLElement).matches(':focus-visible') ? id : null
  emit('preview', focusedId.value ?? hoveredId.value)
}
</script>

<template>
  <div class="home-model" role="group" aria-label="四轮与八阶段的立体教学模型" :data-previewing="Boolean(activeId)">
    <svg class="home-model__art" :viewBox="'0 0 ' + sceneSize.width + ' ' + sceneSize.height" aria-hidden="true">
      <defs>
        <linearGradient id="if-model-roof" x1="3%" y1="95%" x2="87%" y2="4%">
          <stop stop-color="#d5e8ff" stop-opacity=".59"/>
          <stop offset=".09" stop-color="#8fbbff" stop-opacity=".5"/>
          <stop offset=".31" stop-color="#3772c1" stop-opacity=".37"/>
          <stop offset=".61" stop-color="#0b1a31" stop-opacity=".59"/>
          <stop offset=".86" stop-color="#6296e7" stop-opacity=".5"/>
          <stop offset="1" stop-color="#c3dfff" stop-opacity=".63"/>
        </linearGradient>
        <linearGradient id="if-model-left" x1="16%" y1="0%" x2="66%" y2="100%">
          <stop stop-color="#8fb8f5" stop-opacity=".41"/>
          <stop offset=".24" stop-color="#1f3c67" stop-opacity=".22"/>
          <stop offset=".56" stop-color="#061124" stop-opacity=".56"/>
          <stop offset=".84" stop-color="#18334f" stop-opacity=".31"/>
          <stop offset="1" stop-color="#83afff" stop-opacity=".58"/>
        </linearGradient>
        <linearGradient id="if-model-right" x1="80%" y1="0%" x2="19%" y2="100%">
          <stop stop-color="#a8d3ff" stop-opacity=".59"/>
          <stop offset=".24" stop-color="#274467" stop-opacity=".22"/>
          <stop offset=".58" stop-color="#061021" stop-opacity=".53"/>
          <stop offset=".87" stop-color="#1a3458" stop-opacity=".31"/>
          <stop offset="1" stop-color="#8fb5ed" stop-opacity=".68"/>
        </linearGradient>
        <linearGradient id="if-model-prism" x1="0%" y1="0%" x2="100%" y2="75%">
          <stop stop-color="#b6d6ff" stop-opacity=".93"/>
          <stop offset=".18" stop-color="#6f9ad7" stop-opacity=".34"/>
          <stop offset=".40" stop-color="#5479bc" stop-opacity=".23"/>
          <stop offset=".53" stop-color="#bcd5f3" stop-opacity=".42"/>
          <stop offset=".57" stop-color="#daeaff" stop-opacity=".59"/>
          <stop offset=".66" stop-color="#759eda" stop-opacity=".14"/>
          <stop offset=".9" stop-color="#b6d6ff" stop-opacity=".30"/>
          <stop offset="1" stop-color="#f2f9ff" stop-opacity=".88"/>
        </linearGradient>
        <linearGradient id="if-model-edge" x1="0%" y1="0%" x2="100%" y2="85%">
          <stop stop-color="#c4e2ff" stop-opacity=".92"/>
          <stop offset=".23" stop-color="#6394de" stop-opacity=".53"/>
          <stop offset=".49" stop-color="#e8f6ff"/>
          <stop offset=".73" stop-color="#719bd8" stop-opacity=".56"/>
          <stop offset="1" stop-color="#d7ebff"/>
        </linearGradient>
        <linearGradient id="if-model-vertical" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop stop-color="#e7f3ff" stop-opacity=".96"/>
          <stop offset=".42" stop-color="#7ca9f5" stop-opacity=".36"/>
          <stop offset=".78" stop-color="#adcbf6" stop-opacity=".44"/>
          <stop offset="1" stop-color="#d6eaff" stop-opacity=".93"/>
        </linearGradient>
        <linearGradient id="if-model-spill" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop stop-color="#91bfff" stop-opacity=".81"/>
          <stop offset=".22" stop-color="#547fc2" stop-opacity=".37"/>
          <stop offset="1" stop-color="#3862a4" stop-opacity="0"/>
        </linearGradient>
        <linearGradient id="if-model-diagonal" x1="0%" y1="65%" x2="100%" y2="0%">
          <stop stop-color="#28528a" stop-opacity="0"/>
          <stop offset=".47" stop-color="#83b5ff" stop-opacity=".26"/>
          <stop offset="1" stop-color="#28528a" stop-opacity="0"/>
        </linearGradient>
        <radialGradient id="if-model-ambient">
          <stop stop-color="#133a70" stop-opacity=".68"/>
          <stop offset=".54" stop-color="#0d2140" stop-opacity=".57"/>
          <stop offset="1" stop-color="#0d2242" stop-opacity="0"/>
        </radialGradient>
        <radialGradient id="if-model-focus">
          <stop stop-color="#ffffff" stop-opacity=".98"/>
          <stop offset=".13" stop-color="#e6f6ff" stop-opacity=".86"/>
          <stop offset=".35" stop-color="#a3c9fa" stop-opacity=".31"/>
          <stop offset=".63" stop-color="#5b92dc" stop-opacity=".12"/>
          <stop offset="1" stop-color="#3071bf" stop-opacity="0"/>
        </radialGradient>
        <radialGradient id="if-model-grazing">
          <stop stop-color="#ffffff"/>
          <stop offset=".20" stop-color="#f4faff" stop-opacity=".96"/>
          <stop offset=".43" stop-color="#b4d7ff" stop-opacity=".67"/>
          <stop offset=".72" stop-color="#6a9ef2" stop-opacity=".21"/>
          <stop offset="1" stop-color="#3f83e7" stop-opacity="0"/>
        </radialGradient>
        <clipPath v-for="piece in pieces" :key="piece.item.id" :id="'if-model-polish-' + piece.item.id">
          <polygon :points="svgPoints(piece.faces.top)"/>
        </clipPath>
        <filter id="if-model-scatter" x="-22%" y="-120%" width="144%" height="340%">
          <feGaussianBlur stdDeviation="8"/>
        </filter>
        <filter id="if-model-bevel" x="-13%" y="-30%" width="126%" height="160%">
          <feGaussianBlur stdDeviation="2.5"/>
        </filter>
      </defs>

      <ellipse cx="360" cy="437" rx="348" ry="160" fill="url(#if-model-ambient)"/>
      <ellipse cx="356" cy="346" rx="310" ry="235" fill="url(#if-model-ambient)" opacity=".45"/>
      <path d="M15 471 265 331M102 519 392 356M302 612 611 447M705 463 555 385M632 542 433 438"
        stroke="url(#if-model-diagonal)" stroke-width="1" fill="none"/>
      <g fill="url(#if-model-spill)" opacity=".82" filter="url(#if-model-scatter)">
        <ellipse v-for="piece in contactPieces" :key="piece.item.id"
          :cx="piece.label[0]" :cy="piece.label[1] + 91" rx="112" ry="20"
          :transform="'rotate(' + piece.labelAngle + ' ' + piece.label[0] + ' ' + (piece.label[1] + 91) + ')'"/>
      </g>

      <template v-for="(piece, layer) in pieces" :key="piece.item.id">
        <g v-if="layer === 7" class="home-model__light">
          <ellipse cx="360" cy="278" rx="108" ry="91" fill="url(#if-model-focus)"/>
          <ellipse cx="360" cy="278" rx="68" ry="49" fill="url(#if-model-focus)"/>
          <ellipse cx="360" cy="278" rx="39" ry="15" fill="url(#if-model-grazing)" transform="rotate(26 360 278)"/>
          <ellipse cx="360" cy="278" rx="39" ry="14" fill="url(#if-model-grazing)" transform="rotate(-26 360 278)"/>
          <ellipse cx="360" cy="278" rx="19" ry="16" fill="url(#if-model-grazing)"/>
          <path d="M360 207V349M290 278H430M318 249l84 58m-84 0 84-58"
            fill="none" stroke="url(#if-model-diagonal)" stroke-width="1.35"/>
        </g>

        <g
          class="home-model__piece"
          :data-model-kind="piece.kind"
          :style="contractionStyle(piece)"
          :class="{
            'home-model__piece--active': activeId === piece.item.id,
            'home-model__piece--focused': focusedId === piece.item.id,
          }"
        >
          <g v-if="piece.kind === 'round' && piece.index >= 2">
            <polygon :points="svgPoints(floorReflection(piece))" fill="url(#if-model-spill)" opacity=".53"
              filter="url(#if-model-bevel)"/>
            <g v-for="(foot, index) in piece.feet" :key="index">
              <polygon :points="foot[0] - 4 + ',' + foot[1] + ' ' + (foot[0] + 4) + ',' + foot[1] + ' ' +
                (foot[0] + 1) + ',' + (foot[1] + 30) + ' ' + (foot[0] - 2) + ',' + (foot[1] + 30)"
                fill="url(#if-model-spill)" opacity=".58" filter="url(#if-model-bevel)"/>
              <ellipse :cx="foot[0]" :cy="foot[1] + 11" rx="21" ry="27" fill="url(#if-model-focus)" opacity=".72"/>
              <ellipse :cx="foot[0]" :cy="foot[1]" rx="15" ry="9" fill="url(#if-model-grazing)" opacity=".94"/>
            </g>
          </g>

          <polygon :points="svgPoints(piece.faces.left)" fill="url(#if-model-left)"/>
          <polygon :points="svgPoints(piece.faces.right)" fill="url(#if-model-right)"/>
          <polygon :points="svgPoints(piece.faces.top)" fill="url(#if-model-roof)"/>
          <polygon :points="svgPoints(piece.faces.top)" fill="url(#if-model-prism)" opacity=".35"/>
          <g fill="none" stroke-linejoin="round">
            <polygon :points="svgPoints(piece.hit)" stroke="#9dbff0" stroke-opacity=".56" stroke-width=".9"/>
            <polyline :points="svgPoints(piece.edges.top)" stroke="url(#if-model-edge)" stroke-width="3.4"
              opacity=".53" filter="url(#if-model-bevel)"/>
            <polyline :points="svgPoints(piece.edges.lower)" stroke="url(#if-model-edge)" stroke-width="4"
              opacity=".36" filter="url(#if-model-bevel)"/>
            <polygon :points="svgPoints(piece.faces.top)" stroke="url(#if-model-edge)" stroke-width="1.06"/>
            <polyline :points="svgPoints(piece.edges.lower)" stroke="url(#if-model-edge)" stroke-width="1.12"/>
            <polyline :points="svgPoints(piece.edges.corner)" stroke="url(#if-model-vertical)" stroke-width="1.24"/>
            <polygon class="home-model__focus" :points="svgPoints(piece.hit)" stroke="#edf8ff" stroke-width="2.15"/>
          </g>
          <g v-if="piece.glint">
            <ellipse :cx="piece.glint[0]" :cy="piece.glint[1]" rx="61" ry="22" opacity=".67"
              fill="url(#if-model-focus)"
              :transform="'rotate(' + piece.labelAngle + ' ' + piece.glint.join(' ') + ')'"/>
            <g :clip-path="'url(#if-model-polish-' + piece.item.id + ')'">
              <ellipse :cx="piece.glint[0]" :cy="piece.glint[1]" rx="51" ry="13"
                fill="url(#if-model-grazing)"
                :transform="'rotate(' + piece.labelAngle + ' ' + piece.glint.join(' ') + ')'"/>
              <ellipse :cx="piece.glint[0]" :cy="piece.glint[1]" rx="31" ry="4"
                fill="url(#if-model-grazing)"
                :transform="'rotate(' + piece.labelAngle + ' ' + piece.glint.join(' ') + ')'"/>
            </g>
          </g>
          <ellipse v-else :cx="piece.edges.corner[0][0]" :cy="piece.edges.corner[0][1]" rx="9" ry="7"
            fill="url(#if-model-grazing)" opacity=".79"/>
        </g>
      </template>
    </svg>

    <button
      v-for="{ piece, depth } in controls"
      :key="piece.item.id"
      class="home-model__hit"
      :class="{ 'home-model__hit--active': activeId === piece.item.id }"
      type="button"
      :aria-label="piece.item.title"
      aria-controls="home-model-description"
      :aria-pressed="selectedId === piece.item.id"
      :data-model-id="piece.item.id"
      :data-model-kind="piece.kind"
      :style="controlStyle(piece, depth)"
      @pointerenter="updateHover($event, piece.item.id)"
      @pointerleave="updateHover($event, null)"
      @focus="updateFocus($event, piece.item.id)"
      @blur="updateFocus($event, null)"
      @click="emit('select', piece.item.id)"
    >
      <span v-if="piece.kind === 'round'" class="home-model__label" aria-hidden="true">
        <span><span class="home-model__number">0{{ piece.index + 1 }}</span> {{ piece.item.title }}</span>
        <span class="home-model__note">{{ roundNotes[piece.index] }}</span>
      </span>
      <HomeGlyph v-else :name="piece.item.id" class="home-model__glyph" />
    </button>
  </div>
</template>

<style scoped>
.home-model {
  position: relative;
  width: 100%;
  aspect-ratio: 720 / 620;
  isolation: isolate;
  container-type: inline-size;
}

.home-model__art {
  display: block;
  width: 100%;
  height: 100%;
  pointer-events: none;
  overflow: visible;
}

.home-model__piece, .home-model__hit {
  transition:
    opacity var(--if-motion-standard) var(--if-ease-standard),
    filter var(--if-motion-standard) var(--if-ease-standard),
    transform var(--if-motion-standard) var(--if-ease-standard);
}

.home-model__piece {
  transform-box: fill-box;
  transform-origin: center;
}

.home-model__focus {
  opacity: 0;
  transition: opacity var(--if-motion-standard) var(--if-ease-standard);
}
.home-model__piece--focused .home-model__focus { opacity: 1; }

.home-model[data-previewing="true"] .home-model__piece:not(.home-model__piece--active, .home-model__piece--focused) {
  opacity: .61;
}

.home-model[data-previewing="true"] .home-model__hit:not(.home-model__hit--active, :focus-visible) {
  opacity: .68;
}

.home-model__piece--active, .home-model__piece--focused {
  filter: drop-shadow(0 0 6px rgba(133, 191, 255, .58)) brightness(1.16);
  transform: translateY(-3px);
}

.home-model__hit--active {
  transform: translateY(-3px);
}

.home-model__hit {
  position: absolute;
  display: block;
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: 0;
  text-align: left;
  cursor: pointer;
  color: #f5f9ff;
  background: transparent;
  touch-action: manipulation;
  appearance: none;
}

.home-model__label, .home-model__glyph {
  position: absolute;
  left: var(--model-label-x);
  top: var(--model-label-y);
  transform: translate(-50%, -50%) skewY(var(--model-label-angle));
  pointer-events: none;
}

.home-model__label {
  display: grid;
  justify-items: start;
  gap: .15em;
  width: max-content;
  font-size: clamp(10px, 3.03cqw, 25px);
  font-weight: 660;
  line-height: 1.23;
  white-space: nowrap;
  text-shadow: 0 1px 4px #050c18, 0 0 12px #4f81c2;
}

.home-model__number {
  margin-right: .34em;
  color: #c5dcff;
  font-size: 1.22em;
  font-weight: 400;
  font-variant-numeric: tabular-nums;
}

.home-model__note {
  color: #d5e5fa;
  font-size: .63em;
  font-weight: 480;
  letter-spacing: .03em;
}

.home-model__glyph {
  display: block;
  width: clamp(13px, 5.05cqw, 39px);
  height: clamp(13px, 5.05cqw, 39px);
  color: #f6faff;
  filter: drop-shadow(0 0 4px #7daafa);
  transition: filter var(--if-motion-standard) var(--if-ease-standard), opacity var(--if-motion-standard) var(--if-ease-standard);
}

.home-model__hit--active .home-model__glyph {
  filter: drop-shadow(0 0 6px #95c2ff) brightness(1.16);
}

@container (max-width: 430px) {
  .home-model__note { display: none; }
}

@media (prefers-reduced-motion: reduce) {
  .home-model__piece, .home-model__hit { transition: none; }
  .home-model__piece--active, .home-model__piece--focused,
  .home-model__hit--active { transform: none; }
}
</style>
