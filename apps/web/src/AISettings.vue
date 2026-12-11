<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { readApiResponse } from './apiResponse'

type Provider = { id: string; name: string; models: string[]; default_model: string }
type Settings = { enabled: boolean; provider: string; model: string; has_key: boolean; endpoint?: string }
type Draft = Omit<Settings, 'has_key'> & { api_key: string }
const props = defineProps<{ project?: { id: string; name: string }; draft: Draft }>()
const emit = defineEmits<{ saved: [id: string, settings: Settings]; prepared: [draft: Draft] }>()
const open = defineModel<boolean>({ default: false })
const providers = ref<Provider[]>([])
const stored = ref<Settings>()
const form = ref<Draft>({ ...props.draft })
const loading = ref(false)
const loaded = ref(false)
const action = ref<'test' | 'save' | ''>('')
const feedback = ref('')
const error = ref('')
const projectPath = computed(() => props.project ? '/projects/' + props.project.id + '/ai' : '')
const models = computed(() => providers.value.find(item => item.id === form.value.provider)?.models ?? [])
function endpointIdentity(value = '') {
  try {
    const url = new URL(value.trim())
    const host = url.hostname.toLowerCase().replace(/\.$/, '')
    if (!['http:','https:'].includes(url.protocol) || host === 'localhost' || /^127\./.test(host) || host === '[::1]' || host.startsWith('[::ffff:7f') || url.username || url.password || url.search || url.hash) return ''
    url.hostname = host
    const normalizedPath = url.pathname.replace(/\/+$/, '')
    if (normalizedPath.endsWith('/v1')) url.pathname = normalizedPath + '/chat/completions'
    return url.href
  } catch { return '' }
}
const remote = computed(() => form.value.provider === 'openai_compatible')
const validEndpoint = computed(() => !remote.value || !!endpointIdentity(form.value.endpoint))
const reuseKey = computed(() => stored.value?.has_key && stored.value.provider === form.value.provider &&
  (!remote.value || (!!endpointIdentity(stored.value.endpoint) && endpointIdentity(stored.value.endpoint) === endpointIdentity(form.value.endpoint))))
const canConnect = computed(() => validEndpoint.value && form.value.model.trim() && (form.value.api_key.trim().length >= 8 || (!form.value.api_key.trim() && reuseKey.value)))
const canSave = computed(() => form.value.model.trim() && (!form.value.enabled || canConnect.value))
let generation = 0

async function request(path: string, method = 'GET', body?: unknown) {
  return readApiResponse(await fetch('/api' + path, {
    method, headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  }))
}

watch([open, () => props.project?.id], async ([visible]) => {
  const current = ++generation
  if (!visible) {
    form.value.api_key = ''
    return
  }
  loading.value = true
  action.value = ''
  loaded.value = false
  error.value = ''
  feedback.value = ''
  stored.value = undefined
  form.value = { ...props.draft }
  try {
    const [catalog, settings] = await Promise.all([
      request('/ai/providers'),
      projectPath.value ? request(projectPath.value) : Promise.resolve(undefined),
    ])
    if (current !== generation) return
    providers.value = catalog
    if (settings) {
      stored.value = settings
      form.value = { enabled: settings.enabled, provider: settings.provider, model: settings.model, endpoint: settings.endpoint || '', api_key: '' }
    }
    loaded.value = true
  } catch (cause) {
    if (current === generation) error.value = cause instanceof Error ? cause.message : '读取 AI 接口配置失败。'
  } finally {
    if (current === generation) loading.value = false
  }
})

function changeProvider() {
  form.value.model = providers.value.find(item => item.id === form.value.provider)?.default_model ?? ''
  form.value.api_key = ''
  form.value.endpoint = ''
}

watch(form, () => { feedback.value = ''; error.value = '' }, { deep: true, flush: 'sync' })

