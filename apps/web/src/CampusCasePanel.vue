<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { readApiResponse } from './apiResponse'
import { formatDateTime } from './presentation'
import CodeChangeWorkspace from './CodeChangeWorkspace.vue'
import NaturalData from './NaturalData.vue'
import TeachingCasePanel from './TeachingCasePanel.vue'
import TeachingEvents from './TeachingEvents.vue'

type ActionInput = {
  actor: string; activity_id: string; title: string; capacity: number; at: number; reason: string; target_student: string
}
type PrototypeStep = Partial<ActionInput> & {
  actor: string; event: string; accepted: boolean; question?: string
}
type Activity = Record<string, string | number>
type RuntimeStep = {actor: string; event: string; status?: string; reason?: string; result?: unknown}
type Session = {
  id: string; created_at: string; content: {
    requirement_run_id: string; draft_hash: string; contract_hash?: string;
    state: { activities: Record<string, Activity> }; events: (PrototypeStep & { reason?: string })[];
    steps: PrototypeStep[]; findings: string
  }
}
type Contract = {
  option_id?: string; contract_hash?: string; title: string; goal?: string; task: string; maintenance?: string;
  allowed_scope: string[]; protected_scope: string[]; test_groups?: {title: string; pattern: string}[]
}
type DecisionOption = { id: string; title: string; goal: string; tradeoff: string; maintenance: string }
type DecisionMaterial = { id: string; title: string; version: string }
type DecisionData = { basis: unknown; options: DecisionOption[]; materials: DecisionMaterial[] }
type DecisionPreview = { preview_id: string; basis: unknown; display_task?: string; contract: Contract }
type DecisionCitation = { title: string; version: string; line_from: number; line_to: number; excerpt?: string }
type CaseState = {
  round: number; requirement_run_id: string; draft_hash: string; repository_path: string;
  actors: {id: string; name: string; role: string}[]; statuses: Record<string, string>;
  drafts: ({kind: 'PROPERTY_PROTOTYPE'} & Session | {kind: 'PROPERTY_CHECK'; id: string; created_at: string;
    content: {exit_code: number; output: string}})[];
  contract?: Contract; decision_record?: {reason: string; evidence_refs: DecisionCitation[]};
  case: {workspace: {title: string; intro: string; accessible_name: string; actions: Record<string, string[]>;
    action_labels: Record<string, string>; defaults: ActionInput; columns: {key: string; label: string}[]}};
  round_state: {rounds: {number: number; status: string; title: string; summary?: string}[];
    completion: {ready: boolean; checks: {id: string; label: string; passed: boolean}[]}}
}

const props = defineProps<{projectId: string; stage: string; artifacts: any[]}>()
const emit = defineEmits<{changed: []; navigate: [stage: string]; forked: [id: string]}>()
const panel = ref<InstanceType<typeof TeachingCasePanel>>()
const state = ref<CaseState>()
const busy = ref(false), error = ref('')
const sessionId = ref(''), action = ref<ActionInput>(), prediction = ref(''), findings = ref('')
const feedback = ref(''), detail = ref<unknown>()
const finalCommit = ref('HEAD')
const decisionOpen = ref(false), decisionDetailsOpen = ref(false), decisionData = ref<DecisionData>()
const optionId = ref(''), decisionReason = ref(''), materialId = ref('')
const fromLine = ref(1), toLine = ref(1), decisionPreview = ref<DecisionPreview>()
const checked = ref(false), applyRequestId = ref('')

const round = computed(() => state.value?.round ?? 1)
const roundItem = computed(() => state.value?.round_state.rounds.find(item => item.number === round.value))
const closed = computed(() => roundItem.value?.status === 'COMPLETED')
const workspace = computed(() => state.value?.case.workspace)
const materials = computed(() => props.artifacts.filter(item => item.kind === 'Evidence' && item.data.teaching_round === round.value))
const sessions = computed(() => state.value?.drafts.filter(item => item.kind === 'PROPERTY_PROTOTYPE').reverse() ?? [])
const session = computed(() => sessions.value.find(item => item.id === sessionId.value))
const activeSession = computed(() => !closed.value && !!state.value?.requirement_run_id &&
  session.value?.content.requirement_run_id === state.value.requirement_run_id &&
  session.value?.content.draft_hash === state.value.draft_hash &&
  (session.value?.content.contract_hash ?? '') === (state.value.contract?.contract_hash ?? ''))
