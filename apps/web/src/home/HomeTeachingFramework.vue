<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { requiredIterations, propertyIterationGoals } from '../agile'
import { stages } from './teaching'

const evidenceSteps = [
  { title: '读懂业务问题', evidence: '访谈、工单与运行记录', stages: ['project-context', 'problem-evidence'] },
  { title: '把判断写成约定', evidence: '需求范围与验收条件', stages: ['specification', 'engineering-intent'] },
  { title: '进入原型与实现', evidence: '原型反馈、提交与差异', stages: ['specification', 'software-change'] },
  { title: '通过验证形成证据', evidence: '测试结果与复验记录', stages: ['verification'] },
  { title: '依据结果决定下一步', evidence: '运行观察与复盘结论', stages: ['runtime-outcome', 'next-change'] },
  { title: '进入下一轮迭代', evidence: '继承版本、证据与问题', stages: ['next-change', 'project-context'] },
]

const module = ref<HTMLElement>()
const revealed = ref(false)
const selectedStep = ref<number | null>(null)
const hoveredStep = ref<number | null>(null)
const focusedStep = ref<number | null>(null)
const activeStep = computed(() => hoveredStep.value ?? focusedStep.value ?? selectedStep.value)
const activeStages = computed(() => activeStep.value === null ? [] : evidenceSteps[activeStep.value].stages)
const selectedRound = ref(1)
const hoveredRound = ref<number | null>(null)
const focusedRound = ref<number | null>(null)
const activeRound = computed(() => hoveredRound.value ?? focusedRound.value ?? selectedRound.value)
let observer: IntersectionObserver | undefined

onMounted(() => {
  if (!module.value || !('IntersectionObserver' in window)) return
  observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return
    revealed.value = true
    observer?.disconnect()
  }, { threshold: 0.12 })
  observer.observe(module.value)
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <section id="project-philosophy" ref="module" class="framework" :class="{ 'is-revealed': revealed }"
    aria-labelledby="evidence-title">
    <div class="framework-heading">
      <h2 id="evidence-title">从真实问题出发，<br class="framework-heading-break">留下每一步的<span>工程证据</span></h2>
      <p>同一个项目经历四轮演进，每轮走完八个工程阶段。需求、实现和验证彼此对应，复盘结果成为下一轮的起点。</p>
    </div>

    <ol class="framework-evidence" aria-label="证据闭环" @mouseleave="hoveredStep = null">
      <li v-for="(step, index) in evidenceSteps" :key="step.title" :class="{
        'is-active': activeStep === index,
        'is-connected': activeStep !== null && (Math.abs(activeStep - index) === 1 ||
          (activeStep === 0 && index === evidenceSteps.length - 1) ||
          (activeStep === evidenceSteps.length - 1 && index === 0)),
        'is-muted': activeStep !== null && Math.abs(activeStep - index) > 1
      }">
        <button type="button" :aria-pressed="selectedStep === index" aria-controls="framework-stages"
          @mouseenter="hoveredStep = index" @focus="focusedStep = index" @blur="focusedStep = null"
          @click="selectedStep = selectedStep === index ? null : index">
          <span class="framework-node" aria-hidden="true"></span>
          <strong>{{ step.title }}</strong>
          <span class="framework-evidence-label">{{ step.evidence }}</span>
        </button>
      </li>
    </ol>
    <div class="framework-return" :class="{ 'is-connected': activeStep === 0 || activeStep === evidenceSteps.length - 1 }">
      <span>↶ 复盘结果回到下一轮</span>
    </div>

    <section id="teaching-framework" class="framework-map" aria-labelledby="framework-title">
      <div class="framework-map-heading">
        <h3 id="framework-title">教学框架</h3>
        <p>四轮演进沿用同一套八阶段流程。查看任意一轮，了解它在同一项目里要推进什么。</p>
      </div>
      <ol class="framework-rounds" aria-label="四轮演进" @mouseleave="hoveredRound = null">
        <li v-for="round in requiredIterations" :key="round.number">
          <button type="button" :class="{ 'is-active': activeRound === round.number }"
            :aria-pressed="selectedRound === round.number" aria-controls="framework-stages"
            @mouseenter="hoveredRound = round.number" @focus="focusedRound = round.number" @blur="focusedRound = null"
            @click="selectedRound = round.number">
            <span>第 {{ round.number }} 轮</span>
            <strong>{{ round.title }}</strong>
          </button>
        </li>
      </ol>

      <div id="framework-stages" class="framework-loop">
        <div class="framework-loop-heading">
          <h4>第 {{ activeRound }} 轮 · 八阶段实践</h4>
          <p>{{ propertyIterationGoals[activeRound - 1] }}</p>
        </div>
        <ol class="framework-stage-list" aria-label="八个工程阶段">
          <li v-for="(stage, index) in stages" :key="stage.id" :class="{ 'is-linked': activeStages.includes(stage.id) }">
            <span aria-hidden="true">{{ String(index + 1).padStart(2, '0') }}</span>
            <div><strong>{{ stage.title }}</strong><p>{{ stage.output }}</p></div>
          </li>
        </ol>
      </div>
    </section>

    <div class="framework-handoff">
      <div>
        <h3>轮末怎么交接</h3>
        <p>青禾物业第一轮留下可运行的报修原型和验收记录。第二轮沿用该版本试用，带着访谈发现再走一遍八阶段。</p>
      </div>
      <a href="#practice-case" class="if-home-cta">查看物业实践案例 <span aria-hidden="true">→</span></a>
    </div>
  </section>