async function submit(kind: 'test' | 'save') {
  const current = generation
  feedback.value = ''
  error.value = ''
  action.value = kind
  const path = projectPath.value
  const projectId = props.project?.id
  const draft = { ...form.value, model: form.value.model.trim(), api_key: form.value.api_key.trim() }
  const { provider, model, api_key, endpoint = '' } = draft
  try {
    if (kind === 'test') {
      await request(path ? path + '/test' : '/ai/test', 'POST', { provider, model, endpoint, api_key: api_key || undefined })
      if (current !== generation) return
      feedback.value = '连接成功'
    } else {
      if (path && projectId) {
        const settings = await request(path, 'PUT', { enabled: draft.enabled, provider, model, endpoint, api_key: api_key || undefined })
        if (current !== generation) return
        emit('saved', projectId, settings)
      } else {
        emit('prepared', { ...draft, api_key: draft.enabled ? api_key : '' })
      }
      open.value = false
    }
  } catch (cause) {
    if (current === generation) error.value = cause instanceof Error ? cause.message : 'AI 接口操作失败。'
  } finally {
    if (current === generation) action.value = ''
  }
}
</script>

<template>
  <el-dialog v-model="open" title="AI 接口" width="min(590px, 94vw)" class="ai-settings-dialog"
    :close-on-click-modal="false" :close-on-press-escape="!action && !loading" :show-close="!action && !loading">
    <div class="ai-settings-heading">
      <span class="workspace-ai-mark" aria-hidden="true">AI</span>
      <div>
        <strong>{{ project?.name || '新项目设置' }}</strong>
        <p>{{ project ? '为当前项目启用候选生成，可随时暂停。' : '测试接口或把设置带入下一次新建项目。' }}</p>
      </div>
    </div>
    <el-form label-position="top" v-loading="loading" :disabled="!loaded || !!action">
      <el-form-item label="服务商">
        <el-select v-model="form.provider" aria-label="服务商" @change="changeProvider">
          <el-option v-for="item in providers" :key="item.id" :value="item.id" :label="item.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="模型 ID">
        <el-input v-model="form.model" aria-label="模型 ID" list="intentflow-provider-models" maxlength="200" />
        <datalist id="intentflow-provider-models"><option v-for="model in models" :key="model" :value="model" /></datalist>
      </el-form-item>
      <el-form-item v-if="remote" label="服务地址">
        <el-input v-model="form.endpoint" aria-label="服务地址" placeholder="https://api.example.com/v1" />
        <p v-if="form.endpoint?.trim() && !validEndpoint" role="alert" class="ai-settings-error">请填写有效的远程 HTTP/HTTPS 服务地址；本地回环模型连接已不再支持。</p>
      </el-form-item>
      <el-form-item label="接口密钥">
        <el-input v-model="form.api_key" aria-label="接口密钥" type="password" show-password autocomplete="new-password"
          :placeholder="reuseKey ? '留空继续使用已保存密钥' : '粘贴服务商提供的 API Key'" />
      </el-form-item>
      <label class="ai-settings-switch">
        <input v-model="form.enabled" type="checkbox" role="switch" aria-label="启用智能辅助" :disabled="!loaded || !!action">
        <span>启用智能辅助</span>
        <small>{{ form.enabled ? '待人工审阅的候选' : '手工模式' }}</small>
      </label>
    </el-form>
    <p class="ai-settings-note">测试连接只发送一条测试请求。项目密钥保存在本机。</p>
    <p v-if="error" class="ai-settings-error" role="alert">{{ error }}</p>
    <p v-if="feedback" class="success-text" role="status">{{ feedback }}</p>
    <template #footer>
      <el-button :loading="action === 'test'" :disabled="!loaded || !!action || !canConnect" @click="submit('test')">测试连接</el-button>
      <el-button type="primary" :loading="action === 'save'" :disabled="!loaded || !!action || !canSave" @click="submit('save')">
        {{ project ? '保存项目设置' : '带入新建项目' }}
      </el-button>
    </template>
  </el-dialog>
</template>