const role = computed(() => state.value?.actors.find(person => person.id === action.value?.actor)?.role ?? '')
const availableActions = computed(() => workspace.value?.actions[role.value] ?? [])
const actorName = (id: string) => state.value?.actors.find(person => person.id === id)?.name ?? id
const actionName = (id: string) => workspace.value?.action_labels[id] ?? id
const displayDetail = computed(() => {
  const result = detail.value as {status?: string} | undefined
  const label = result?.status && state.value?.statuses[result.status]
  return label ? {...result, status: label} : result
})
const guideSteps = computed(() => session.value?.content.steps ?? [])
const guideIndex = computed(() => {
  let next = 0
  for (const event of session.value?.content.events ?? []) {
    const step = guideSteps.value[next]
    if (!step) break
    const keys = ['actor', 'event', 'accepted', 'activity_id'] as const
    if (keys.every(key => step[key] === undefined || step[key] === event[key])) next++
  }
  return next
})
const guideStep = computed(() => guideSteps.value[guideIndex.value])
const current = computed(() => props.artifacts.filter(item => item.current_iteration !== false && item.current_result !== false && item.status === 'CONFIRMED').slice().reverse())
const change = computed(() => current.value.find(item => item.kind === 'ChangeRecord'))
const verification = computed(() => current.value.find(item => item.kind === 'Verification'))
const runtime = computed(() => current.value.find(item => item.kind === 'RuntimeEvidence'))
const runtimeSteps = computed<RuntimeStep[]>(() => runtime.value?.data.after?.trace ?? [])
const baselineChecks = computed(() => state.value?.drafts.filter(item => item.kind === 'PROPERTY_CHECK') ?? [])
const selectedMaterial = computed(() => decisionData.value?.materials.find(item => item.id === materialId.value))

async function request(path = '', body?: unknown) {
  return readApiResponse(await fetch(`/api/projects/${props.projectId}/case${path}`, body === undefined
    ? undefined : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}))
}

async function reload() {
  const previousRound = state.value?.round
  const value: CaseState = await request()
  state.value = value
  if (!action.value || previousRound !== value.round) action.value = {...value.case.workspace.defaults}
  if (!sessions.value.some(item => item.id === sessionId.value)) sessionId.value = sessions.value[0]?.id ?? ''
}

async function act(job: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await job()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '校园案例操作未完成'
  } finally {
    busy.value = false
  }
}

async function refreshProject() {
  emit('changed')
  await reload()
}

function showMaterial(id: string) {
  panel.value?.showMaterial(id)
}

function begin() {
  return act(async () => {
    const created: Session = await request('/prototypes', {requirement_run_id: state.value?.requirement_run_id})
    sessionId.value = created.id
    await reload()
  })
}

function perform(event: string, input = action.value) {
  if (!activeSession.value || !input) return
  return act(async () => {
    const result = await request(`/prototypes/${sessionId.value}/actions`, {...input, event})
    await reload()
    feedback.value = `${result.accepted ? '操作成功' : '操作拒绝'}：${result.reason}`
    detail.value = result.detail
    prediction.value = ''
  })
}

function performGuide() {
  const step = guideStep.value
  if (!step || !workspace.value || !prediction.value.trim()) return
  const {event, accepted, question, ...input} = step
  return perform(event, {...workspace.value.defaults, ...input})
}

function saveFindings() {
  return act(async () => {
    await request(`/prototypes/${sessionId.value}/findings`, {findings: findings.value})
    await reload()
    ElMessage.success('发现已关联当前草稿，请返回表单审阅')
  })
}

