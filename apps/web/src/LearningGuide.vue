<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { requiredIterations } from './agile'
import { stages } from './journey'
import { stageGuidance } from './presentation'

const open = defineModel<boolean>({ default: false })
type WorkflowStep = { id: string; status: string; missing?: string[] }
const props = defineProps<{ projectName?: string; currentRound?: number; currentStage?: string; teaching?: boolean; closed?: boolean; steps?: WorkflowStep[] }>()
const emit = defineEmits<{ navigate: [round: number, stage: string]; openWorkspace: []; openAi: [] }>()
const sections = [
  { id: 'process', title: '教学全过程', kicker: '四轮八阶段' },
  { id: 'overview', title: '认识 IntentFlow', kicker: '产品为什么存在' },
  { id: 'rounds', title: '四轮教学演进', kicker: '同一个软件如何持续成长' },
  { id: 'stages', title: '八阶段工程流程', kicker: '每一轮如何完成闭环' },
  { id: 'practice', title: '第一次完整实践', kicker: '从入口到成果' },
  { id: 'evidence', title: '意图与工程证据', kicker: '判断从哪里来' },
  { id: 'verification', title: '工程验证机制', kicker: '怎样确认结果有效' },
  { id: 'ai', title: 'AI 与人工确认', kicker: '谁做最终判断' },
  { id: 'faq', title: '常见问题', kicker: '遇到问题先看这里' },
] as const

const activeId = ref<(typeof sections)[number]['id']>('process')
const activeIndex = computed(() => sections.findIndex(section => section.id === activeId.value))
const activeSection = computed(() => sections[activeIndex.value])
const stageEntries = Object.entries(stages)
const round = ref(1)
const selectedStage = ref('project-context')
const article = ref<HTMLElement>()
const roundTitles = ['原型交付', '试用访谈', '数据分析', '运行维护']
const selectedRound = computed(() => requiredIterations.find(item => item.number === round.value))
const selectedStatus = computed(() => props.projectName && round.value === props.currentRound
  ? props.steps?.find(step => step.id === selectedStage.value) : undefined)
const totalDone = computed(() => props.steps?.filter(step => step.status === 'completed').length ?? 0)
const locked = computed(() => !!props.teaching && round.value > (props.currentRound ?? 1))
const archived = computed(() => !!props.teaching && (round.value < (props.currentRound ?? 1) ||
  (round.value === props.currentRound && props.closed)))
