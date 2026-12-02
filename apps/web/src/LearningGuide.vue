<script setup lang="ts">
import { computed, ref } from 'vue'
import { requiredIterations } from './agile'
import { stages } from './journey'
import { stageGuidance } from './presentation'

const open = defineModel<boolean>({ default: false })
const sections = [
  { id: 'overview', title: '认识 IntentFlow', kicker: '产品为什么存在' },
  { id: 'rounds', title: '四轮教学演进', kicker: '同一个软件如何持续成长' },
  { id: 'stages', title: '八阶段工程流程', kicker: '每一轮如何完成闭环' },
  { id: 'practice', title: '第一次完整实践', kicker: '从入口到成果' },
  { id: 'evidence', title: '意图与工程证据', kicker: '判断从哪里来' },
  { id: 'verification', title: '工程验证机制', kicker: '怎样确认结果有效' },
  { id: 'ai', title: 'AI 与人工确认', kicker: '谁做最终判断' },
  { id: 'faq', title: '常见问题', kicker: '遇到问题先看这里' },
] as const

const activeId = ref<(typeof sections)[number]['id']>('overview')
const activeIndex = computed(() => sections.findIndex(section => section.id === activeId.value))
const activeSection = computed(() => sections[activeIndex.value])
const stageEntries = Object.entries(stages)

function goTo(id: (typeof sections)[number]['id']) {
  activeId.value = id
}

function move(offset: number) {
  const index = Math.min(sections.length - 1, Math.max(0, activeIndex.value + offset))
  activeId.value = sections[index].id
}
</script>