function openDecision() {
  return act(async () => {
    decisionData.value = await request('/decisions/options')
    optionId.value = state.value?.contract?.option_id ?? ''
    decisionReason.value = state.value?.decision_record?.reason ?? ''
    decisionPreview.value = undefined
    checked.value = false
    decisionDetailsOpen.value = false
    decisionOpen.value = true
  })
}

function previewDecision() {
  return act(async () => {
    if (!selectedMaterial.value) return
    decisionPreview.value = await request('/decisions/preview', {
      option_id: optionId.value,
      reason: decisionReason.value,
      evidence_refs: [{id: selectedMaterial.value.id, version: selectedMaterial.value.version, line_from: fromLine.value, line_to: toLine.value}],
      expected_basis: decisionData.value?.basis,
    })
    checked.value = false
    applyRequestId.value = crypto.randomUUID()
  })
}

function applyDecision() {
  return act(async () => {
    const preview = decisionPreview.value
    if (!preview || !checked.value) return
    await request(`/decisions/${preview.preview_id}/apply`, {
      confirmed: true, expected_basis: preview.basis, request_id: applyRequestId.value,
    })
    decisionOpen.value = false
    decisionPreview.value = undefined
    await refreshProject()
  })
}

function forkDecision() {
  return act(async () => {
    const project = await request('/decisions/fork', {confirmed: true, name: '校园候补方案副本'})
    emit('forked', project.id)
  })
}

function baseline() {
  return act(async () => {
    await request('/baseline-check', {confirmed: true})
    await reload()
  })
}

function finalize() {
  if (!change.value) return
  return act(async () => {
    await request(`/changes/${change.value.id}/finalize`, {confirmed: true, final_commit: finalCommit.value || 'HEAD'})
    await refreshProject()
    ElMessage.success('最终提交已登记，可进入验证')
  })
}

function replay() {
  return act(async () => {
    await request('/replay', {confirmed: true})
    await refreshProject()
  })
}

function closeRound(summary: string) {
  return act(async () => {
    await request('/rounds/close', {confirmed: true, expected_round: round.value, summary})
    await refreshProject()
  })
}

function nextRound() {
  return act(async () => {
    await request('/rounds/start-next', {confirmed: true, expected_round: round.value})
    finalCommit.value = 'HEAD'
    await refreshProject()
    emit('navigate', 'project-context')
  })
}

watch(sessionId, () => {
  feedback.value = ''
  detail.value = undefined
  prediction.value = ''
  findings.value = session.value?.content.findings ?? ''
})
watch([optionId, decisionReason, materialId, fromLine, toLine], () => {
  decisionPreview.value = undefined
  checked.value = false
})
watch(() => props.artifacts, () => void act(reload))
onMounted(() => void act(reload))
defineExpose({showMaterial, finalize, reload})
</script>

