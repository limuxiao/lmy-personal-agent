<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import type { ChatMessage, ConversationSummary } from './api/chat'
import {
  createConversation,
  fetchHealth,
  listConversations,
  listMessages,
  streamChat,
} from './api/chat'

const conversations = ref<ConversationSummary[]>([])
const activeConversationId = ref<number | null>(null)
const messages = ref<ChatMessage[]>([])
const input = ref('')
const sending = ref(false)
const error = ref<string | null>(null)
const serverOk = ref<boolean | null>(null)
const deepseekReady = ref<boolean | null>(null)

const title = computed(() => {
  if (activeConversationId.value == null) return '新对话'
  return conversations.value.find((c) => c.id === activeConversationId.value)?.title ?? '对话'
})

async function refreshConversations() {
  conversations.value = await listConversations()
}

async function ping() {
  try {
    const h = await fetchHealth()
    serverOk.value = h.status === 'ok'
    deepseekReady.value = h.deepseek_configured
    error.value = null
  } catch (e) {
    serverOk.value = false
    deepseekReady.value = false
    error.value = e instanceof Error ? e.message : String(e)
  }
}

async function startNewChat() {
  activeConversationId.value = null
  messages.value = []
  input.value = ''
  error.value = null
}

async function selectConversation(id: number) {
  activeConversationId.value = id
  messages.value = await listMessages(id)
  input.value = ''
  error.value = null
}

async function ensureConversation(): Promise<number> {
  if (activeConversationId.value != null) return activeConversationId.value
  const conv = await createConversation()
  conversations.value.unshift(conv)
  activeConversationId.value = conv.id
  return conv.id
}

async function send() {
  const text = input.value.trim()
  if (!text || sending.value) return

  error.value = null
  sending.value = true
  input.value = ''

  const userMsg: ChatMessage = { role: 'user', content: text }
  messages.value = [...messages.value, userMsg, { role: 'assistant', content: '' }]

  const assistantIndex = messages.value.length - 1
  const toSend = messages.value.slice(0, assistantIndex)

  try {
    const convId = await ensureConversation()

    const { ok } = await streamChat(
      toSend,
      convId,
      (delta) => {
        const cur = messages.value[assistantIndex]
        if (cur) cur.content += delta
      },
      (msg) => {
        error.value = msg
      },
    )

    if (!ok) {
      messages.value = messages.value.slice(0, -2)
      return
    }

    const empty = !messages.value[assistantIndex]?.content.trim()
    if (empty) {
      messages.value = messages.value.slice(0, -1)
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
    messages.value = messages.value.slice(0, -2)
  } finally {
    sending.value = false
    await refreshConversations()
    await ping()
  }
}

onMounted(async () => {
  await ping()
  try {
    await refreshConversations()
  } catch {
    /* ping 已展示错误 */
  }
})
</script>

<template>
  <div class="layout">
    <aside class="sidebar">
      <div class="brand">个人 AI 聊天</div>
      <button type="button" class="new-btn" @click="startNewChat">新对话</button>
      <ul class="conv-list">
        <li v-for="c in conversations" :key="c.id">
          <button
            type="button"
            class="conv-item"
            :class="{ active: c.id === activeConversationId }"
            @click="selectConversation(c.id)"
          >
            {{ c.title }}
          </button>
        </li>
      </ul>
    </aside>

    <main class="main">
      <header class="top">
        <h1 class="topic">{{ title }}</h1>
        <div class="status" v-if="serverOk !== null">
          <span :class="serverOk ? 'dot ok' : 'dot bad'" />
          <span class="muted">服务 {{ serverOk ? '在线' : '离线' }}</span>
          <template v-if="serverOk">
            <span class="sep">·</span>
            <span class="muted">DeepSeek {{ deepseekReady ? '已配置' : '未配置' }}</span>
          </template>
        </div>
      </header>

      <div class="scroll">
        <div v-if="messages.length === 0" class="empty">开始对话，或从左侧选择历史记录。</div>
        <article
          v-for="(m, idx) in messages"
          :key="idx"
          class="bubble"
          :data-role="m.role"
        >
          <div class="role-label">{{ m.role === 'user' ? '你' : m.role === 'assistant' ? '助手' : '系统' }}</div>
          <pre class="content">{{ m.content }}</pre>
        </article>
      </div>

      <p v-if="error" class="error">{{ error }}</p>

      <footer class="composer">
        <textarea
          v-model="input"
          rows="3"
          class="input"
          placeholder="输入消息，Enter 发送，Shift+Enter 换行"
          :disabled="sending"
          @keydown.enter.exact.prevent="send"
        />
        <button type="button" class="send" :disabled="sending || !input.trim()" @click="send">
          {{ sending ? '发送中…' : '发送' }}
        </button>
      </footer>
    </main>
  </div>
</template>

<style scoped>
.layout {
  display: grid;
  grid-template-columns: 260px 1fr;
  min-height: 100vh;
}

.sidebar {
  border-right: 1px solid var(--border);
  padding: 16px 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: var(--bg);
}

.brand {
  font-weight: 600;
  color: var(--text-h);
  font-size: 15px;
}

.new-btn {
  border: 1px solid var(--border);
  background: var(--accent-bg);
  color: var(--text-h);
  border-radius: 8px;
  padding: 8px 12px;
  cursor: pointer;
  font: inherit;
}

.new-btn:hover {
  border-color: var(--accent-border);
}

.conv-list {
  list-style: none;
  margin: 0;
  padding: 0;
  overflow: auto;
  flex: 1;
}

.conv-item {
  width: 100%;
  text-align: left;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text);
  border-radius: 8px;
  padding: 8px 10px;
  margin-bottom: 4px;
  cursor: pointer;
  font: inherit;
}

