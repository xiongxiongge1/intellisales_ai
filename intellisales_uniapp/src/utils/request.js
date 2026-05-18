const DEFAULT_TIMEOUT = 30000
const LLM_WORKFLOW_TIMEOUT = 90000
const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8001/api/v1'

function normalizeBaseUrl(baseUrl) {
  if (!baseUrl) {
    return DEFAULT_API_BASE_URL
  }

  // 开发阶段如果本地缓存仍然保存 8000，自动迁移到当前后端实际监听的 8001。
  if (baseUrl.indexOf('127.0.0.1:8000/api/v1') > -1 || baseUrl.indexOf('localhost:8000/api/v1') > -1) {
    const migratedUrl = baseUrl.replace(':8000/api/v1', ':8001/api/v1')
    uni.setStorageSync('apiBaseUrl', migratedUrl)
    return migratedUrl
  }

  return baseUrl
}

export function getBaseUrl() {
  return normalizeBaseUrl(uni.getStorageSync('apiBaseUrl'))
}

function getCommonHeaders(extraHeader) {
  // 当前还没有登录系统，先用本地缓存里的用户信息标记调用人，方便后端日志追踪。
  const userId = uni.getStorageSync('currentUserId') || 'dev-sales-user'
  const userName = uni.getStorageSync('currentUserName') || 'dev-sales-user'
  return {
    Authorization: uni.getStorageSync('token') || '',
    'X-User-Id': userId,
    'X-User-Name': encodeURIComponent(userName),
    ...(extraHeader || {})
  }
}

// 统一解析 Python 后端的标准响应：{ code, message, data }。
function parseBackendBody(response) {
  const body = typeof response.data === 'string' ? JSON.parse(response.data || '{}') : (response.data || {})
  if (response.statusCode >= 200 && response.statusCode < 300 && body.code === 0) {
    return body.data
  }
  throw body
}

// 普通 JSON 接口统一使用 uni.request。
export function request(options) {
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${getBaseUrl()}${options.url}`,
      method: options.method || 'GET',
      data: options.data || {},
      header: {
        'Content-Type': 'application/json',
        ...getCommonHeaders(options.header)
      },
      timeout: options.timeout || DEFAULT_TIMEOUT,
      success: (response) => {
        try {
          resolve(parseBackendBody(response))
        } catch (error) {
          reject(error)
        }
      },
      fail: (error) => {
        reject(error)
      }
    })
  })
}

// 文件上传必须使用 uni.uploadFile，因为本地录音文件路径不能直接通过 uni.request 发送。
export function uploadFile(options) {
  return new Promise((resolve, reject) => {
    uni.uploadFile({
      url: `${getBaseUrl()}${options.url}`,
      filePath: options.filePath,
      name: options.name || 'file',
      formData: options.formData || {},
      header: getCommonHeaders(options.header),
      timeout: options.timeout || DEFAULT_TIMEOUT,
      success: (response) => {
        try {
          resolve(parseBackendBody(response))
        } catch (error) {
          reject(error)
        }
      },
      fail: (error) => {
        reject(error)
      }
    })
  })
}

export function createAiEntrySession(data) {
  return request({
    url: '/ai-entry/sessions',
    method: 'POST',
    data
  })
}

export function sendTextMessage(text, conversationId) {
  // 文字消息会触发大模型意图识别，线索草稿解析可能超过 30 秒，因此单独放宽超时。
  return request({
    url: '/assistant/messages/text',
    method: 'POST',
    timeout: LLM_WORKFLOW_TIMEOUT,
    data: {
      text,
      clientMessageId: `miniapp_text_${Date.now()}`,
      conversationId,
      scene: 'crm_assistant'
    }
  })
}

export function sendVoiceFileMessage(filePath, durationMs, conversationId) {
  // 小程序语音走一站式接口：上传录音文件，后端保存、转码并调用腾讯云 ASR。
  return uploadFile({
    url: '/assistant/messages/voice-file',
    filePath,
    formData: {
      clientMessageId: `miniapp_voice_${Date.now()}`,
      durationMs: String(durationMs || 0),
      format: 'mp3',
      conversationId,
      scene: 'crm_assistant'
    }
  })
}

export function sendVoiceTranscribeFileMessage(filePath, durationMs, conversationId) {
  // 仅执行语音识别，不等待大模型或数据库查询，方便前端先展示转文字结果。
  return uploadFile({
    url: '/assistant/messages/voice-transcribe-file',
    filePath,
    formData: {
      clientMessageId: `miniapp_voice_transcribe_${Date.now()}`,
      durationMs: String(durationMs || 0),
      format: 'mp3',
      conversationId,
      scene: 'crm_assistant'
    }
  })
}

export function confirmCustomerCreate(data) {
  // 用户在确认卡片点击“确认执行”后，才调用新增客户写库接口。
  return request({
    url: '/assistant/workflow/customer/create/confirm',
    method: 'POST',
    data
  })
}

export function confirmLeadCreate(data) {
  // 用户在确认卡片点击“确认执行”后，才调用新增线索接口并转发到 Java CRM。
  return request({
    url: '/assistant/workflow/lead/create/confirm',
    method: 'POST',
    data
  })
}

export function confirmFollowupCreate(data) {
  // 用户在确认卡片点击“确认执行”后，才调用新增跟进记录接口并转发到 Java CRM。
  return request({
    url: '/assistant/workflow/followup/create/confirm',
    method: 'POST',
    data
  })
}

export function confirmContactCreate(data) {
  // 用户在确认卡片点击“确认执行”后，才调用新增联系人接口并转发到 Java CRM。
  return request({
    url: '/assistant/workflow/contact/create/confirm',
    method: 'POST',
    data
  })
}

export function confirmLeadTransition(data) {
  // 用户确认线索转化草稿后，后端会做幂等校验并转发到 Java CRM 线索转化接口。
  return request({
    url: '/assistant/workflow/lead/transition/confirm',
    method: 'POST',
    data
  })
}

export function clearAssistantWorkflow(conversationId, reason) {
  return request({
    url: '/assistant/workflow/cancel',
    method: 'POST',
    data: {
      conversationId,
      reason: reason || 'miniapp_clear_workflow'
    }
  })
}
