<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { readApiResponse } from './apiResponse'
import { formatDateTime } from './presentation'
import { stages } from './journey'

type Citation = { id: string; line_from?: number; line_to?: number; source_type?: 'execution' }
type Locator = { title?: string; artifact_id?: string; commit?: string; event_id?: string;
  decision_revision_id?: string; submission_id?: string; revision_id?: string; citations?: Citation[] }
type Node = { node_id: string; round_no: number|null; iteration_number: number|null; stage: string|null;
  node_kind: string; source_object_id: string; version_or_hash: string|null; validity_state: string;
  invalidation_reason: string|null; upstream_node_ids: string[]; created_at: string; source_locator?: Locator }

const props = defineProps<{ projectId: string }>()
const emit = defineEmits<{ navigate: [node: Node, citation?: Citation] }>()
const nodeKinds: Record<string,string> = {
  MATERIAL:'原始材料', CLAIM_SUBMISSION:'结构化提交', FEEDBACK:'反馈', DECISION:'方案确认',
  MAINTENANCE_CONTRACT:'维护合同', SPECIFICATION:'需求规格', ENGINEERING_INTENT:'工程意图',
  CODE_COMMIT:'代码提交', VERIFICATION:'验证', EVENT_REPLAY:'事件重放', ROUND_FROZEN:'轮次冻结',
}
const statuses: Record<string,string> = { VALID:'有效',STALE:'依据已变化',SUPERSEDED:'已被替代',MISSING_SOURCE:'缺少历史来源' }
const filters = ref({ round_no: '', node_kind: '', validity_state: '' })
const nodes = ref<Node[]>([])
const cursor = ref<string|null>(null)
const busy = ref(false)
const error = ref('')
let generation = 0

async function load(append = false) {
  const request = ++generation
  if (!append) {
    nodes.value = []
    cursor.value = null
  }
  if (!props.projectId) return
  busy.value = true
  error.value = ''
  const query = new URLSearchParams({ limit:'40' })
  for (const [key,value] of Object.entries(filters.value)) if (value) query.set(key,value)
  if (append && cursor.value) query.set('cursor',cursor.value)
  try {
    const body = await readApiResponse(await fetch(`/api/projects/${props.projectId}/timeline?${query}`))
    if (request !== generation) return
    nodes.value = append ? [...nodes.value,...body.nodes] : body.nodes
    cursor.value = body.next_cursor
  } catch (cause) {
    if (request === generation) error.value = cause instanceof Error ? cause.message : '时间线加载失败'
  } finally {
    if (request === generation) busy.value = false
  }
}

async function showUpstream(node: Node) {
  await nextTick()
  const target = document.getElementById('timeline-'+node.node_id)
  target?.scrollIntoView({ block:'nearest' })
  target?.focus()
}

const referenceText = (citation: Citation) => {
  if (citation.source_type === 'execution') return '查看引用的执行记录'
  return citation.line_from ? `阅读引用第 ${citation.line_from}–${citation.line_to??citation.line_from} 行` : '阅读引用材料'
}
watch([()=>props.projectId,filters],()=>void load(),{deep:true,immediate:true})
</script>

<template>
  <section class="learning-timeline" aria-label="跨轮来源时间线" :aria-busy="busy">
    <div class="timeline-filters">
      <label>教学轮次<select v-model="filters.round_no"><option value="">全部</option>
        <option v-for="number in 4" :key="number" :value="String(number)">第 {{number}} 轮</option></select></label>
      <label>记录类型<select v-model="filters.node_kind"><option value="">全部</option>
        <option v-for="(label,key) in nodeKinds" :key="key" :value="key">{{label}}</option></select></label>
      <label>适用状态<select v-model="filters.validity_state"><option value="">全部</option>
        <option v-for="(label,key) in statuses" :key="key" :value="key">{{label}}</option></select></label>
    </div>
    <p v-if="error" role="alert">{{error}} <button type="button" @click="load(!!nodes.length)">重试</button></p>
    <p v-else-if="!busy&&!nodes.length">当前条件下没有工程记录。</p>
    <ol class="timeline-nodes">
      <li v-for="node in nodes" :key="node.node_id" :id="'timeline-'+node.node_id" tabindex="-1">
        <header><h3>{{node.source_locator?.title||nodeKinds[node.node_kind]||node.node_kind}}</h3>
          <span class="timeline-status" :data-validity="node.validity_state">{{statuses[node.validity_state]}}</span>
        </header>
        <p class="timeline-meta">
          <span v-if="node.round_no">教学第 {{node.round_no}} 轮</span>
          <span v-if="node.iteration_number">工程迭代 {{node.iteration_number}}</span>
          <span v-if="node.stage">{{stages[node.stage]||node.stage}}</span>
          <time :datetime="node.created_at">{{formatDateTime(node.created_at)}}</time>
        </p>
        <p v-if="node.invalidation_reason">{{node.invalidation_reason}}</p>
        <code v-if="node.version_or_hash">{{node.version_or_hash}}</code>
        <div class="timeline-actions">
          <el-button link type="primary" @click="emit('navigate',node)">查看来源</el-button>
          <el-button v-for="(citation,index) in node.source_locator?.citations" :key="index"
              link type="primary" @click="emit('navigate',node,citation)">{{referenceText(citation)}}</el-button>
        </div>
        <details v-if="node.upstream_node_ids.length">
          <summary>上游依据</summary>
          <ul><li v-for="id in node.upstream_node_ids" :key="id">
            <template v-if="nodes.find(item=>item.node_id===id)">
              <button type="button" @click="showUpstream(nodes.find(item=>item.node_id===id)!)">
                {{nodes.find(item=>item.node_id===id)?.source_locator?.title||id}}
              </button>
            </template>
            <code v-else>{{id}}</code>
          </li></ul>
        </details>
      </li>
    </ol>
    <el-button v-if="cursor" :loading="busy" @click="load(true)">加载更早记录</el-button>
  </section>
</template>

<style scoped>
.learning-timeline { display:grid; gap:1rem; }
.timeline-filters,.timeline-actions,.timeline-meta { display:flex; flex-wrap:wrap; gap:.75rem; }
.timeline-filters label { display:grid; gap:.35rem; }
.timeline-filters select { min-height:2rem; padding:.2rem .6rem; color:inherit; background:var(--if-surface-secondary); }
.timeline-nodes { display:grid; gap:1rem; margin:0; padding:0; list-style:none; }
.timeline-nodes>li { padding:1rem; border:1px solid var(--if-border-default); border-radius:.5rem; min-width:0; }
.timeline-nodes header { display:flex; align-items:start; justify-content:space-between; gap:.65rem; }
.timeline-nodes h3,.timeline-meta { margin:.25rem 0 .5rem; }
.timeline-meta { color:var(--if-text-secondary); }
.timeline-status { white-space:nowrap; }
.timeline-nodes code { overflow-wrap:anywhere; }
.timeline-nodes li:focus-visible { outline:2px solid currentColor; outline-offset:2px; }
</style>