.conv-item:hover {
  background: var(--social-bg);
}

.conv-item.active {
  border-color: var(--accent-border);
  background: var(--accent-bg);
  color: var(--text-h);
}

.main {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: var(--bg);
}

.top {
  padding: 16px 20px 8px;
  border-bottom: 1px solid var(--border);
}

.topic {
  margin: 0 0 6px;
  font-size: 18px;
}

.status {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.dot.ok {
  background: #22c55e;
}

.dot.bad {
  background: #ef4444;
}

.muted {
  color: var(--text);
}

.sep {
  opacity: 0.5;
}

.scroll {
  flex: 1;
  overflow: auto;
  padding: 16px 20px 120px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.empty {
  color: var(--text);
  font-size: 14px;
  margin-top: 24px;
  text-align: center;
}

.bubble {
  align-self: flex-start;
  max-width: min(720px, 100%);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--code-bg);
}

.bubble[data-role='user'] {
  align-self: flex-end;
  background: var(--accent-bg);
  border-color: var(--accent-border);
}

.role-label {
  font-size: 12px;
  color: var(--text);
  margin-bottom: 6px;
}

.content {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: var(--sans);
  font-size: 15px;
  line-height: 1.5;
  color: var(--text-h);
}

.error {
  color: #b91c1c;
  padding: 0 20px;
  margin: 0 0 8px;
  font-size: 14px;
}

.composer {
  position: sticky;
  bottom: 0;
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 10px;
  padding: 12px 16px 16px;
  border-top: 1px solid var(--border);
  background: color-mix(in srgb, var(--bg) 92%, transparent);
  backdrop-filter: blur(6px);
}

.input {
  resize: vertical;
  min-height: 72px;
  border-radius: 10px;
  border: 1px solid var(--border);
  padding: 10px 12px;
  font: inherit;
  color: var(--text-h);
  background: var(--bg);
}

.input:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 1px;
}

.send {
  align-self: end;
  border-radius: 10px;
  border: 1px solid var(--accent-border);
  background: var(--accent-bg);
  color: var(--text-h);
  padding: 10px 16px;
  cursor: pointer;
  font: inherit;
}

.send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@media (max-width: 768px) {
  .layout {
    grid-template-columns: 1fr;
  }

  .sidebar {
    border-right: none;
    border-bottom: 1px solid var(--border);
    max-height: 40vh;
  }
}
</style>