const stageResult = computed(() => stageGuidance[selectedStage.value]?.done)
const verification = [
  { level: 'L1', title: '变更范围', task: '对照实际 Git 差异和本轮允许文件。', example: '如果差异包含受保护的角色权限文件，退回修改并重新提交。' },
  { level: 'L2', title: '保护行为', task: '运行继承场景，确认原有行为仍有效。', example: '非负责人尝试接单时，应被拒绝且工单状态不变。' },
  { level: 'L3', title: '业务不变量', task: '检查每个关键状态都遵守的规则。', example: '居民只能查看本人工单，查询操作不应改写工单。' },
  { level: 'L4', title: '验收标准', task: '用本轮合同核对从操作到可观察结果的完整链路。', example: '负责人填写联系时间后，本人可查看。工单终态时，该时间应隐藏。' },
]
const chosenLevel = ref(0)
const changedCommit = ref(false)
const evidenceItems = [
  { title: '材料', text: '物业工单样例中，一笔待处理报修缺少联系时间。', result: '可以指出样本中的具体缺项。' },
  { title: '判断', text: '居民可能无法从工单详情获知何时联系。', result: '把影响写成待核对的问题，并保留频率、原因等未知项。' },
  { title: '验证', text: '用同一工单核对填写前后、本人访问和终态隐藏。', result: '用固定提交的实际运行记录来支持结论。' },
]
const chosenEvidence = ref(0)
const stageState = (id: string) => {
  if (locked.value) return '未开放'
  if (archived.value) return '历史回看'
  if (!props.projectName || round.value !== props.currentRound) return ''
  const status = props.steps?.find(step => step.id === id)?.status
  if (status === 'completed') return '已完成'
  if (status === 'ready') return '可开始'
  if (status === 'blocked') return '待补充'
  return '待获取进度'
}
watch(() => [open.value, props.projectName, props.currentRound, props.currentStage] as const, ([visible]) => {
  if (!visible) return
  round.value = Math.min(props.currentRound ?? 1, requiredIterations.length)
  selectedStage.value = props.currentStage || 'project-context'
  activeId.value = 'process'
})
watch(activeId, () => {
  if (!article.value) return
  article.value.scrollTop = 0
  article.value.closest('.el-drawer__body')?.scrollTo({ top: 0 })
})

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
    <div class="guide-layout" :class="{ 'guide-layout-process': activeId === 'process' }">
      <h1 class="guide-accessible-title">软件工程学习与操作指南</h1>
      <nav class="guide-nav" aria-label="学习指南章节">
        <div class="guide-brand">
          <div>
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
          v-for="section in sections"
          :key="section.id"
          type="button"
          :class="{ active: activeId === section.id }"
          :aria-current="activeId === section.id ? 'page' : undefined"
          @click="goTo(section.id)"
        >
          <span><b>{{ section.title }}</b><small>{{ section.kicker }}</small></span>
        </button>
      </nav>

      <article ref="article" class="guide-article">
        <header>
          <span>{{ activeSection.kicker }}</span>
          <h2>{{ activeSection.title }}</h2>
        </header>

        <section v-if="activeId === 'process'" class="guide-section guide-process">
          <p class="guide-process-status" v-if="projectName">
            <b>{{ projectName }}</b>
            <span>第 {{ currentRound }} 轮 · {{ stages[currentStage || ''] }}</span>
            <span v-if="steps?.length">{{ totalDone }} / {{ steps.length }} 阶段完成</span>
          </p>
          <div class="guide-round-track" aria-label="选择教学轮次">
            <button v-for="item in requiredIterations" :key="item.number" type="button" :aria-pressed="item.number === round"
              @click="round = item.number">
              <small>第 {{ item.number }} 轮</small><b>{{ roundTitles[item.number - 1] }}</b>
            </button>
          </div>
          <p class="guide-round-goal">{{ selectedRound?.goal }}</p>
          <div class="guide-stage-track" aria-label="选择工程阶段">
            <button v-for="([id, title], index) in stageEntries" :key="id" type="button" :aria-pressed="id === selectedStage"
              :class="{ 'is-current': projectName && round === currentRound && id === currentStage }" @click="selectedStage = id">
              <span class="guide-stage-index">{{ stageState(id) === '已完成' ? '✓' : index + 1 }}</span>
              <span><b>{{ title }}</b><small v-if="stageState(id)">{{ stageState(id) }}</small></span>
            </button>
          </div>
          <div class="guide-inspector" aria-live="polite">
            <div><h3>{{ stages[selectedStage] }}</h3><p>{{ stageResult }}</p></div>
            <ul v-if="selectedStatus?.missing?.length" class="guide-missing">
              <li v-for="item in selectedStatus.missing" :key="item">{{ item }}</li>
            </ul>
            <p v-if="locked">本轮说明可以查看，项目任务将在前一轮结束并显式开启后开放。</p>
            <button v-else-if="archived" type="button" @click="emit('navigate', round, selectedStage)">查看冻结成果 →</button>
            <button v-else-if="projectName && (round === currentRound || !teaching)" type="button"
              @click="emit('navigate', round, selectedStage)">打开阶段任务 →</button>
            <button v-else-if="!projectName" type="button" @click="emit('openWorkspace')">进入工作台选择项目 →</button>
          </div>
        </section>

        <section v-else-if="activeId === 'overview'" class="guide-section">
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
          <div class="guide-evidence-flow" aria-label="联系安排示例的推理过程">
            <button v-for="(item, index) in evidenceItems" :key="item.title" type="button"
              :aria-pressed="index === chosenEvidence" @click="chosenEvidence = index">{{ item.title }}</button>
          </div>
          <div class="guide-inspector" aria-live="polite">
            <h3>物业案例示例 · {{ evidenceItems[chosenEvidence].title }}</h3>
            <blockquote>{{ evidenceItems[chosenEvidence].text }}</blockquote>
            <p>{{ evidenceItems[chosenEvidence].result }}</p>
          </div>
        </section>

        <section v-else-if="activeId === 'verification'" class="guide-section">
          <div class="guide-level-grid" aria-label="工程验证层级">
            <button v-for="(item, index) in verification" :key="item.level" type="button"
              :aria-pressed="index === chosenLevel" @click="chosenLevel = index"><code>{{ item.level }}</code><b>{{ item.title }}</b></button>
          </div>
          <div class="guide-inspector" aria-live="polite">
            <h3>{{ verification[chosenLevel].title }}</h3><p>{{ verification[chosenLevel].task }}</p>
            <blockquote>{{ verification[chosenLevel].example }}</blockquote>
            <button v-if="projectName && !closed" type="button" @click="emit('navigate', currentRound || 1, 'verification')">打开项目验证 →</button>
          </div>
          <div class="guide-evidence-flow guide-verification-cycle" aria-label="验证反馈回路">
            <span>登记提交</span><span>执行验证</span><span>运行评估</span>
          </div>
          <div class="guide-verification-demo">
            <h3>试一试：改完代码，原结果还能用吗？</h3>
            <div class="guide-evidence-flow" aria-label="模拟提交状态">
              <button type="button" :aria-pressed="!changedCommit" @click="changedCommit = false">提交一致</button>
              <button type="button" :aria-pressed="changedCommit" @click="changedCommit = true">代码已变更</button>
            </div>
            <p role="status">
              <strong :class="{ warning: changedCommit }">{{ changedCommit ? '待复验' : '可引用' }}</strong>
              {{ changedCommit ? '旧结果对应上一次提交，登记新提交后执行复验。' : '在这个示例中，验证已通过且当前提交与验证记录一致。' }}
            </p>
          </div>
        </section>

        <section v-else-if="activeId === 'ai'" class="guide-section">
          <p class="guide-lead">智能辅助只在项目明确配置后使用。AI 生成候选内容，使用者负责核对、修改与确认。</p>
          <ol class="guide-steps">
            <li><b>读取真实上下文</b><span>系统只使用当前项目材料和已有工程记录。</span></li>
            <li><b>生成候选内容</b><span>候选不会自动成为正式结论。</span></li>
            <li><b>人工核对修改</b><span>检查事实、范围和完成条件，必要时补充证据。</span></li>
            <li><b>明确确认</b><span>只有确认后才进入下一步，并保留确认记录。</span></li>
          </ol>
          <button class="guide-cta" type="button" @click="emit('openAi')">打开 AI 接口 →</button>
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
.guide-nav>button{display:block;padding:11px 9px;border:1px solid transparent;border-radius:10px;background:transparent;color:#a8bdd4;font:inherit;text-align:left;cursor:pointer;transition:background-color 220ms cubic-bezier(.2,.8,.2,1),border-color 220ms cubic-bezier(.2,.8,.2,1),color 220ms cubic-bezier(.2,.8,.2,1)}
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
.guide-layout{grid-template-columns:220px minmax(0,1fr)}
.guide-article{padding:clamp(24px,3.4vw,48px)}
.guide-layout-process .guide-article{
 background:radial-gradient(ellipse at 90% 0%,#193e65 0%,transparent 48%),#0b1b2f;
}
.guide-process-status{display:flex;flex-wrap:wrap;align-items:center;gap:6px 14px;margin:0 0 18px;color:var(--if-text-secondary)}
.guide-process-status b{color:var(--if-text-primary)}
.guide-round-track,.guide-stage-track,.guide-level-grid,.guide-evidence-flow{display:grid;gap:8px}
.guide-round-track,.guide-level-grid{grid-template-columns:repeat(4,minmax(0,1fr))}
.guide-stage-track{grid-template-columns:repeat(4,minmax(0,1fr))}
.guide-evidence-flow{grid-template-columns:repeat(3,minmax(0,1fr))}
.guide-round-track button,.guide-stage-track button,.guide-level-grid button,.guide-evidence-flow button{
 min-width:0;min-height:52px;padding:10px;border:1px solid #36546f;border-radius:10px;background:#10243b;
 color:#e4f0ff;text-align:left;font:inherit;cursor:pointer;transition:background-color 180ms,border-color 180ms;
}
.guide-round-track button{position:relative}
@media(min-width:761px){
 .guide-round-track button:not(:last-child)::after{
  content:"";position:absolute;left:100%;top:50%;width:9px;height:1px;background:#85b9dd;pointer-events:none;
 }
}
.guide-round-track button:hover,.guide-stage-track button:hover,.guide-level-grid button:hover,.guide-evidence-flow button:hover{border-color:#84c7ef}
.guide-round-track button[aria-pressed=true],.guide-stage-track button[aria-pressed=true],
.guide-level-grid button[aria-pressed=true],.guide-evidence-flow button[aria-pressed=true]{
 border-color:#84c7ef;background:linear-gradient(135deg,#204d74,#14304b);box-shadow:inset 0 1px rgb(193 225 255 / 16%);
}
.guide-round-track b,.guide-round-track small,.guide-stage-track b,.guide-stage-track small,.guide-level-grid b{display:block}
.guide-round-track small,.guide-stage-track small{font-size:.72rem;color:#b5d0e8}
.guide-round-track b,.guide-stage-track b,.guide-level-grid b{font-size:.84rem;line-height:1.4}
.guide-round-goal{margin:13px 0 18px;color:#b7cbe1;font-size:.88rem;line-height:1.65}
.guide-stage-track button{display:flex;align-items:center;gap:8px}
.guide-stage-track button.is-current{border-style:dashed;border-color:#9bcefd}
.guide-stage-index,.guide-level-grid code{display:grid;place-items:center;min-width:24px;min-height:24px;padding:2px;border-radius:6px;background:#203d57;color:#b9e6ff;font-size:.72rem}
.guide-level-grid code{width:max-content;min-width:30px;margin-bottom:6px}
.guide-inspector{margin-top:14px;padding:clamp(14px,3vw,24px);border:1px solid #3a5c7c;border-left:3px solid #73bbf3;border-radius:10px;background:#10243a}
.guide-inspector h3{margin:0;color:#f1f7ff;font-size:1.05rem}
.guide-inspector p{margin:7px 0 0;color:#bdcfe2;line-height:1.65}
.guide-inspector blockquote{margin:12px 0 0;padding:8px 12px;border-left:2px solid #5fa4d9;background:#162e48;color:#d9e9fc;line-height:1.6}
.guide-missing{margin:10px 0 0;padding-left:1.35rem;color:#e9c99e}
.guide-inspector button,.guide-cta{min-height:40px;margin-top:12px;padding:8px 13px;border:1px solid #5082ab;border-radius:8px;background:#1b4367;color:#f0f7ff;font:inherit;cursor:pointer}
.guide-inspector button:hover,.guide-cta:hover{background:#25577e}
.guide-verification-cycle{margin-top:16px}
.guide-verification-cycle span{padding:8px 10px;border-bottom:1px solid #3a5c7c;color:#d4e4f5}
.guide-verification-demo{margin-top:16px;padding:16px;border:1px solid #37536c;border-radius:10px;background:#0d2137}
.guide-verification-demo h3{margin:0 0 10px;font-size:.92rem}
.guide-verification-demo .guide-evidence-flow{grid-template-columns:1fr 1fr}
.guide-verification-demo p{margin:10px 0 0;color:#bcd1e6}
.guide-verification-demo strong{display:inline-block;margin-right:5px;padding:2px 7px;border-radius:5px;background:#193c39;color:#a8e7cd}
.guide-verification-demo strong.warning{background:#483521;color:#f4d2a2}
.guide-layout :is(button,select,summary):focus-visible{outline:2px solid var(--if-focus);outline-offset:2px}
@media(max-width:760px){
  .guide-layout{height:auto;min-height:100%;grid-template-columns:minmax(0,1fr);grid-template-rows:auto}
  .guide-nav{position:sticky;top:0;z-index:2;gap:6px;padding:9px 12px;border-right:0;border-bottom:1px solid #223850;background:#091524;overflow:visible}
  .guide-brand{align-items:center;margin:0;padding:0 4px 6px}
  .guide-nav>button{display:none}
  .guide-chapter-picker{display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:8px;padding-inline:4px;color:var(--if-text-secondary);font-size:.85rem}
  .guide-chapter-picker select{width:100%;min-height:44px;padding:8px 12px;border:1px solid var(--if-border-default);border-radius:var(--if-radius-sm);background:var(--if-surface-secondary);color:var(--if-text-primary);font:inherit}
  .guide-article{padding:22px 18px;overflow:visible}
  .guide-principles{grid-template-columns:1fr}
  .guide-round-track,.guide-stage-track,.guide-level-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(prefers-reduced-motion:reduce){.guide-layout button{transition:none}}
</style>