</template>

<style scoped>
.framework {
  --flow-line: #4d769f;
  --flow-active: #c0e5ff;
  position: relative;
  overflow: clip;
  scroll-margin-block-start: 16px;
  padding: clamp(20px, 4vw, 56px);
  border: 1px solid #2a4563;
  border-radius: var(--if-radius-lg);
  background: radial-gradient(ellipse at 48% 4%, #183655 0%, transparent 62%), #091829;
  box-shadow: inset 0 1px rgb(202 230 255 / 12%), 0 20px 50px #040c18;
}
.framework-heading h2 { margin: 0; font-size: clamp(1.75rem, 3.7vw, 3.45rem); line-height: 1.18; letter-spacing: -.035em; }
.framework-heading h2 span { color: var(--flow-active); }
.framework-heading p { max-width: 65ch; margin: 14px 0 0; line-height: 1.7; }
.framework-evidence {
  display: grid; grid-template-columns: repeat(6,minmax(0,1fr)); gap: 0;
  list-style: none; margin: clamp(28px, 5vw, 54px) 0 0; padding: 0;
}
.framework-evidence li { position: relative; min-width: 0; }
.framework-evidence li:not(:last-child)::after {
  content: ''; position: absolute; z-index: 0; top: 17px; left: 50%; width: 100%; height: 1px;
  background: var(--flow-line); opacity: .64; transition: background-color 220ms, opacity 220ms;
}
.framework-evidence li.is-active::after,.framework-evidence li:has(+ .is-active)::after { background: var(--flow-active); opacity: .9; }
.framework-evidence button {
  position: relative; z-index: 1; display: grid; justify-items: center; align-content: start;
  gap: 8px; width: 100%; min-width: 0; height: 100%; padding: 10px 8px;
  border: 0; border-radius: var(--if-radius-sm); color: var(--if-brand-silver); background: transparent;
  font: inherit; text-align: center; cursor: pointer; transition: background-color 220ms;
}
.framework-evidence button:hover,.framework-evidence button:focus-visible,.framework-evidence button[aria-pressed="true"] {
  background: rgb(131 191 246 / 8%);
}
.framework-node {
  width: 15px; height: 15px; border: 1px solid #9bc9f5; border-radius: 50%;
  background: #1c3854; box-shadow: 0 0 0 5px #101f33, 0 0 17px #7bc6ff75;
  transition: transform 220ms, background-color 220ms, box-shadow 220ms;
}
.is-connected .framework-node { background: #6f9bc3; }
.is-active .framework-node {
  background: var(--flow-active); transform: translateY(-2px);
  box-shadow: 0 0 0 5px #1f3c57, 0 0 20px #9aceffb0;
}
.is-muted:not(.is-connected) .framework-node { box-shadow: 0 0 0 5px #101f33; }
.is-muted:not(.is-connected) button :is(strong,.framework-evidence-label) { opacity: .82; }
.framework-evidence button :is(strong,.framework-evidence-label) { transition: opacity 220ms; }
.framework-evidence strong { line-height: 1.5; }
.framework-evidence-label { font-size: var(--if-font-size-sm); line-height: 1.5; }
.framework-return {
  display: flex; align-items: center; justify-content: center; gap: 12px;
  margin: 10px 7% 0; color: var(--flow-active); font-size: var(--if-font-size-sm);
}
.framework-return::before,.framework-return::after { content: ''; flex: 1; height: 12px; border-bottom: 1px solid #4d769f88; }
.framework-return::before { border-left: 1px solid #4d769f88; border-radius: 0 0 0 9px; }
.framework-return::after { border-right: 1px solid #4d769f88; border-radius: 0 0 9px 0; }
.framework-return.is-connected::before,.framework-return.is-connected::after { border-color: var(--flow-active); }

.framework-map {
  scroll-margin-block-start: 16px; margin-top: clamp(22px,4vw,42px); padding: clamp(12px,2.7vw,32px);
  border: 1px solid #32536f; border-radius: var(--if-radius-md); background: rgb(9 27 44 / 72%);
}
.framework-map-heading h3,.framework-handoff h3,.framework-loop-heading h4 { margin: 0; }
.framework-map-heading p,.framework-handoff p,.framework-loop-heading p { margin: 6px 0 0; line-height: 1.6; }
.framework-rounds,.framework-stage-list {
  display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 8px;
  list-style: none; padding: 0; margin: 14px 0 0;
}
.framework-rounds li { position: relative; min-width: 0; }
.framework-rounds button {
  display: grid; width: 100%; height: 100%; gap: 4px; padding: 10px;
  border: 1px solid #365674; border-radius: var(--if-radius-sm);
  background: #102337; color: var(--if-brand-silver); font: inherit; text-align: left; cursor: pointer;
  transition: background-color 220ms, border-color 220ms;
}
.framework-rounds button > span,.framework-stage-list li > span { font-size: var(--if-font-size-xs); color: #9bc9f5; }
.framework-rounds button.is-active { border-color: #80aed8; background: #203e5b; }
.framework-rounds button.is-active::after {
  content: ''; position: absolute; left: 50%; bottom: -13px; width: 1px; height: 12px; background: #80aed8;
}
.framework-loop { margin-top: 12px; padding: 14px; border: 1px solid #3e6386; border-radius: var(--if-radius-sm); background: #0b1d30; }
.framework-loop-heading h4 { color: #d7ebff; }
.framework-stage-list { gap: 1px; overflow: hidden; border-radius: var(--if-radius-sm); background: #31506e; }
.framework-stage-list li {
  display: grid; grid-template-columns: auto minmax(0,1fr); align-items: baseline; gap: 6px;
  min-width: 0; padding: 9px; background: #11273e; transition: background-color 220ms;
}
.framework-stage-list li.is-linked { background: #264b6c; }
.framework-stage-list p { margin: 4px 0 0; line-height: 1.45; font-size: var(--if-font-size-sm); }
@media (min-width: 1180px) {
  .framework-stage-list { grid-template-columns: repeat(8,minmax(0,1fr)); }
  .framework-stage-list li { grid-template-columns: minmax(0,1fr); }
}
.framework-handoff { display: flex; flex-wrap: wrap; gap: 12px 24px; align-items: center; justify-content: space-between; margin-top: 22px; }
.framework-handoff p { max-width: 67ch; }
.framework-handoff .if-home-cta { flex-shrink: 0; }
.framework button:focus-visible { outline: 2px solid var(--flow-active); outline-offset: 3px; }

@media (prefers-reduced-motion: no-preference) {
  .is-revealed .framework-evidence { animation: evidence-rise 540ms var(--if-ease-standard) both; }
  .is-revealed .framework-evidence li:not(:last-child)::after { animation: evidence-light 680ms var(--if-ease-standard); }
}
@keyframes evidence-rise { from { opacity: .7; transform: translateY(9px); } to { opacity: 1; transform: none; } }
@keyframes evidence-light { from { opacity: .12; } }
@media (max-width: 860px) {
  .framework-evidence { grid-template-columns: minmax(0,1fr); }
  .framework-evidence button { grid-template-columns: 15px minmax(0,1fr); column-gap: 13px; justify-items: start; text-align: left; }
  .framework-node { grid-row: span 2; }
  .framework-evidence li:not(:last-child)::after { left: 15px; top: 17px; width: 1px; height: 100%; }
  .framework-return { margin-inline: 0; }
  .framework-stage-list,.framework-rounds { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .framework-rounds button.is-active::after { display: none; }
}
@media (max-width: 420px) {
  .framework-heading-break { display: none; }
  .framework-stage-list li { grid-template-columns: minmax(0,1fr); }
}
</style>