<template>
  <TeachingCasePanel ref="panel" :label="workspace?.accessible_name || '校园分轮实践'" :stage="stage" :round="round"
    :busy="busy" :closed="closed" :materials="materials"
    :completion="state?.round_state.completion || {checks: []}" :frozen-summary="roundItem?.summary"
    :project-id="projectId" :fully-frozen="state?.round_state.rounds.length===4&&state.round_state.rounds.every(item=>item.status==='COMPLETED')"
    @close="closeRound" @next="nextRound">
    <template #intro>
      <el-alert v-if="error" :title="error" type="error" :closable="false"/>
      <article :class="stage === 'project-context' ? 'property-brief' : 'property-round-context'">
        <div>
          <span class="case-label">{{ workspace?.title || '校园活动报名' }} · 第 {{ round }} 轮</span>
          <template v-if="stage === 'project-context'">
            <h2>{{ state?.contract?.title || roundItem?.title }}</h2>
            <p v-if="round === 1">{{ workspace?.intro }}</p>
            <p>{{ state?.contract?.goal }}</p>
          </template>
        </div>
        <div v-if="round >= 3" class="decision-summary">
          <template v-if="state?.contract?.option_id">
            <b>{{ round === 4 ? '继承方案' : '当前方案' }}：{{ state.contract.option_id }}</b>
            <el-button link type="primary" @click="decisionDetailsOpen = true">查看方案</el-button>
          </template>
          <template v-else-if="round === 3">
            <span>本轮候补方案尚未选择</span>
            <el-button type="primary" :disabled="busy || closed" @click="openDecision">选择本轮方案</el-button>
          </template>
        </div>
      </article>
      <el-alert v-if="closed" title="本轮已完成并冻结" type="success" :closable="false"/>
    </template>

    <article v-if="stage === 'problem-evidence'" class="property-card">
      <h3>检查本轮起始版本</h3>
      <el-button :disabled="busy || closed" @click="baseline">执行起始提交测试</el-button>
      <details v-for="item in baselineChecks" :key="item.id">
        <summary>{{ formatDateTime(item.created_at) }} · {{ item.content.exit_code === 0 ? '执行通过' : '存在失败或执行异常' }}</summary>
        <pre>{{ item.content.output }}</pre>
      </details>
    </article>

    <article v-if="stage === 'specification'" class="property-card">
      <h3>从需求草稿开始角色体验</h3>
      <p>保存需求草稿后体验学生和组织者的操作，记录发现，再回到表单正式确认。</p>
      <el-button type="primary" :disabled="busy || !state?.requirement_run_id || closed" @click="begin">按当前草稿开始角色体验</el-button>
      <label v-if="sessions.length" class="property-field">体验记录
        <select v-model="sessionId">
          <option v-for="item in sessions" :key="item.id" :value="item.id">{{ formatDateTime(item.created_at) }} · {{ item.content.events.length }} 次操作</option>
        </select>
      </label>
      <template v-if="session">
        <p>{{ activeSession ? '当前草稿体验' : '历史体验记录' }}</p>
        <section v-if="activeSession && guideStep" class="prototype-tutor">
          <span>第 {{ round }} 轮体验 {{ guideIndex + 1 }} / {{ guideSteps.length }}</span>
          <h4>{{ guideStep.title || actionName(guideStep.event) }}</h4>
          <p>{{ actorName(guideStep.actor) }} · {{ actionName(guideStep.event) }} · {{ guideStep.activity_id }}</p>
          <p v-if="guideStep.event === 'create' || guideStep.event === 'adjust_capacity'">提交容量 {{ guideStep.capacity }}</p>
          <p v-if="guideStep.event === 'view' && guideStep.target_student">查询对象 {{ actorName(guideStep.target_student) }}</p>
          <p>{{ guideStep.question || '结合本轮规则判断这项操作是否允许，并说明理由。' }}</p>
          <label class="property-field">预测结果与理由<textarea v-model="prediction" rows="2"/></label>
          <el-button :disabled="busy || !prediction.trim()" @click="performGuide">按预测执行本步</el-button>
        </section>
        <details v-if="activeSession && action" class="prototype-explore">
          <summary>自由探索与手动操作</summary>
          <div class="property-form">
            <label>当前身份<select v-model="action.actor"><option v-for="actor in state?.actors" :key="actor.id" :value="actor.id">{{ actor.name }}</option></select></label>
            <label>活动编号<input v-model="action.activity_id"/></label>
            <label v-if="role === 'organizer'">活动名称<input v-model="action.title"/></label>
            <label v-if="role === 'organizer'">活动容量<input v-model.number="action.capacity" type="number" min="0"/></label>
            <label v-if="round >= 2 && role === 'student'">查询对象<select v-model="action.target_student"><option v-for="actor in state?.actors.filter(person => person.role === 'student')" :key="actor.id" :value="actor.id">{{ actor.name }}</option></select></label>
            <label v-if="round >= 3">业务时间（分钟）<input v-model.number="action.at" type="number" min="0"/></label>
            <label v-if="round >= 3">操作理由<input v-model="action.reason"/></label>
          </div>
          <div class="property-actions">
            <el-button v-for="event in availableActions" :key="event" :disabled="busy || !action.activity_id.trim()" @click="perform(event)">{{ actionName(event) }}</el-button>
          </div>
        </details>
        <p v-if="feedback" role="status">{{ feedback }}</p>
        <NaturalData v-if="displayDetail" :value="displayDetail"/>
        <div v-if="Object.keys(session.content.state.activities).length" class="property-table">
          <table>
            <thead><tr><th>活动编号</th><th v-for="column in workspace?.columns" :key="column.key">{{ column.label }}</th></tr></thead>
            <tbody><tr v-for="(activity, id) in session.content.state.activities" :key="id"><td>{{ id }}</td><td v-for="column in workspace?.columns" :key="column.key">{{ activity[column.key] }}</td></tr></tbody>
          </table>
        </div>
        <details v-if="session.content.events.length">
          <summary>角色模拟操作记录</summary>
          <ol><li v-for="(event, index) in session.content.events" :key="index">{{ actorName(event.actor) }} · {{ actionName(event.event) }} · {{ event.accepted ? '接受' : '拒绝' }} · {{ event.reason }}</li></ol>
        </details>
        <label class="property-field">体验发现及需求修订或保留理由<textarea v-model="findings" rows="4" :readonly="!activeSession"/></label>
        <el-button :disabled="busy || !activeSession || findings.trim().length < 10" @click="saveFindings">保存本版体验发现</el-button>
      </template>
    </article>

    <TeachingEvents v-if="round === 4 && state?.contract?.option_id" :project-id="projectId" :closed="closed"
      :work-key="artifacts.filter(item => item.kind === 'ChangeRecord').map(item => item.id + item.data.final_commit).join()"
      @changed="act(refreshProject)" @material="showMaterial"/>

    <article v-if="stage === 'engineering-intent'" class="property-card">
      <h3>把需求落实到模块与测试</h3>
      <p>{{ state?.contract?.task }}</p>
      <ul><li v-for="group in state?.contract?.test_groups" :key="group.title">{{ group.title }} · {{ group.pattern }}</li></ul>
    </article>

    <article v-if="stage === 'software-change'" class="property-card">
      <h3>完成实现并登记最终提交</h3>
      <p>案例仓库</p><pre>{{ state?.repository_path }}</pre>
      <p v-if="change">修改前提交 · {{ change.data.baseline_commit }}</p>
      <CodeChangeWorkspace v-if="change && !closed" :key="round" :project-id="projectId" :round="round" case-route="case" @changed="emit('changed')"/>
      <label class="property-field">最终提交<input v-model="finalCommit" placeholder="HEAD 或提交编号" :readonly="closed"/></label>
      <el-button type="primary" :disabled="busy || !change || closed" @click="finalize">登记最终提交</el-button>
      <p v-if="change?.data.implementation_submitted">已登记：{{ change.data.final_commit }}</p>
      <el-button :disabled="busy || !change?.data.implementation_submitted" @click="emit('navigate', 'verification')">进入验证与复验</el-button>
    </article>

    <article v-if="stage === 'verification'" class="property-card">
      <h3>验证当前提交</h3>
      <p>本轮结果：{{ verification ? verification.data.status === 'PASS' ? '通过' : '未通过' : '未执行验收' }}</p>
      <el-button @click="emit('navigate', 'software-change')">返回代码变更</el-button>
    </article>

    <article v-if="stage === 'runtime-outcome'" class="property-card">
      <h3>运行当前提交的报名业务代码</h3>
      <el-button type="primary" :disabled="busy || verification?.data.status !== 'PASS' || closed" @click="replay">执行并保存业务运行记录</el-button>
      <template v-if="runtime">
        <p>提交：{{ runtime.data.code_commit }} · {{ formatDateTime(runtime.created_at) }}</p>
        <NaturalData :value="runtime.data.metrics"/>
        <div v-if="runtimeSteps.length" class="property-table">
          <table>
            <thead><tr><th>运行身份</th><th>动作</th><th>执行结果</th></tr></thead>
            <tbody>
              <tr v-for="(step, index) in runtimeSteps" :key="index">
                <td>{{ actorName(step.actor) }}</td><td>{{ actionName(step.event) }}</td>
                <td>
                  <NaturalData v-if="step.result" :value="step.result"/>
                  <template v-else>{{ step.status ? state?.statuses[step.status] || step.status : step.reason }}</template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <details><summary>查看实际操作轨迹及限制</summary><NaturalData :value="runtime.data.after"/></details>
      </template>
    </article>
  </TeachingCasePanel>

  <el-dialog v-model="decisionOpen" title="选择第三轮候补递补方案" width="min(970px,96vw)" :close-on-click-modal="false">
    <section class="property-case decision-workspace" v-loading="busy">
      <el-alert v-if="error" :title="error" type="error" :closable="false"/>
      <div class="property-options campus-decision-options">
        <div v-for="option in decisionData?.options" :key="option.id">
          <label class="decision-choice"><input v-model="optionId" type="radio" name="campus-waitlist" :value="option.id" :aria-label="`方案 ${option.id} ${option.title}`"/><b>{{ option.id }} · {{ option.title }}</b></label>
          <p>{{ option.goal }}</p><p>{{ option.tradeoff }}</p><p>{{ option.maintenance }}</p>
        </div>
      </div>
      <label class="property-field">选择理由<textarea v-model="decisionReason" rows="3"/></label>
      <label class="property-field">方案依据材料
        <select v-model="materialId"><option value="">请选择材料</option><option v-for="material in decisionData?.materials" :key="material.id" :value="material.id">{{ material.title }} · {{ material.version }}</option></select>
      </label>
      <div class="property-form">
        <label>引用起始行<input v-model.number="fromLine" type="number" min="1"/></label>
        <label>引用结束行<input v-model.number="toLine" type="number" :min="fromLine"/></label>
      </div>
      <el-button :disabled="busy || !optionId || decisionReason.trim().length < 10 || !selectedMaterial || fromLine < 1 || toLine < fromLine" @click="previewDecision">预览方案后果</el-button>
      <section v-if="decisionPreview" class="decision-preview">
        <h4>尚未应用的方案后果</h4>
        <p>{{ decisionPreview.display_task || decisionPreview.contract.task }}</p>
        <p>允许修改 · {{ decisionPreview.contract.allowed_scope.join('、') }}</p>
        <p>保护范围 · {{ decisionPreview.contract.protected_scope.join('、') }}</p>
        <p>第四轮维护 · {{ decisionPreview.contract.maintenance }}</p>
        <label class="decision-choice"><input v-model="checked" type="checkbox"/>已核对方案范围与后续维护任务</label>
        <el-button type="primary" :disabled="busy || !checked" @click="applyDecision">确认并应用方案</el-button>
      </section>
    </section>
  </el-dialog>

  <el-dialog v-model="decisionDetailsOpen" title="当前候补方案" width="min(760px,96vw)">
    <section class="property-case decision-details" v-loading="busy">
      <el-alert v-if="error" :title="error" type="error" :closable="false"/>
      <h3>{{ state?.contract?.option_id }} · {{ state?.contract?.title }}</h3>
      <p>{{ state?.contract?.task }}</p>
      <p>{{ state?.contract?.maintenance }}</p>
      <p v-if="state?.decision_record?.reason">{{ state.decision_record.reason }}</p>
      <article v-for="citation in state?.decision_record?.evidence_refs" :key="`${citation.title}:${citation.line_from}:${citation.line_to}`" class="decision-citation">
        <b>{{ citation.title }} · {{ citation.version }} · 第 {{ citation.line_from }}—{{ citation.line_to }} 行</b>
        <blockquote v-if="citation.excerpt">{{ citation.excerpt }}</blockquote>
      </article>
    </section>
    <template v-if="round === 3 && !closed" #footer>
      <el-button :disabled="busy" @click="openDecision">调整方案</el-button>
      <el-button :disabled="busy" @click="forkDecision">从第二轮快照创建方案副本</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.campus-decision-options { grid-template-columns: repeat(2, minmax(0, 1fr)); }
@media (max-width: 600px) {
  .campus-decision-options { grid-template-columns: minmax(0, 1fr); }
}
</style>