<template>
  <el-drawer v-model="open" class="learning-guide-drawer" title="软件工程学习与操作指南" :with-header="false" size="920px">
    <div class="guide-layout">
      <h1 class="guide-accessible-title">软件工程学习与操作指南</h1>
      <nav class="guide-nav" aria-label="学习指南章节">
        <div class="guide-brand">
          <div>
            <span>INTENTFLOW GUIDE</span>
            <strong>学习与操作指南</strong>
          </div>
          <button type="button" aria-label="关闭学习指南" @click="open = false">×</button>
        </div>
        <label class="guide-chapter-picker">
          <span>选择章节</span>
          <select v-model="activeId">
            <option v-for="section in sections" :key="section.id" :value="section.id">{{ section.title }}</option>
          </select>
        </label>
        <button
          v-for="(section, index) in sections"
          :key="section.id"
          type="button"
          :class="{ active: activeId === section.id }"
          :aria-current="activeId === section.id ? 'page' : undefined"
          @click="goTo(section.id)"
        >
          <span>{{ String(index + 1).padStart(2, '0') }}</span>
          <span><b>{{ section.title }}</b><small>{{ section.kicker }}</small></span>
        </button>
      </nav>

      <article class="guide-article">
        <header>
          <span>{{ activeSection.kicker }}</span>
          <h2>{{ activeSection.title }}</h2>
        </header>

        <section v-if="activeId === 'overview'" class="guide-section">
          <p class="guide-lead">IntentFlow 不是单纯的课程目录，也不是普通项目管理工具。它把真实业务问题、工程证据、代码修改、验证结果和运行观察放进同一条学习链路。</p>
          <div class="guide-principles">
            <article><b>从问题出发</b><p>先理解用户与业务，再决定要改什么。</p></article>
            <article><b>用证据判断</b><p>结论必须能追溯到材料、代码、测试或运行记录。</p></article>
            <article><b>让人做决定</b><p>AI 可以生成候选，最终确认仍由学习者完成。</p></article>
          </div>
          <div class="guide-callout">软件工程与单纯编程的区别，在于持续判断“问题是否真的被解决”，而不只是写出能运行的代码。</div>
        </section>

        <section v-else-if="activeId === 'rounds'" class="guide-section">
          <p class="guide-lead">四轮代表同一个软件在不同业务环境中的连续演进。教学路线用于说明学习节奏，不代表项目已经自动完成。</p>
          <ol class="guide-round-list">
            <li v-for="round in requiredIterations" :key="round.number">
              <span>0{{ round.number }}</span>
              <div><b>{{ round.title }}</b><p>{{ round.goal }}</p></div>
            </li>
          </ol>
        </section>

        <section v-else-if="activeId === 'stages'" class="guide-section">
          <p class="guide-lead">每一轮都经过同一套八阶段流程。阶段名称与工作台实际流程一致。</p>
          <ol class="guide-stage-list">
            <li v-for="([id, title], index) in stageEntries" :key="id">
              <span>{{ String(index + 1).padStart(2, '0') }}</span>
              <div><b>{{ title }}</b><p>{{ stageGuidance[id]?.done }}</p></div>
            </li>
          </ol>
        </section>

        <section v-else-if="activeId === 'practice'" class="guide-section">
          <p class="guide-lead">第一次使用时，建议先用完整案例理解流程，再创建自己的项目。</p>
          <ol class="guide-steps">
            <li><b>选择一个入口</b><span>体验物业管理案例，或创建自己的项目。</span></li>
            <li><b>阅读当前材料</b><span>先核对资料来源、范围和完成条件。</span></li>
            <li><b>完成阶段任务</b><span>在工作台填写、设计、改代码或记录证据。</span></li>
            <li><b>确认正式结果</b><span>检查后确认，系统才会解锁下一阶段。</span></li>
            <li><b>查看工程记录</b><span>在“查看全过程追溯”中核对来源和版本。</span></li>
          </ol>
        </section>

        <section v-else-if="activeId === 'evidence'" class="guide-section">
          <p class="guide-lead">证据不是观点本身，而是支持判断的原始材料或运行结果。</p>
          <div class="guide-principles">
            <article><b>原始材料</b><p>访谈、工单、业务数据、日志和现场观察。</p></article>
            <article><b>正式结论</b><p>经过人工确认的问题、需求和工程约束。</p></article>
            <article><b>版本关联</b><p>代码提交、测试结果和运行记录必须对应当前版本。</p></article>
          </div>
          <div class="guide-callout">没有证据支持的内容可以保留为草稿，但不能被当作已确认成果。</div>
        </section>

        <section v-else-if="activeId === 'verification'" class="guide-section">
          <p class="guide-lead">验证会同时检查需求范围、保护行为和真实运行结果。测试通过不等于用户问题已经解决。</p>
          <div v-for="([id, title], index) in stageEntries.slice(4, 7)" :key="id" class="guide-flow-row">
            <span>{{ index + 5 }}</span><div><b>{{ title }}</b><p>{{ stageGuidance[id]?.done }}</p></div>
          </div>
          <div class="guide-callout">任何失败、缺失证据或版本不一致都应被视为未完成，不能伪造成通过。</div>
        </section>

        <section v-else-if="activeId === 'ai'" class="guide-section">
          <p class="guide-lead">智能辅助只在项目明确配置后使用。AI 生成候选内容，使用者负责核对、修改与确认。</p>
          <ol class="guide-steps">
            <li><b>读取真实上下文</b><span>系统只使用当前项目材料和已有工程记录。</span></li>
            <li><b>生成候选内容</b><span>候选不会自动成为正式结论。</span></li>
            <li><b>人工核对修改</b><span>检查事实、范围和完成条件，必要时补充证据。</span></li>
            <li><b>明确确认</b><span>只有确认后才进入下一步，并保留确认记录。</span></li>
          </ol>
        </section>

        <section v-else class="guide-section">
          <p class="guide-lead">遇到问题时，先区分是资料缺失、阶段未解锁、接口错误还是验证失败。</p>
          <details><summary>为什么不能进入下一阶段？</summary><p>通常需要先完成当前阶段，补齐必需材料，或确认前序正式成果。</p></details>
          <details><summary>为什么测试通过但结果仍不可信？</summary><p>测试只覆盖既定约束。仍需核对运行证据、当前版本和真实使用效果。</p></details>
          <details><summary>为什么旧预览不能继续应用？</summary><p>材料、规则或版本已经变化时，旧预览不再对应当前上下文，需要重新读取后再判断。</p></details>
          <details><summary>返回首页会丢失项目吗？</summary><p>不会。返回首页只改变视图状态，已有项目保存在工作台数据中。</p></details>
        </section>

        <footer class="guide-footer">
          <button type="button" :disabled="activeIndex === 0" @click="move(-1)">上一节</button>
          <span>{{ activeIndex + 1 }} / {{ sections.length }}</span>
          <button type="button" :disabled="activeIndex === sections.length - 1" @click="move(1)">下一节</button>
        </footer>
      </article>
    </div>
  </el-drawer>
</template>

