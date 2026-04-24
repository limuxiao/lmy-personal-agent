export type Role = 'user' | 'assistant' | 'system'

export interface ChatMessage {
  role: Role
  content: string
}

export interface ConversationSummary {
  id: number
  title: string
}

export async function fetchHealth(): Promise<{ status: string; deepseek_configured: boolean }> {
  const res = await fetch('/api/health')
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function listConversations(): Promise<ConversationSummary[]> {
  const res = await fetch('/api/conversations')
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function createConversation(title?: string): Promise<ConversationSummary> {
  const res = await fetch('/api/conversations', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title: title ?? null }),
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function listMessages(conversationId: number): Promise<ChatMessage[]> {
  const res = await fetch(`/api/conversations/${conversationId}/messages`)
  if (!res.ok) throw new Error(await res.text())
  const rows: { role: string; content: string }[] = await res.json()
  return rows.map((r) => ({ role: r.role as Role, content: r.content }))
}

export interface StreamChatResult {
  ok: boolean
}

/**
 * 调用服务端流式接口，将模型增量写入 onDelta。
 */
export async function streamChat(
  messages: ChatMessage[],
  conversationId: number | null,
  onDelta: (text: string) => void,
  onError: (message: string) => void,
): Promise<StreamChatResult> {
  const res = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      messages: messages.map((m) => ({ role: m.role, content: m.content })),
      conversation_id: conversationId,
    }),
  })

  if (!res.ok || !res.body) {
    onError(await res.text())
    return { ok: false }
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''

  const handleLine = (line: string): boolean => {
    if (!line.startsWith('data:')) return false
    const data = line.slice(5).trimStart()
    if (data === '[DONE]') return false
    try {
      const json = JSON.parse(data) as Record<string, unknown>
      if (Array.isArray(json.choices)) {
        const delta = (json.choices[0] as { delta?: { content?: string } } | undefined)?.delta
        const piece = delta?.content
        if (typeof piece === 'string' && piece) onDelta(piece)
        return false
      }
      if ('error' in json || 'detail' in json) {
        onError(String(json.detail ?? json.error ?? '请求失败'))
        return true
      }
    } catch {
      /* 忽略不完整 JSON */
    }
    return false
  }

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const blocks = buf.split('\n\n')
    buf = blocks.pop() ?? ''
    for (const block of blocks) {
      for (const line of block.split('\n')) {
        const trimmed = line.trimEnd()
        if (!trimmed) continue
        if (handleLine(trimmed)) return { ok: false }
      }
    }
  }

  return { ok: true }
}