<style scoped>
.learning-guide-drawer {color-scheme:dark}
.guide-accessible-title{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.guide-layout{display:grid;height:100%;grid-template-columns:280px minmax(0,1fr);grid-template-rows:minmax(0,1fr);color:#eaf3ff;background:linear-gradient(145deg,#071426,#0b1d35)}
.guide-nav{display:flex;min-height:0;flex-direction:column;gap:5px;padding:22px 16px;border-right:1px solid #223850;background:rgb(4 15 29 / 72%);overflow-y:auto}
.guide-chapter-picker{display:none}
.guide-brand{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;padding:8px 8px 20px;margin-bottom:8px;border-bottom:1px solid rgb(168 206 255 / 14%)}
.guide-brand span{display:block;color:#87a4c2;font-size:.62rem;letter-spacing:.16em}.guide-brand strong{display:block;margin-top:5px;color:#f2f7ff;font-size:1.05rem}
.guide-brand button{width:34px;height:34px;border:1px solid rgb(168 206 255 / 20%);border-radius:9px;background:rgb(255 255 255 / 4%);color:#dcecff;font-size:1.3rem;cursor:pointer}
.guide-nav>button{display:grid;grid-template-columns:26px minmax(0,1fr);align-items:start;gap:8px;padding:11px 9px;border:1px solid transparent;border-radius:10px;background:transparent;color:#a8bdd4;font:inherit;text-align:left;cursor:pointer;transition:background-color 220ms cubic-bezier(.2,.8,.2,1),border-color 220ms cubic-bezier(.2,.8,.2,1),color 220ms cubic-bezier(.2,.8,.2,1)}
.guide-nav>button>span:first-child{padding-top:2px;color:#7893af;font-size:.63rem;font-variant-numeric:tabular-nums}
.guide-nav>button b,.guide-nav>button small{display:block}.guide-nav>button b{color:inherit;font-size:.84rem}.guide-nav>button small{margin-top:3px;color:#7893af;font-size:.66rem;line-height:1.4}
.guide-nav>button:hover,.guide-nav>button:focus-visible,.guide-nav>button.active{border-color:rgb(168 206 255 / 22%);background:rgb(168 206 255 / 8%);color:#edf5ff}
.guide-article{min-width:0;padding:clamp(28px,4vw,52px);overflow-y:auto}
.guide-article>header{display:block;padding-bottom:22px;border-bottom:1px solid rgb(168 206 255 / 14%)}.guide-article>header span{color:#83a8cf;font-size:.68rem;font-weight:650;letter-spacing:.12em;text-transform:uppercase}.guide-article>header h2{margin:8px 0 0;color:#f3f8ff;font-size:clamp(1.7rem,3vw,2.45rem);letter-spacing:-.025em}
.guide-section{padding-top:24px}.guide-lead{max-width:720px;color:#b8cbe0;font-size:1rem;line-height:1.8}
.guide-principles{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:20px}.guide-principles article{padding:16px;border:1px solid #29425f;border-radius:12px;background:#0d2035}.guide-principles b{color:#eaf3ff}.guide-principles p{margin:7px 0 0;color:#9db2c8;font-size:.8rem;line-height:1.6}
.guide-callout{margin-top:19px;padding:14px 16px;border-left:3px solid #7fb5f5;border-radius:0 9px 9px 0;background:#102a47;color:#c7dbf1;line-height:1.65}
.guide-round-list,.guide-stage-list,.guide-steps{display:grid;gap:9px;margin:20px 0 0;padding:0;list-style:none}
.guide-round-list li,.guide-stage-list li,.guide-steps li{padding:14px;border:1px solid #253f5c;border-radius:10px;background:#0b1d31}
.guide-round-list li,.guide-stage-list li{display:grid;grid-template-columns:36px minmax(0,1fr);gap:12px}
.guide-round-list li>span,.guide-stage-list li>span{display:grid;width:32px;height:32px;place-items:center;border-radius:9px;background:#173b61;color:#bcdcff;font-size:.72rem;font-variant-numeric:tabular-nums}
.guide-steps li{min-width:0;list-style:decimal inside}
.guide-steps li::marker{color:var(--if-link);font-variant-numeric:tabular-nums}
.guide-round-list b,.guide-stage-list b,.guide-steps b{color:#eaf3ff}.guide-round-list p,.guide-stage-list p,.guide-steps span{display:block;margin:5px 0 0;color:#9db2c8;line-height:1.6}
.guide-flow-row{display:grid;grid-template-columns:32px minmax(0,1fr);gap:12px;padding:13px 0;border-bottom:1px solid #20364f}.guide-flow-row>span{display:grid;width:28px;height:28px;place-items:center;border-radius:8px;background:#173b61;color:#bcdcff}.guide-flow-row p{margin:5px 0 0;color:#9db2c8}
details{margin-top:9px;border:1px solid #29425f;border-radius:10px;background:#0b1d31}summary{padding:14px 16px;color:#dcecff;font-weight:650;cursor:pointer}details p{padding:0 16px 15px;color:#a6bbd1}
.guide-footer{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:30px;padding-top:18px;border-top:1px solid #20364f}.guide-footer button{min-height:40px;padding:8px 15px;border:1px solid #315576;border-radius:9px;background:#102842;color:#dcecff;font:inherit;cursor:pointer}.guide-footer button:disabled{opacity:.4;cursor:not-allowed}.guide-footer span{color:#7f99b3;font-size:.75rem}
.guide-layout :is(button,select,summary):focus-visible{outline:2px solid var(--if-focus);outline-offset:2px}
@media(max-width:760px){
  .guide-layout{height:auto;min-height:100%;grid-template-columns:minmax(0,1fr);grid-template-rows:auto}
  .guide-nav{border-right:0;border-bottom:1px solid #223850;overflow:visible}
  .guide-nav>button{display:none}
  .guide-chapter-picker{display:grid;gap:6px;padding-inline:8px;color:var(--if-text-secondary)}
  .guide-chapter-picker select{width:100%;min-height:44px;padding:8px 12px;border:1px solid var(--if-border-default);border-radius:var(--if-radius-sm);background:var(--if-surface-secondary);color:var(--if-text-primary);font:inherit}
  .guide-article{padding:22px 18px;overflow:visible}
  .guide-principles{grid-template-columns:1fr}
}
@media(prefers-reduced-motion:reduce){.guide-nav>button{transition:none}}
</style>
