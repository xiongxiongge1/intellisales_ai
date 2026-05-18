<template>
  <view class="page">
    <view class="topbar">
      <view class="brand-block">
        <text class="brand">IntelliSales AI</text>
        <text class="brand-sub">用一句话维护 CRM</text>
      </view>
      <text class="mode-badge">对话模式</text>
    </view>

    <scroll-view class="chat" scroll-y :scroll-into-view="scrollIntoView">
      <view
        v-for="message in messages"
        :id="message.id"
        :key="message.id"
        :class="['message-row', message.role === 'user' ? 'user-row' : 'ai-row']"
      >
        <view :class="['bubble', message.role === 'user' ? 'user-bubble' : 'ai-bubble']">
          <text v-if="message.role === 'assistant'" class="bubble-name">AI 助手</text>
          <view v-if="message.type === 'voice'" class="voice-message" @click="playVoiceMessage(message)">
            <view class="voice-mini-icon">
              <view class="voice-mini-line one"></view>
              <view class="voice-mini-line two"></view>
              <view class="voice-mini-line three"></view>
            </view>
            <text class="voice-message-text">
              {{ playingVoiceId === message.id ? '播放中' : message.durationText }}
            </text>
          </view>
          <text v-else class="bubble-text">{{ message.content }}</text>
          <text v-if="message.status" class="message-status">{{ message.status }}</text>
          <view v-if="message.type === 'voice' && message.transcriptText" class="voice-transcript">
            <text class="voice-transcript-text">{{ message.transcriptText }}</text>
          </view>
          <view v-if="message.intent" class="intent-line">
            <text class="intent-chip">{{ message.intent }}</text>
            <text class="intent-note">{{ message.intentNote }}</text>
          </view>
          <view v-if="message.submittedDraft" class="submitted-card">
            <button class="submitted-head" @click="toggleSubmittedDraft(message.id)">
              <view>
                <text class="submitted-title">{{ message.submittedDraft.title }}</text>
                <text class="submitted-sub">{{ message.submittedDraft.subtitle }}</text>
              </view>
              <text class="submitted-toggle">
                {{ message.submittedDraft.expanded ? '收起' : '查看' }}
              </text>
            </button>
            <view class="submitted-summary">
              <view
                v-for="item in message.submittedDraft.summary"
                :key="item.label"
                class="submitted-summary-item"
              >
                <text class="submitted-summary-label">{{ item.label }}</text>
                <text class="submitted-summary-value">{{ item.value }}</text>
              </view>
            </view>
            <view v-if="message.submittedDraft.expanded" class="submitted-detail">
              <view
                v-for="item in message.submittedDraft.details"
                :key="item.label"
                class="submitted-detail-row"
              >
                <text class="submitted-detail-label">{{ item.label }}</text>
                <text class="submitted-detail-value">{{ item.value }}</text>
              </view>
            </view>
          </view>
          <view v-if="message.images && message.images.length" class="image-row">
            <image
              v-for="image in message.images"
              :key="image"
              class="attach-image"
              mode="aspectFill"
              :src="image"
            />
          </view>
        </view>
      </view>

      <view v-if="thinking" id="thinking" class="message-row ai-row">
        <view class="bubble ai-bubble">
          <text class="bubble-name">AI 助手</text>
          <text class="bubble-text">正在理解语义并匹配 CRM 函数...</text>
        </view>
      </view>

      <view v-if="draftVisible" id="draftCard" class="draft-card">
        <view class="draft-head">
          <view>
            <text class="draft-title">{{ draftTitle }}</text>
            <text class="draft-sub">{{ draftSubtitle }}</text>
          </view>
          <text :class="['draft-state', draftStateClass]">{{ draftState }}</text>
        </view>

        <view v-for="field in visibleDraftFields" :key="field.key" class="field-row">
          <view class="field-label-row">
            <text v-if="field.required" class="required-star">*</text>
            <text class="field-label">{{ field.label }}</text>
          </view>
          <view v-if="field.type === 'datetime'" class="datetime-row">
            <picker
              mode="date"
              :value="getDatePart(field.value)"
              @change="onDraftDateChange(field.key, $event)"
            >
              <view :class="['datetime-trigger', getDatePart(field.value) ? '' : 'select-placeholder']">
                {{ getDatePart(field.value) || '请选择日期' }}
              </view>
            </picker>
            <picker
              mode="time"
              :value="getTimePart(field.value)"
              @change="onDraftTimeChange(field.key, $event)"
            >
              <view :class="['datetime-trigger', getTimePart(field.value) ? '' : 'select-placeholder']">
                {{ getTimePart(field.value) || '请选择时间' }}
              </view>
            </picker>
          </view>
          <button
            v-else-if="isSelectField(field)"
            class="select-trigger"
            @click="toggleDraftDropdown(field.key)"
          >
            <text :class="['select-value', field.displayValue ? '' : 'select-placeholder']">
              {{ field.displayValue || field.placeholder }}
            </text>
            <text :class="['select-arrow', openedSelectKey === field.key ? 'select-arrow-open' : '']">⌄</text>
          </button>
          <input
            v-else
            class="field-input"
            :value="field.value"
            :placeholder="field.placeholder"
            @input="onDraftFieldInput(field.key, $event)"
          />
          <scroll-view
            v-if="isSelectField(field) && openedSelectKey === field.key"
            class="select-menu"
            scroll-y
          >
            <view class="select-option-list">
              <button
                v-for="option in getSelectOptions(field)"
                :key="option.id"
                :class="['select-option', field.value === option.id ? 'select-option-active' : '']"
                @click="selectDraftOption(field.key, option)"
              >
                <text class="select-option-text">{{ option.label }}</text>
                <text v-if="field.value === option.id" class="select-check">✓</text>
              </button>
            </view>
          </scroll-view>
        </view>

        <view v-if="missingFields.length" class="missing-panel">
          <text class="missing-title">还需要补充</text>
          <text class="missing-text">{{ missingFieldsText }}</text>
        </view>

        <view class="draft-actions">
          <button class="secondary-btn" @click="cancelDraft">取消</button>
          <button
            :class="['primary-btn', missingFields.length ? 'disabled-btn' : '']"
            :disabled="missingFields.length > 0"
            @click="confirmDraft"
          >
            {{ confirmText }}
          </button>
        </view>
      </view>
    </scroll-view>

    <view class="composer">
      <view v-if="recording" class="recording-panel">
        <view class="recording-mic">
          <view class="recording-mic-head"></view>
          <view class="recording-mic-stem"></view>
        </view>
        <view class="wave-row">
          <view class="wave-bar wave-one"></view>
          <view class="wave-bar wave-two"></view>
          <view class="wave-bar wave-three"></view>
          <view class="wave-bar wave-four"></view>
          <view class="wave-bar wave-five"></view>
        </view>
        <text class="recording-text">正在录音，松开发送</text>
      </view>
      <view v-if="selectedImages.length" class="selected-images">
        <view v-for="image in selectedImages" :key="image" class="selected-image-wrap">
          <image class="selected-image" mode="aspectFill" :src="image" />
        </view>
      </view>
      <view class="input-row">
        <button class="mode-btn" @click="toggleVoiceMode">
          <view v-if="voiceMode" class="keyboard-icon">
            <view class="keyboard-line"></view>
            <view class="keyboard-space"></view>
          </view>
          <view v-else class="mic-icon">
            <view class="mic-head"></view>
            <view class="mic-stem"></view>
          </view>
        </button>
        <view class="input-shell">
          <button
            v-if="voiceMode"
            :class="['voice-bar', recording ? 'recording' : '']"
            @touchstart="startVoiceRecord"
            @touchend="finishVoiceRecord"
            @click="finishVoiceRecord"
          >
            <text class="voice-bar-text">{{ recording ? '松开发送' : '按住 说话' }}</text>
          </button>
          <textarea
            v-else
            class="message-input"
            auto-height
            maxlength="500"
            :value="inputText"
            placeholder="说客户、关系、跟进计划，也可以发图片"
            @input="onInput"
          />
        </view>
        <button class="image-btn" @click="chooseImage">
          <view class="picture-icon">
            <view class="picture-sun"></view>
            <view class="picture-mountain"></view>
          </view>
        </button>
        <button class="send-btn" @click="sendMessage">发送</button>
      </view>
    </view>

    <view class="tabbar">
      <button class="tab-item active-tab" @click="openAssistant"><text class="tab-icon">AI</text><text class="tab-text">首页</text></button>
      <button class="tab-item" @click="openWorkbench"><text class="tab-icon">⌂</text><text class="tab-text">工作台</text></button>
      <button class="tab-item" @click="openCustomers"><text class="tab-icon">◇</text><text class="tab-text">客户</text></button>
      <button class="tab-item" @click="openStatistics"><text class="tab-icon">▦</text><text class="tab-text">统计</text></button>
      <button class="tab-item" @click="openMine"><text class="tab-icon">◉</text><text class="tab-text">我的</text></button>
    </view>
  </view>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'
import {
  clearAssistantWorkflow,
  confirmContactCreate,
  confirmCustomerCreate,
  confirmFollowupCreate,
  confirmLeadCreate,
  confirmLeadTransition,
  sendTextMessage,
  sendVoiceTranscribeFileMessage
} from '../../utils/request'

const inputText = ref('')
const selectedImages = ref([])
const voiceMode = ref(false)
const recording = ref(false)
const thinking = ref(false)
const scrollIntoView = ref('')
const playingVoiceId = ref('')
const draftVisible = ref(false)
const draftTitle = ref('')
const draftSubtitle = ref('')
const draftState = ref('')
const draftStateClass = ref('')
const draftFields = ref([])
const missingFields = ref([])
const pendingAction = ref('')
const pendingConfirmPayload = ref(null)
const openedSelectKey = ref('')
const conversationId = ref(getOrCreateConversationId())
let recordingStartedAt = 0
let stoppingVoiceRecord = false
let voiceAudioContext = null

function resetDraftState() {
  openedSelectKey.value = ''
  draftVisible.value = false
  draftTitle.value = ''
  draftSubtitle.value = ''
  draftState.value = ''
  draftStateClass.value = ''
  draftFields.value = []
  missingFields.value = []
  pendingAction.value = ''
  pendingConfirmPayload.value = null
}

async function clearBackendWorkflow(reason) {
  try {
    await clearAssistantWorkflow(conversationId.value, reason)
    return true
  } catch (error) {
    console.warn('clear assistant workflow failed', error)
    return false
  }
}

// 确认提交需要幂等键，避免用户连点按钮导致 Java CRM 重复新增。
function createIdempotencyKey(action) {
  return `${action}_${Date.now()}_${Math.floor(Math.random() * 100000)}`
}

function toggleSubmittedDraft(messageId) {
  messages.value = messages.value.map((message) => {
    if (message.id !== messageId || !message.submittedDraft) return message
    return {
      ...message,
      submittedDraft: {
        ...message.submittedDraft,
        expanded: !message.submittedDraft.expanded
      }
    }
  })
}

// 微信小程序录音由 RecorderManager 负责，当前统一按 mp3 格式录制后上传后端。
const recorderManager = uni.getRecorderManager ? uni.getRecorderManager() : null

if (recorderManager) {
  // 录音停止后才能拿到临时文件路径，此时再追加语音气泡并调用后端识别。
  recorderManager.onStop((result) => {
    const durationMs = Date.now() - recordingStartedAt
    stoppingVoiceRecord = false
    sendRecordedVoice(result.tempFilePath, durationMs)
  })

  recorderManager.onError(() => {
    recording.value = false
    stoppingVoiceRecord = false
    uni.showToast({ title: '录音失败，请重新尝试', icon: 'none' })
  })
}

const messages = ref([
  {
    id: 'msg-1',
    role: 'assistant',
    content: '你可以直接告诉我客户、联系人、关系、跟进计划，也可以发名片或截图。我会先理解意图，写入和修改类操作会让你确认后再执行；查询类我会直接返回结果。'
  }
])

const missingFieldsText = computed(() => missingFields.value.map((field) => field.label).join('、'))
const confirmText = computed(() => missingFields.value.length ? '补充后确认' : '确认执行')
const visibleDraftFields = computed(() => draftFields.value.filter((field) => field.visible !== false))

function getOrCreateConversationId() {
  const cachedId = uni.getStorageSync('assistantConversationId')
  if (cachedId) return cachedId
  const newId = `conv_${Date.now()}_${Math.random().toString(16).slice(2)}`
  uni.setStorageSync('assistantConversationId', newId)
  return newId
}

function onInput(event) {
  inputText.value = event.detail.value
}

function onDraftFieldInput(key, event) {
  openedSelectKey.value = ''
  draftFields.value = draftFields.value.map((field) => {
    if (field.key !== key) return field
    return { ...field, value: event.detail.value }
  })
  refreshMissingFields()
}

function onDraftDateChange(key, event) {
  updateDraftDateTimeField(key, event.detail.value, null)
}

function onDraftTimeChange(key, event) {
  updateDraftDateTimeField(key, null, event.detail.value)
}

function updateDraftDateTimeField(key, dateValue, timeValue) {
  openedSelectKey.value = ''
  draftFields.value = draftFields.value.map((field) => {
    if (field.key !== key) return field
    const currentDate = getDatePart(field.value) || getTodayDateText()
    const currentTime = getTimePart(field.value) || '09:00'
    const nextValue = `${dateValue || currentDate} ${timeValue || currentTime}:00`
    return {
      ...field,
      value: nextValue,
      displayValue: nextValue
    }
  })
  refreshMissingFields()
}

function toggleDraftDropdown(key) {
  openedSelectKey.value = openedSelectKey.value === key ? '' : key
}

function selectDraftOption(key, option) {
  if (option.id === '__empty__') return
  draftFields.value = draftFields.value.map((field) => {
    if (field.key !== key) return field
    return {
      ...field,
      value: option.id,
      displayValue: option.label
    }
  })
  syncDependentDraftFields(key, option)
  openedSelectKey.value = ''
  updateLeadConditionalRequirements(key, option)
  updateLeadTransitionConditionalRequirements(key, option)
  refreshMissingFields()
}

function syncDependentDraftFields(key, option) {
  if (pendingAction.value === 'create_followup') {
    syncFollowupDependentDraftFields(key, option)
    return
  }
  if (pendingAction.value !== 'create_contact' || key !== 'customerId') return
  draftFields.value = draftFields.value.map((field) => {
    if (field.key !== 'customerName') return field
    return {
      ...field,
      value: option.label,
      displayValue: option.label
    }
  })
}

function syncFollowupDependentDraftFields(key, option) {
  const nameKeyMap = {
    contactsId: 'contactsName',
    followupWay: 'followupWayName',
    relatedType: 'relatedTypeName',
    businessType: 'businessTypeName',
    principal: 'principalName',
    participant: 'participantName',
    priority: 'priorityName',
    state: 'stateName',
    area: 'areaName'
  }
  const nameKey = nameKeyMap[key]
  if (!nameKey) return
  const syncedKeys = key === 'area' ? ['areaName', 'allAddress'] : [nameKey]
  draftFields.value = draftFields.value.map((field) => {
    if (syncedKeys.indexOf(field.key) === -1) return field
    return {
      ...field,
      value: option.label,
      displayValue: option.label
    }
  })
}

function updateLeadConditionalRequirements(key, option) {
  if (pendingAction.value !== 'create_lead' || key !== 'source') return
  const sourceName = option.label || ''
  draftFields.value = draftFields.value.map((field) => {
    if (field.key === 'marketActivityType') {
      const visible = sourceName === '市场活动'
      return {
        ...field,
        visible,
        required: visible,
        value: visible ? field.value : '',
        displayValue: visible ? field.displayValue : ''
      }
    }
    if (field.key === 'onlineChannel') {
      const visible = sourceName === '网络营销'
      return {
        ...field,
        visible,
        required: visible,
        value: visible ? field.value : '',
        displayValue: visible ? field.displayValue : ''
      }
    }
    return field
  })
}

function chooseImage() {
  uni.chooseImage({
    count: 3,
    sizeType: ['compressed'],
    sourceType: ['album', 'camera'],
    success: (result) => {
      selectedImages.value = [...selectedImages.value, ...result.tempFilePaths].slice(0, 3)
    }
  })
}

function getRequestErrorText(error, fallbackText) {
  // 后端如果返回 FastAPI 的 detail 字段，优先展示真实原因，方便开发调试。
  if (error && typeof error.detail === 'string') {
    return error.detail
  }
  if (error && typeof error.message === 'string') {
    return error.message
  }
  return fallbackText
}

function toggleVoiceMode() {
  voiceMode.value = !voiceMode.value
  recording.value = false
}

function startVoiceRecord() {
  if (!recorderManager) {
    uni.showToast({ title: '当前环境不支持录音', icon: 'none' })
    return
  }
  recordingStartedAt = Date.now()
  stoppingVoiceRecord = false
  recording.value = true
  // 小程序端优先按 mp3 录制；开发者工具可能生成 WebM，后端会自动转成 wav 后识别。
  recorderManager.start({
    duration: 60000,
    sampleRate: 16000,
    numberOfChannels: 1,
    encodeBitRate: 48000,
    format: 'mp3'
  })
}

function finishVoiceRecord() {
  if (!voiceMode.value) return
  if (!recording.value || stoppingVoiceRecord) return
  recording.value = false
  stoppingVoiceRecord = true
  recorderManager.stop()
}

async function sendMessage() {
  const content = inputText.value.trim()
  if (!content && selectedImages.value.length === 0) {
    uni.showToast({ title: '请输入文字、语音或图片', icon: 'none' })
    return
  }
  if (!content && selectedImages.value.length > 0) {
    uni.showToast({ title: '图片接口下一步接入', icon: 'none' })
    return
  }

  appendMessage({
    role: 'user',
    content: content || '请识别图片中的客户信息',
    images: [...selectedImages.value]
  })

  inputText.value = ''
  selectedImages.value = []
  draftVisible.value = false
  thinking.value = true
  scrollToLatest('thinking')

  try {
    // 文字消息直接发给后端，当前阶段后端会原样回显。
    const response = await sendTextMessage(content, conversationId.value)
    thinking.value = false
    appendMessage({
      role: 'assistant',
      content: response.reply || response.transcript || '后端已收到文字'
    })
    handleAssistantWorkflow(response)
  } catch (error) {
    thinking.value = false
    appendMessage({
      role: 'assistant',
      content: getRequestErrorText(error, '文字发送失败，请确认 Python 后端服务已经启动。')
    })
  }
}

async function sendRecordedVoice(filePath, durationMs) {
  // 发送语音后保持语音输入模式，只有用户主动点击左侧模式按钮才切回文本。
  draftVisible.value = false
  const voiceMessageId = appendMessage({
    role: 'user',
    type: 'voice',
    localFilePath: filePath,
    durationText: formatDuration(durationMs),
    status: '识别中',
    transcriptText: '正在识别语音...'
  })

  try {
    // 先只做语音识别，拿到转文字结果后立即展示到用户语音气泡下方。
    const transcriptResponse = await sendVoiceTranscribeFileMessage(
      filePath,
      durationMs,
      conversationId.value
    )
    const transcript = transcriptResponse.transcript || ''
    updateVoiceMessageStatus(
      voiceMessageId,
      '已识别',
      transcript || '未识别到文字'
    )

    if (!transcript) {
      appendMessage({
        role: 'assistant',
        content: '这段语音没有识别到文字，请重新录制或检查麦克风权限。'
      })
      return
    }

    // 再把识别出的文字交给统一聊天入口，由后端决定查询、问答或后续 workflow。
    thinking.value = true
    scrollToLatest('thinking')
    const response = await sendTextMessage(transcript, conversationId.value)
    thinking.value = false
    appendMessage({
      role: 'assistant',
      content: response.reply || response.transcript || '后端已收到语音转文字内容。'
    })
    handleAssistantWorkflow(response)
  } catch (error) {
    thinking.value = false
    updateVoiceMessageStatus(
      voiceMessageId,
      '已识别',
      '语音已转成文字，但后续意图分析失败'
    )
    appendMessage({
      role: 'assistant',
      content: getRequestErrorText(error, '语音已识别成功，但大模型意图分析超时或失败，请稍后重试。')
    })
  }
}

function handleAssistantWorkflow(response) {
  if (!response || !response.workflow) return
  const workflow = response.workflow
  if (workflow.state && workflow.confirmPayload && workflow.confirmPayload.operation === 'create_lead') {
    showLeadDraftFromWorkflow(workflow)
    return
  }
  if (workflow.state && workflow.confirmPayload && workflow.confirmPayload.operation === 'create_followup') {
    showFollowupDraftFromWorkflow(workflow)
    return
  }
  if (workflow.state && workflow.confirmPayload && workflow.confirmPayload.operation === 'create_contact') {
    showContactDraftFromWorkflow(workflow)
    return
  }
  if (workflow.state && workflow.confirmPayload && workflow.confirmPayload.operation === 'transition_lead') {
    showLeadTransitionDraftFromWorkflow(workflow)
    return
  }
  if (workflow.state && workflow.confirmPayload && workflow.confirmPayload.operation === 'create_customer') {
    showDraftFromWorkflow(workflow)
    return
  }
  if (workflow.state === 'needs_duplicate_decision') {
    appendMessage({
      role: 'assistant',
      intent: '疑似重复客户',
      intentNote: '暂不自动写入',
      content: '系统发现疑似重复客户。下一步会做候选选择卡片，请先换一个更精确的客户名称或电话再试。'
    })
  }
}

function showLeadDraftFromWorkflow(workflow) {
  const fields = workflow.confirmPayload.fields || workflow.preview || {}
  const options = workflow.confirmPayload.options || fields.options || {}
  showDraft({
    title: '新增线索',
    subtitle: 'AI 已解析线索信息，系统选项请从下方选择',
    state: workflow.state === 'need_more_info' ? '待补充' : '待确认',
    stateClass: workflow.state === 'need_more_info' ? 'danger' : 'warn',
    action: workflow.confirmPayload.operation,
    confirmPayload: workflow.confirmPayload,
    fields: buildLeadDraftFields(fields, options)
  })
}

function showFollowupDraftFromWorkflow(workflow) {
  const fields = workflow.confirmPayload.fields || workflow.preview || {}
  const options = workflow.confirmPayload.options || workflow.preview?.options || {}
  showDraft({
    title: '新增跟进记录',
    subtitle: 'AI 已解析本次沟通内容，请核对后写入 CRM',
    state: workflow.state === 'need_more_info' ? '待补充' : '待确认',
    stateClass: workflow.state === 'need_more_info' ? 'danger' : 'warn',
    action: workflow.confirmPayload.operation,
    confirmPayload: workflow.confirmPayload,
    fields: buildFollowupDraftFields(fields, options)
  })
}

function showContactDraftFromWorkflow(workflow) {
  const fields = workflow.confirmPayload.fields || workflow.preview || {}
  const options = workflow.confirmPayload.options || workflow.preview?.options || {}
  showDraft({
    title: '新增联系人',
    subtitle: 'AI 已解析联系人信息，请核对客户和必填选项后写入 CRM',
    state: workflow.state === 'need_more_info' ? '待补充' : '待确认',
    stateClass: workflow.state === 'need_more_info' ? 'danger' : 'warn',
    action: workflow.confirmPayload.operation,
    confirmPayload: workflow.confirmPayload,
    fields: buildContactDraftFields(fields, options)
  })
}

function updateLeadTransitionConditionalRequirements(key, option) {
  if (pendingAction.value !== 'transition_lead' || key !== 'conversionTarget') return
  const requiresChance = isBusinessChanceConversionTarget(option.id)
  draftFields.value = draftFields.value.map((field) => {
    if (['businessChanceName', 'estimatedAccountBillDate', 'saleMoney'].indexOf(field.key) === -1) {
      return field
    }
    return {
      ...field,
      visible: requiresChance,
      required: field.key === 'saleMoney' ? false : requiresChance,
      value: requiresChance ? field.value : '',
      displayValue: requiresChance ? field.displayValue : ''
    }
  })
}

function showLeadTransitionDraftFromWorkflow(workflow) {
  const fields = workflow.confirmPayload.fields || workflow.preview || {}
  const options = workflow.confirmPayload.options || workflow.preview?.options || {}
  showDraft({
    title: '线索转化',
    subtitle: 'AI 已根据上一轮查询定位线索，请确认转化目标后提交 CRM',
    state: workflow.state === 'need_more_info' ? '待补充' : '待确认',
    stateClass: workflow.state === 'need_more_info' ? 'danger' : 'warn',
    action: workflow.confirmPayload.operation,
    confirmPayload: workflow.confirmPayload,
    fields: buildLeadTransitionDraftFields(fields, options)
  })
}

function showDraftFromWorkflow(workflow) {
  const fields = workflow.confirmPayload.fields || workflow.preview || {}
  const options = workflow.confirmPayload.options || workflow.preview?.options || {}
  showDraft({
    title: '新增客户信息',
    subtitle: 'AI 已解析出客户资料，请核对后写入 CRM',
    state: workflow.state === 'need_more_info' ? '待补充' : '待确认',
    stateClass: workflow.state === 'need_more_info' ? 'danger' : 'warn',
    action: workflow.confirmPayload.operation,
    confirmPayload: workflow.confirmPayload,
    fields: buildDraftFields(fields, options)
  })
}

function buildFollowupDraftFields(fields, options = {}) {
  const displayFields = fields.displayFields || [
    'contactsId',
    'followupWay',
    'principal',
    'participant',
    'followupTime',
    'state',
    'priority',
    'area',
    'detailAddress',
    'followupContent',
    'remark'
  ]
  const requiredFields = fields.requiredFields || [
    'contactsId',
    'followupWay',
    'principal',
    'followupTime',
    'state',
    'followupContent'
  ]
  const fieldConfigs = [
    { key: 'contactsId', label: '联系人', placeholder: '请选择联系人', options: normalizeDraftOptions(options.contact) },
    { key: 'followupWay', label: '跟进方式', placeholder: '请选择跟进方式', options: normalizeDraftOptions(options.followupWay) },
    { key: 'principal', label: '负责人', placeholder: '请选择负责人', options: normalizeDraftOptions(options.principal) },
    { key: 'participant', label: '参与人', placeholder: '请选择参与人', required: false, options: normalizeDraftOptions(options.participant) },
    { key: 'followupTime', label: '跟进时间', placeholder: '请选择跟进时间', type: 'datetime' },
    { key: 'state', label: '状态', placeholder: '请选择状态', options: normalizeDraftOptions(options.state) },
    { key: 'priority', label: '优先级', placeholder: '请选择优先级', options: normalizeDraftOptions(options.priority) },
    { key: 'area', label: '位置', placeholder: '请选择位置', options: normalizeDraftOptions(options.area) },
    { key: 'detailAddress', label: '详细地址', placeholder: '请输入详细地址' },
    { key: 'followupContent', label: '跟进内容', placeholder: '请输入本次沟通内容' },
    { key: 'remark', label: '备注', placeholder: '请输入备注' },
    { key: 'name', label: '主题', placeholder: '请输入跟进主题', required: false, visible: false, keepInDraft: true },
    { key: 'relatedType', label: '关联类型', placeholder: '系统字段', required: false, visible: false, keepInDraft: true, options: normalizeDraftOptions(options.relatedType) },
    { key: 'relationName', label: '关联类型对象', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'businessType', label: '业务类型', placeholder: '系统字段', required: false, visible: false, keepInDraft: true, options: normalizeDraftOptions(options.businessType) },
    { key: 'customerName', label: '客户名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'customerId', label: '客户ID', placeholder: '系统解析客户后自动带出', required: true, visible: false, keepInDraft: true },
    { key: 'contactsName', label: '联系人名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'contactName', label: '联系人', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'phone', label: '联系电话', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'nextFollowupTime', label: '下次跟进', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'followupWayName', label: '跟进方式名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'relatedTypeName', label: '关联类型名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'businessTypeName', label: '业务类型名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'principalName', label: '跟进负责人名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'participantName', label: '参与人名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'priorityName', label: '优先级名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'stateName', label: '状态名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'areaName', label: '位置名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'allAddress', label: '位置名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true }
  ]
  return fieldConfigs
    .map((field) => ({
      ...field,
      required: field.required === true || requiredFields.indexOf(field.key) > -1,
      visible: field.visible === false ? false : displayFields.indexOf(field.key) > -1
    }))
    .filter((field) => field.keepInDraft || field.visible !== false)
    .map((field) => {
      const nextField = {
        ...field,
        value: resolveDraftFieldValue(field, fields),
        displayValue: resolveDraftFieldDisplayValue(field, fields)
      }
      return coerceDraftSelectField(field, nextField)
    })
}

function buildContactDraftFields(fields, options) {
  const fieldConfigs = [
    { key: 'customerId', label: '客户', placeholder: '请选择客户', required: true, options: normalizeDraftOptions(options.customer) },
    { key: 'customerName', label: '客户名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'type', label: '联系人类型', placeholder: '请选择联系人类型', required: true, options: normalizeDraftOptions(options.contactType) },
    { key: 'name', label: '姓名', placeholder: '请输入联系人姓名', required: true },
    { key: 'phone', label: '手机', placeholder: '请输入手机号', required: true },
    { key: 'role', label: '企业组织角色', placeholder: '请选择企业组织角色', required: true, options: normalizeDraftOptions(options.role) },
    { key: 'userId', label: '所有人', placeholder: '请选择所有人', required: true, options: normalizeDraftOptions(options.owner) },
    { key: 'userName', label: '所有人名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'deptId', label: '联系人所属部门', placeholder: '请选择所属部门', required: true, options: normalizeDraftOptions(options.deptId) },
    { key: 'orgId', label: '联系人所属组织', placeholder: '请选择所属组织', required: true, options: normalizeDraftOptions(options.orgId) },
    { key: 'tel', label: '电话', placeholder: '请输入电话', required: false },
    { key: 'email', label: '电子邮箱', placeholder: '请输入邮箱', required: false },
    { key: 'department', label: '部门', placeholder: '请输入部门', required: false },
    { key: 'job', label: '职务', placeholder: '请输入职务', required: false },
    { key: 'title', label: '称谓', placeholder: '请选择称谓', required: false, options: normalizeDraftOptions(options.title) },
    { key: 'postalCode', label: '邮政编码', placeholder: '请输入邮政编码', required: false },
    { key: 'area', label: '地区', placeholder: '请选择地区', required: false, options: normalizeDraftOptions(options.area) },
    { key: 'address', label: '详细地址', placeholder: '请输入详细地址', required: false },
    { key: 'remark', label: '备注', placeholder: '请输入备注', required: false }
  ]
  return fieldConfigs
    .filter((field) => (
      field.keepInDraft ||
      field.required ||
      hasDraftValue(fields[field.key]) ||
      (field.options && field.options.length)
    ))
    .map((field) => {
      const nextField = {
        ...field,
        value: resolveDraftFieldValue(field, fields),
        displayValue: resolveDraftFieldDisplayValue(field, fields)
      }
      return coerceDraftSelectField(field, nextField)
    })
}

function buildLeadTransitionDraftFields(fields, options) {
  const conversionTarget = fields.conversionTarget || 'customer_contact'
  const requiresChance = isBusinessChanceConversionTarget(conversionTarget)
  const fieldConfigs = [
    { key: 'leadId', label: '线索ID', placeholder: '系统定位线索后自动带出', required: true, visible: false, keepInDraft: true },
    { key: 'leadName', label: '线索名称', placeholder: '系统字段', required: false, visible: false, keepInDraft: true },
    { key: 'company', label: '公司', placeholder: '请输入公司名称', required: true },
    { key: 'contactName', label: '联系人', placeholder: '请输入联系人姓名', required: true },
    { key: 'mobilePhone', label: '联系电话', placeholder: '请输入手机号或电话', required: true },
    { key: 'contactsType', label: '联系人类型', placeholder: '例如：决策人、采购负责人', required: true },
    {
      key: 'conversionTarget',
      label: '转化目标',
      placeholder: '请选择要转成什么',
      required: true,
      options: normalizeDraftOptions(options.conversionTarget)
    },
    {
      key: 'businessChanceName',
      label: '业务机会名称',
      placeholder: '转为业务机会时必填',
      required: requiresChance,
      visible: requiresChance,
      keepInDraft: true,
      clearWhenHidden: true
    },
    {
      key: 'estimatedAccountBillDate',
      label: '预计结单日期',
      placeholder: '例如：2026-06-30',
      required: requiresChance,
      visible: requiresChance,
      keepInDraft: true,
      clearWhenHidden: true
    },
    {
      key: 'saleMoney',
      label: '预计金额',
      placeholder: '请输入预计金额',
      required: false,
      visible: requiresChance,
      keepInDraft: true,
      clearWhenHidden: true
    },
    { key: 'sourceName', label: '线索来源', placeholder: '原线索来源', required: false },
    { key: 'levelName', label: '线索等级', placeholder: '原线索等级', required: false },
    { key: 'stateName', label: '线索状态', placeholder: '只有跟进中可转化', required: false },
    { key: 'ownerName', label: '负责人', placeholder: '原线索负责人', required: false },
    { key: 'remark', label: '备注', placeholder: '请输入转化备注', required: false }
  ]
  return fieldConfigs
    .filter((field) => (
      field.keepInDraft ||
      field.required ||
      hasDraftValue(fields[field.key]) ||
      (field.options && field.options.length)
    ))
    .map((field) => {
      const nextField = {
        ...field,
        value: field.key === 'conversionTarget' ? conversionTarget : resolveDraftFieldValue(field, fields),
        displayValue: field.key === 'conversionTarget'
          ? findOptionLabel(field.options, conversionTarget)
          : resolveDraftFieldDisplayValue(field, fields)
      }
      return coerceDraftSelectField(field, nextField)
    })
}

function buildLeadDraftFields(fields, options) {
  const sourceName = fields.sourceName || findOptionLabel(options.source, fields.source)
  const fieldConfigs = [
    { key: 'name', label: '姓名', placeholder: '请输入线索联系人姓名', required: true },
    { key: 'company', label: '公司', placeholder: '请输入公司名称', required: true },
    { key: 'type', label: '线索类型', placeholder: '请选择线索类型', required: true, options: options.leadType },
    { key: 'source', label: '线索来源', placeholder: '请选择线索来源', required: true, options: options.source },
    {
      key: 'marketActivityType',
      label: '活动类型',
      placeholder: '来源为市场活动时必填',
      required: sourceName === '市场活动',
      visible: sourceName === '市场活动',
      keepInDraft: true,
      clearWhenHidden: true,
      options: options.marketActivityType
    },
    {
      key: 'onlineChannel',
      label: '网络渠道',
      placeholder: '来源为网络营销时必填',
      required: sourceName === '网络营销',
      visible: sourceName === '网络营销',
      keepInDraft: true,
      clearWhenHidden: true,
      options: options.onlineChannel
    },
    { key: 'level', label: '线索等级', placeholder: '请选择线索等级', required: true, options: options.level },
    { key: 'busiType', label: '业务类别', placeholder: '请选择业务类别', required: true, options: options.busiType },
    { key: 'busiLine', label: '业务线', placeholder: '请选择业务线', required: true, options: options.busiLine },
    { key: 'theirPool', label: '所属公海', placeholder: '请选择所属公海', required: true, options: options.theirPool },
    { key: 'leadsTheirGroup', label: '线索所属部门', placeholder: '请选择线索所属部门', required: true, options: options.leadsTheirGroup },
    { key: 'leadsOrg', label: '线索所属组织', placeholder: '请选择线索所属组织', required: true, visible: false, keepInDraft: true },
    { key: 'mobilePhone', label: '手机', placeholder: '请输入手机号', required: false },
    { key: 'phone', label: '电话', placeholder: '请输入电话', required: false },
    { key: 'title', label: '称谓', placeholder: '请选择称谓', required: false, options: options.title },
    { key: 'business', label: '行业', placeholder: '请选择行业', required: false, options: options.business },
    { key: 'classification', label: '分级', placeholder: '请选择分级', required: false, options: options.classification },
    { key: 'department', label: '部门', placeholder: '请输入部门', required: false },
    { key: 'job', label: '职务', placeholder: '请输入职务', required: false },
    { key: 'email', label: '邮箱', placeholder: '请输入邮箱', required: false },
    { key: 'marketActivityName', label: '活动名称', placeholder: '请输入活动名称', required: false },
    { key: 'processingYield', label: '处理产量', placeholder: '请输入处理产量', required: true },
    { key: 'remark', label: '备注', placeholder: '请输入备注', required: false }
  ]
  return fieldConfigs
    .filter((field) => (
      field.keepInDraft ||
      field.required ||
      hasDraftValue(fields[field.key]) ||
      (field.options && field.options.length)
    ))
    .map((field) => {
      const nextField = {
        ...field,
        value: resolveDraftFieldValue(field, fields),
        displayValue: resolveDraftFieldDisplayValue(field, fields)
      }
      return coerceDraftSelectField(field, nextField)
    })
}

function hasDraftValue(value) {
  return value !== undefined && value !== null && String(value).trim() !== ''
}

function resolveDraftFieldValue(field, fields) {
  if (field.clearWhenHidden && field.visible === false) return ''
  const value = fields[field.key]
  return value === undefined || value === null ? '' : String(value)
}

function resolveDraftFieldDisplayValue(field, fields) {
  if (field.clearWhenHidden && field.visible === false) return ''
  if (field.key === 'contactsId') {
    return fields.contactsName || fields.contactName || findOptionLabel(field.options, fields[field.key])
  }
  return fields[`${field.key}Name`] || findOptionLabel(field.options, fields[field.key])
}

function findOptionLabel(options, value) {
  const matched = (options || []).find((option) => option.id === value)
  return matched ? matched.label : ''
}

function getDatePart(value) {
  const matched = String(value || '').match(/^(\d{4}-\d{2}-\d{2})/)
  return matched ? matched[1] : ''
}

function getTimePart(value) {
  const matched = String(value || '').match(/\s(\d{2}:\d{2})(?::\d{2})?$/)
  return matched ? matched[1] : ''
}

function getTodayDateText() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function normalizeDraftOptions(options) {
  return (options || []).map((option) => ({
    id: option.id || option.value,
    label: option.label || option.name || option.value || option.id
  })).filter((option) => option.id && option.label)
}

function isSelectField(field) {
  return Array.isArray(field.options)
}

function hasSelectableOptions(field) {
  return isSelectField(field) && field.options.length > 0
}

function getSelectOptions(field) {
  if (hasSelectableOptions(field)) return field.options
  return [{ id: '__empty__', label: '暂无可选项，请稍后重试或刷新元数据' }]
}

function coerceDraftSelectField(field, nextField) {
  if (!isSelectField(field)) return nextField
  if (field.visible === false && field.keepInDraft) return nextField
  const optionIds = new Set((field.options || []).map((item) => item.id))
  if (!optionIds.size && nextField.value) {
    return nextField
  }
  if (!optionIds.size || !optionIds.has(nextField.value)) {
    return {
      ...nextField,
      value: '',
      displayValue: ''
    }
  }
  return nextField
}

function isBusinessChanceConversionTarget(value) {
  return [
    'business_chance',
    'customer_business_chance',
    'customer_contact_business_chance'
  ].indexOf(value) > -1
}

function getConversionTargetLabel(value) {
  const labelMap = {
    customer: '客户',
    contact: '联系人',
    customer_contact: '客户 + 联系人',
    business_chance: '业务机会',
    customer_business_chance: '客户 + 业务机会',
    customer_contact_business_chance: '客户 + 联系人 + 业务机会'
  }
  return labelMap[value] || value || ''
}

function buildDraftFields(fields, options = {}) {
  const fieldConfigs = [
    { key: 'customerName', label: '客户名称', placeholder: '请输入客户名称', required: true },
    { key: 'customerTypeId', label: '客户类型', placeholder: '请选择客户类型', required: true, options: normalizeDraftOptions(options.customerType) },
    { key: 'customerArea', label: '客户区域', placeholder: '请选择客户区域', required: true, options: normalizeDraftOptions(options.customerArea) },
    { key: 'categoryId', label: '客户分类', placeholder: '请选择客户分类', required: true, options: normalizeDraftOptions(options.category) },
    { key: 'industry', label: '行业', placeholder: '请选择行业', required: true, options: normalizeDraftOptions(options.industry) },
    { key: 'property', label: '客户性质', placeholder: '请选择客户性质', required: true, options: normalizeDraftOptions(options.property) },
    { key: 'groupCustomerId', label: '所属公海/客户组', placeholder: '请选择所属公海或客户组', required: true, options: normalizeDraftOptions(options.groupCustomerId) },
    { key: 'deptId', label: '客户所属部门', placeholder: '请选择客户所属部门', required: true, options: normalizeDraftOptions(options.deptId) },
    { key: 'customerOrg', label: '客户所属组织', placeholder: '请选择客户所属组织', required: true, options: normalizeDraftOptions(options.customerOrg) },
    { key: 'positioning', label: '客户定位', placeholder: '请选择客户定位', required: true, options: normalizeDraftOptions(options.positioning) },
    { key: 'customerRating', label: '客户评级', placeholder: '请选择客户评级', required: true, options: normalizeDraftOptions(options.customerRating) },
    { key: 'phone', label: '手机', placeholder: '请输入手机号', required: false },
    { key: 'tel', label: '电话', placeholder: '请输入固定电话', required: false },
    { key: 'email', label: '邮箱', placeholder: '请输入邮箱', required: false },
    { key: 'uniformCreditCode', label: '统一社会信用代码', placeholder: '请输入统一社会信用代码', required: false },
    { key: 'remark', label: '备注', placeholder: '请输入备注', required: false },
    { key: 'intentionProduct', label: '意向产品', placeholder: '请输入意向产品', required: false },
    { key: 'briefIntroduction', label: '客户简介', placeholder: '请输入客户简介', required: false }
  ]
  return fieldConfigs
    .filter((field) => (
      field.keepInDraft ||
      field.required ||
      hasDraftValue(fields[field.key]) ||
      (field.options && field.options.length)
    ))
    .map((field) => {
      const nextField = {
        ...field,
        value: resolveDraftFieldValue(field, fields),
        displayValue: resolveDraftFieldDisplayValue(field, fields)
      }
      return coerceDraftSelectField(field, nextField)
    })
}

function updateVoiceMessageStatus(messageId, status, transcriptText) {
  const target = messages.value.find((message) => message.id === messageId)
  if (target) {
    target.status = status
    target.transcriptText = transcriptText
    return
  }
  for (let index = messages.value.length - 1; index >= 0; index -= 1) {
    if (messages.value[index].role === 'user' && messages.value[index].type === 'voice') {
      messages.value[index].status = status
      messages.value[index].transcriptText = transcriptText
      return
    }
  }
}

function playVoiceMessage(message) {
  if (!message.localFilePath) {
    uni.showToast({ title: '当前语音没有可播放文件', icon: 'none' })
    return
  }

  // 每次播放前销毁旧音频实例，避免多个语音同时播放。
  if (voiceAudioContext) {
    voiceAudioContext.stop()
    voiceAudioContext.destroy()
    voiceAudioContext = null
  }

  voiceAudioContext = uni.createInnerAudioContext()
  playingVoiceId.value = message.id
  voiceAudioContext.src = message.localFilePath
  voiceAudioContext.onEnded(() => {
    playingVoiceId.value = ''
  })
  voiceAudioContext.onError(() => {
    playingVoiceId.value = ''
    uni.showToast({ title: '语音播放失败，请在真机或开发者工具中重试', icon: 'none' })
  })
  voiceAudioContext.play()
}

function formatDuration(durationMs) {
  const seconds = Math.max(1, Math.round((durationMs || 0) / 1000))
  return `${seconds}''`
}

function handleMockAiResponse(content) {
  const normalized = content || '图片识别'

  if (normalized.includes('查') || normalized.includes('统计') || normalized.includes('多少') || normalized.includes('客户有哪些')) {
    appendMessage({
      role: 'assistant',
      intent: '查询客户关系',
      intentNote: '查询类操作无需确认',
      content: '已查询到：你名下共有 128 个客户，其中 18 个待跟进，3 个重点客户缺少关键联系人。华峰矿业最近一次保存是今天，联系人为张总，下一步是下周三报价。'
    })
    return
  }

  if (normalized.includes('改') || normalized.includes('修改') || normalized.includes('更新')) {
    showDraft({
      title: '修改客户关系',
      subtitle: 'AI 已解析到修改意图，请确认字段后执行',
      state: '待确认',
      stateClass: 'warn',
      action: 'update_customer_relation',
      fields: [
        { key: 'customerName', label: '客户名称', value: '华峰矿业', placeholder: '请输入客户名称', required: true },
        { key: 'contactName', label: '联系人', value: '张总', placeholder: '请输入联系人', required: true },
        { key: 'relationType', label: '关系类型', value: '采购负责人', placeholder: '如：决策人、采购负责人', required: true },
        { key: 'nextStep', label: '下一步', value: '下周三提醒报价', placeholder: '请输入下一步动作', required: false }
      ]
    })
    appendMessage({
      role: 'assistant',
      intent: '修改客户关系',
      intentNote: '修改类操作需要确认',
      content: '我已整理出一条关系修改草稿。请核对下方字段，确认后我再调用修改客户关系函数。'
    })
    return
  }

  if (normalized.includes('图片') || normalized.includes('名片') || normalized.includes('识别')) {
    showDraft({
      title: '新增客户与联系人',
      subtitle: '从图片/OCR 中提取，缺少职位信息',
      state: '待补充',
      stateClass: 'danger',
      action: 'create_customer_contact',
      fields: [
        { key: 'customerName', label: '客户名称', value: '智汇科技（北京）有限公司', placeholder: '请输入客户名称', required: true },
        { key: 'contactName', label: '联系人', value: '张伟', placeholder: '请输入联系人', required: true },
        { key: 'position', label: '职位', value: '', placeholder: '例如：技术总监', required: true },
        { key: 'phone', label: '手机', value: '+86 138 0013 8000', placeholder: '请输入手机号', required: true }
      ]
    })
    appendMessage({
      role: 'assistant',
      intent: '新增客户信息',
      intentNote: '信息不足，需要补充',
      content: '我从图片里提取到了客户、联系人和手机，但职位为空。请补充职位后再确认写入。'
    })
    return
  }

  showDraft({
    title: '新增客户与联系人',
    subtitle: 'AI 已解析语义，确认后写入 CRM',
    state: '待确认',
    stateClass: 'warn',
    action: 'create_customer_contact',
    fields: [
      { key: 'customerName', label: '客户名称', value: '华峰矿业', placeholder: '请输入客户名称', required: true },
      { key: 'contactName', label: '联系人', value: '张总', placeholder: '请输入联系人', required: true },
      { key: 'position', label: '职位/关系', value: '采购负责人', placeholder: '请输入职位或关系', required: true },
      { key: 'phone', label: '手机', value: '13800138000', placeholder: '请输入手机号', required: true },
      { key: 'nextStep', label: '下一步', value: '下周三提醒报价', placeholder: '请输入下一步动作', required: false }
    ]
  })
  appendMessage({
    role: 'assistant',
    intent: '新增客户信息',
    intentNote: '写入类操作需要确认',
    content: '我理解为新增客户、联系人和跟进计划。请核对下方信息，确认后我再调用新增函数。'
  })
}

function showDraft(payload) {
  openedSelectKey.value = ''
  draftTitle.value = payload.title
  draftSubtitle.value = payload.subtitle
  draftState.value = payload.state
  draftStateClass.value = payload.stateClass
  pendingAction.value = payload.action
  pendingConfirmPayload.value = payload.confirmPayload || null
  draftFields.value = payload.fields
  draftVisible.value = true
  refreshMissingFields()
  nextTick(() => scrollToLatest('draftCard'))
}

function refreshMissingFields() {
  missingFields.value = draftFields.value.filter((field) => (
    field.visible !== false && field.required && !hasDraftValue(field.value)
  ))
  if (missingFields.value.length) {
    draftState.value = '待补充'
    draftStateClass.value = 'danger'
    return
  }
  draftState.value = '待确认'
  draftStateClass.value = 'warn'
}

async function confirmDraft() {
  refreshMissingFields()
  if (missingFields.value.length) {
    appendMessage({
      role: 'assistant',
      intent: '补充缺失字段',
      intentNote: '暂不执行函数',
      content: `还缺少：${missingFieldsText.value}。补充完整后我再执行。`
    })
    return
  }

  if (pendingAction.value === 'create_customer') {
    try {
      const submittedFields = collectDraftFieldValues()
      const result = await confirmCustomerCreate({
        fields: submittedFields,
        operatorId: uni.getStorageSync('currentUserId') || 'dev-sales-user'
      })
      await clearBackendWorkflow('miniapp_customer_confirmed')
      resetDraftState()
      appendMessage({
        role: 'assistant',
        intent: '新增客户信息',
        intentNote: '已写入 CRM',
        content: `新增客户成功：${result.customerName || submittedFields.customerName}，客户ID：${result.customerId}`,
        submittedDraft: buildCancelledDraftCard(submittedFields, 'create_customer_submitted')
      })
    } catch (error) {
      appendMessage({
        role: 'assistant',
        intent: '新增客户失败',
        intentNote: '后端未写入',
        content: getRequestErrorText(error, '新增客户失败，请检查后端日志。')
      })
    }
    return
  }

  if (pendingAction.value === 'create_lead') {
    try {
      const confirmPayload = pendingConfirmPayload.value || {}
      const submittedFields = collectDraftFieldValues()
      const result = await confirmLeadCreate({
        workflowId: confirmPayload.workflowId || '',
        idempotencyKey: createIdempotencyKey('create_lead'),
        metadataVersion: confirmPayload.metadataVersion || '',
        conversationId: conversationId.value,
        fields: submittedFields,
        operatorId: uni.getStorageSync('currentUserId') || 'dev-sales-user'
      })
      await clearBackendWorkflow('miniapp_workflow_confirmed')
      resetDraftState()
      const companyName = result.company || submittedFields.company || '该公司'
      const leadId = result.leadId || 'Java 已接收'
      appendMessage({
        role: 'assistant',
        intent: '新增线索',
        intentNote: '已提交 CRM',
        content: buildLeadSuccessReply(submittedFields, leadId),
        submittedDraft: buildSubmittedLeadDraft(submittedFields, companyName, leadId)
      })
    } catch (error) {
      appendMessage({
        role: 'assistant',
        intent: '新增线索失败',
        intentNote: 'Java CRM 未写入',
        content: getRequestErrorText(error, '新增线索失败，请检查后端日志。')
      })
    }
    return
  }

  if (pendingAction.value === 'create_followup') {
    try {
      const confirmPayload = pendingConfirmPayload.value || {}
      const submittedFields = collectDraftFieldValues()
      const result = await confirmFollowupCreate({
        workflowId: confirmPayload.workflowId || '',
        idempotencyKey: createIdempotencyKey('create_followup'),
        metadataVersion: confirmPayload.metadataVersion || '',
        conversationId: conversationId.value,
        fields: submittedFields,
        operatorId: uni.getStorageSync('currentUserId') || 'dev-sales-user'
      })
      await clearBackendWorkflow('miniapp_followup_confirmed')
      resetDraftState()
      const customerName = result.customerName || submittedFields.customerName || '该客户'
      const followupId = result.followupId || 'Java 已接收'
      appendMessage({
        role: 'assistant',
        intent: '新增跟进记录',
        intentNote: '已提交 CRM',
        content: buildFollowupSuccessReply(submittedFields, customerName, followupId),
        submittedDraft: buildSubmittedFollowupDraft(submittedFields, customerName, followupId)
      })
    } catch (error) {
      appendMessage({
        role: 'assistant',
        intent: '新增跟进失败',
        intentNote: 'Java CRM 未写入',
        content: getRequestErrorText(error, '新增跟进记录失败，请检查后端日志。')
      })
    }
    return
  }

  if (pendingAction.value === 'create_contact') {
    try {
      const confirmPayload = pendingConfirmPayload.value || {}
      const submittedFields = collectDraftFieldValues()
      const result = await confirmContactCreate({
        workflowId: confirmPayload.workflowId || '',
        idempotencyKey: createIdempotencyKey('create_contact'),
        metadataVersion: confirmPayload.metadataVersion || '',
        conversationId: conversationId.value,
        fields: submittedFields,
        operatorId: uni.getStorageSync('currentUserId') || 'dev-sales-user'
      })
      await clearBackendWorkflow('miniapp_contact_confirmed')
      resetDraftState()
      const customerName = result.customerName || submittedFields.customerName || '该客户'
      const contactName = result.contactName || submittedFields.name || '该联系人'
      const contactId = result.contactId || 'Java 已接收'
      appendMessage({
        role: 'assistant',
        intent: '新增联系人',
        intentNote: '已提交 CRM',
        content: buildContactSuccessReply(submittedFields, customerName, contactName, contactId),
        submittedDraft: buildSubmittedContactDraft(submittedFields, customerName, contactName, contactId)
      })
    } catch (error) {
      appendMessage({
        role: 'assistant',
        intent: '新增联系人失败',
        intentNote: 'Java CRM 未写入',
        content: getRequestErrorText(error, '新增联系人失败，请检查后端日志。')
      })
    }
    return
  }

  if (pendingAction.value === 'transition_lead') {
    try {
      const confirmPayload = pendingConfirmPayload.value || {}
      const submittedFields = collectDraftFieldValues()
      const result = await confirmLeadTransition({
        workflowId: confirmPayload.workflowId || '',
        idempotencyKey: createIdempotencyKey('transition_lead'),
        metadataVersion: confirmPayload.metadataVersion || '',
        conversationId: conversationId.value,
        fields: submittedFields,
        operatorId: uni.getStorageSync('currentUserId') || 'dev-sales-user'
      })
      await clearBackendWorkflow('miniapp_lead_transition_confirmed')
      resetDraftState()
      const companyName = result.company || submittedFields.company || '该线索'
      const transitionId = result.transitionId || 'Java 已接收'
      appendMessage({
        role: 'assistant',
        intent: '线索转化',
        intentNote: '已提交 CRM',
        content: buildLeadTransitionSuccessReply(submittedFields, companyName, transitionId),
        submittedDraft: buildSubmittedLeadTransitionDraft(submittedFields, companyName, transitionId)
      })
    } catch (error) {
      appendMessage({
        role: 'assistant',
        intent: '线索转化失败',
        intentNote: 'Java CRM 未写入',
        content: getRequestErrorText(error, '线索转化失败，请检查后端日志。')
      })
    }
    return
  }

  const actionName = pendingAction.value === 'update_customer_relation' ? '修改客户关系' : '新增客户信息'
  uni.setStorageSync('lastAiConfirmedDraft', {
    action: pendingAction.value,
    fields: draftFields.value
  })
  draftVisible.value = false
  appendMessage({
    role: 'assistant',
    intent: actionName,
    intentNote: '已确认，可调用后端函数',
    content: `${actionName}已确认。当前前端已保存确认草稿，后端接入后这里会调用对应 Python 接口执行。`
  })
}

function collectDraftFieldValues() {
  const fields = {}
  draftFields.value.forEach((field) => {
    fields[field.key] = field.value
    if (field.displayValue) {
      fields[`${field.key}Name`] = field.displayValue
    }
  })
  const ownerField = draftFields.value.find((field) => field.key === 'userId')
  if (ownerField && ownerField.displayValue) {
    fields.userName = ownerField.displayValue
  }
  const customerField = draftFields.value.find((field) => field.key === 'customerId')
  if (customerField && customerField.displayValue) {
    fields.customerName = customerField.displayValue
  }
  if (pendingAction.value === 'create_followup') {
    const areaField = draftFields.value.find((field) => field.key === 'area')
    if (areaField && areaField.displayValue) {
      fields.area = areaField.value
      fields.areaName = areaField.displayValue
      fields.allAddress = areaField.displayValue
    }
    const contactField = draftFields.value.find((field) => field.key === 'contactsId')
    if (contactField && contactField.displayValue) {
      fields.contactsName = contactField.displayValue
      fields.contactName = contactField.displayValue
    }
  }
  return {
    ...(pendingConfirmPayload.value && pendingConfirmPayload.value.fields ? pendingConfirmPayload.value.fields : {}),
    ...fields
  }
}

function buildFollowupSuccessReply(fields, customerName, followupId) {
  const contactName = fields.contactName ? `，联系人是${fields.contactName}` : ''
  const nextPlan = fields.nextFollowupTime ? `，下次跟进时间为${fields.nextFollowupTime}` : ''
  return `好的，已经为${customerName}新增了一条跟进记录${contactName}。本次内容是：${fields.followupContent || '已记录本次沟通'}${nextPlan}。我已经提交到 CRM，跟进记录 ID：${followupId}。下面这张卡片会保留本次提交内容，之后可以点开复核。`
}

function buildContactSuccessReply(fields, customerName, contactName, contactId) {
  const roleText = fields.roleName ? `，企业组织角色是${fields.roleName}` : ''
  const phoneText = fields.phone ? `，手机号 ${fields.phone}` : ''
  return `好的，已经为${customerName}新增联系人${contactName}${phoneText}${roleText}。我已经提交到 CRM，联系人 ID：${contactId}。下面这张卡片会保留本次提交内容，之后可以点开复核。`
}

function buildSubmittedContactDraft(fields, customerName, contactName, contactId) {
  return {
    title: '已提交联系人',
    subtitle: `${customerName} · ${contactId}`,
    expanded: false,
    summary: compactSubmittedItems([
      { label: '客户', value: customerName },
      { label: '联系人', value: contactName },
      { label: '手机', value: fields.phone },
      { label: '角色', value: fields.roleName }
    ]),
    details: buildSubmittedContactDetails(fields)
  }
}

function buildSubmittedContactDetails(fields) {
  const labelMap = {
    customerName: '客户',
    typeName: '联系人类型',
    name: '姓名',
    phone: '手机',
    roleName: '企业组织角色',
    userName: '所有人',
    deptName: '联系人所属部门',
    orgName: '联系人所属组织',
    tel: '电话',
    email: '电子邮箱',
    department: '部门',
    job: '职务',
    titleName: '称谓',
    postalCode: '邮政编码',
    areaName: '地区',
    address: '详细地址',
    remark: '备注'
  }
  const orderedKeys = [
    'customerName',
    'typeName',
    'name',
    'phone',
    'roleName',
    'userName',
    'deptName',
    'orgName',
    'tel',
    'email',
    'department',
    'job',
    'titleName',
    'postalCode',
    'areaName',
    'address',
    'remark'
  ]
  return compactSubmittedItems(orderedKeys.map((key) => ({
    label: labelMap[key],
    value: fields[key]
  })))
}

function buildSubmittedFollowupDraft(fields, customerName, followupId) {
  const details = buildSubmittedFollowupDetails(fields)
  return {
    title: '已提交跟进',
    subtitle: `${customerName} · ${followupId}`,
    expanded: false,
    summary: compactSubmittedItems([
      { label: '客户', value: customerName },
      { label: '联系人', value: fields.contactName || fields.contactsName },
      { label: '跟进时间', value: fields.followupTime },
      { label: '下次跟进', value: fields.nextFollowupTime }
    ]),
    details
  }
}

function buildSubmittedFollowupDetails(fields) {
  const labelMap = {
    name: '主题',
    followupWayName: '跟进方式',
    principalName: '负责人',
    participant: '参与人',
    participantName: '参与人',
    priorityName: '优先级',
    allAddress: '位置',
    detailAddress: '详细地址',
    stateName: '状态',
    remark: '备注',
    customerName: '客户名称',
    contactName: '联系人',
    contactsName: '联系人',
    phone: '联系电话',
    followupContent: '跟进内容',
    followupTime: '跟进时间',
    nextFollowupTime: '下次跟进',
    relationTypeName: '关联类型',
    businessTypeName: '业务类型',
    followupWay: '跟进方式',
    location: '地点'
  }
  const orderedKeys = [
    'followupWayName',
    'principalName',
    'participantName',
    'participant',
    'followupTime',
    'stateName',
    'priorityName',
    'allAddress',
    'detailAddress',
    'contactName',
    'contactsName',
    'phone',
    'followupContent',
    'nextFollowupTime',
    'remark'
  ]
  return compactSubmittedItems(orderedKeys.map((key) => ({
    label: labelMap[key],
    value: fields[key]
  })))
}

function buildLeadTransitionSuccessReply(fields, companyName, transitionId) {
  const targetName = fields.conversionTargetName || getConversionTargetLabel(fields.conversionTarget) || '客户'
  const contactText = fields.contactName ? `，联系人是${fields.contactName}` : ''
  const chanceText = fields.businessChanceName ? `，业务机会为${fields.businessChanceName}` : ''
  return `好的，已经把${companyName}这条线索按“${targetName}”提交转化${contactText}${chanceText}。CRM 已接收本次操作，结果 ID：${transitionId}。下面的卡片会保留本次转化内容，之后可以点开复核。`
}

function buildSubmittedLeadTransitionDraft(fields, companyName, transitionId) {
  const details = buildSubmittedLeadTransitionDetails(fields)
  return {
    title: '已提交线索转化',
    subtitle: `${companyName} · ${transitionId}`,
    expanded: false,
    summary: compactSubmittedItems([
      { label: '公司', value: companyName },
      { label: '转化为', value: fields.conversionTargetName || getConversionTargetLabel(fields.conversionTarget) },
      { label: '联系人', value: fields.contactName },
      { label: '业务机会', value: fields.businessChanceName }
    ]),
    details
  }
}

function buildSubmittedLeadTransitionDetails(fields) {
  const labelMap = {
    leadId: '线索ID',
    company: '公司',
    contactName: '联系人',
    mobilePhone: '联系电话',
    conversionTargetName: '转化目标',
    conversionTarget: '转化目标',
    businessChanceName: '业务机会名称',
    estimatedAccountBillDate: '预计结单日期',
    saleMoney: '预计金额',
    sourceName: '线索来源',
    levelName: '线索等级',
    stateName: '线索状态',
    ownerName: '负责人',
    remark: '备注'
  }
  const orderedKeys = [
    'leadId',
    'company',
    'contactName',
    'mobilePhone',
    'conversionTargetName',
    'conversionTarget',
    'businessChanceName',
    'estimatedAccountBillDate',
    'saleMoney',
    'sourceName',
    'levelName',
    'stateName',
    'ownerName',
    'remark'
  ]
  return compactSubmittedItems(orderedKeys.map((key) => ({
    label: labelMap[key],
    value: key === 'conversionTarget' ? getConversionTargetLabel(fields[key]) : fields[key]
  })))
}

function buildLeadSuccessReply(fields, leadId) {
  const companyName = fields.company || '这个客户'
  const contactName = fields.name ? `，联系人是${fields.name}` : ''
  const sourceName = fields.sourceName ? `，来源为${fields.sourceName}` : ''
  const intentText = inferLeadIntentText(fields)
  return `好的，现在已经成功保存了一条关于${companyName}${intentText}的线索${contactName}${sourceName}。我已经提交到 CRM，线索 ID：${leadId}。下面这张卡片会保留本次提交内容，你之后可以点开复核。`
}

function inferLeadIntentText(fields) {
  const text = `${fields.remark || ''}${fields.finalProductLevel || ''}`
  if (text.indexOf('CRM') > -1 || text.indexOf('crm') > -1) return '的 CRM 采购意向'
  if (text.indexOf('ERP') > -1 || text.indexOf('erp') > -1) return '的 ERP 采购意向'
  if (text.indexOf('采购') > -1 || text.indexOf('购买') > -1 || text.indexOf('意向') > -1) return '的采购意向'
  return ''
}

function buildSubmittedLeadDraft(fields, companyName, leadId) {
  const details = buildSubmittedDetails(fields)
  return {
    title: '已提交线索',
    subtitle: `${companyName} · ${leadId}`,
    expanded: false,
    summary: compactSubmittedItems([
      { label: '公司', value: companyName },
      { label: '联系人', value: fields.name },
      { label: '来源', value: fields.sourceName },
      { label: '线索等级', value: fields.levelName }
    ]),
    details
  }
}

function buildSubmittedDetails(fields) {
  const labelMap = {
    company: '公司',
    name: '联系人',
    mobilePhone: '手机',
    phone: '电话',
    sourceName: '线索来源',
    marketActivityTypeName: '活动类型',
    marketActivityName: '活动名称',
    onlineChannelName: '网络渠道',
    levelName: '线索等级',
    busiTypeName: '业务类别',
    busiLineName: '业务线',
    typeName: '线索类型',
    theirPoolName: '所属公海',
    leadsTheirGroupName: '线索所属部门',
    leadsOrgName: '线索所属组织',
    businessName: '行业',
    classificationName: '分级',
    job: '职务',
    department: '部门',
    email: '邮箱',
    area: '地区',
    detailedAddress: '详细地址',
    remark: '备注'
  }
  const orderedKeys = [
    'company',
    'name',
    'mobilePhone',
    'phone',
    'sourceName',
    'marketActivityTypeName',
    'marketActivityName',
    'onlineChannelName',
    'levelName',
    'busiTypeName',
    'busiLineName',
    'typeName',
    'theirPoolName',
    'leadsTheirGroupName',
    'leadsOrgName',
    'businessName',
    'classificationName',
    'job',
    'department',
    'email',
    'area',
    'detailedAddress',
    'remark'
  ]
  return compactSubmittedItems(orderedKeys.map((key) => ({
    label: labelMap[key],
    value: fields[key]
  })))
}

function compactSubmittedItems(items) {
  return items.filter((item) => item.label && hasDraftValue(item.value)).map((item) => ({
    label: item.label,
    value: String(item.value)
  }))
}

function buildCancelledDraftCard(fields, action) {
  const companyName = fields.company || fields.customerName || '未填写公司'
  const details = action === 'transition_lead'
    ? buildSubmittedLeadTransitionDetails(fields)
    : buildSubmittedDetails(fields)
  const isSubmittedCustomer = action === 'create_customer_submitted'
  const isTransitionLead = action === 'transition_lead'
  return {
    title: isSubmittedCustomer ? '已提交客户' : (isTransitionLead ? '已取消线索转化草稿' : (action === 'create_lead' ? '已取消线索草稿' : '已取消操作草稿')),
    subtitle: `${companyName} · ${isSubmittedCustomer ? '已写入 CRM' : '未写入 CRM'}`,
    expanded: false,
    summary: compactSubmittedItems([
      { label: '公司', value: companyName },
      { label: '联系人', value: fields.name || fields.contactName },
      { label: '转化为', value: fields.conversionTargetName || getConversionTargetLabel(fields.conversionTarget) },
      { label: '来源', value: fields.sourceName },
      { label: '等级', value: fields.levelName }
    ]),
    details
  }
}

async function cancelDraft() {
  const fields = collectDraftFieldValues()
  const action = pendingAction.value
  const submittedDraft = buildCancelledDraftCard(fields, action)
  const cleared = await clearBackendWorkflow('miniapp_user_cancel')
  resetDraftState()
  appendMessage({
    role: 'assistant',
    intent: '取消草稿',
    intentNote: cleared ? '已清理会话' : '本地已取消',
    content: cleared
      ? '已取消本次草稿，不会写入或修改 CRM。下面的卡片会保留本次作废内容，方便你回看。'
      : '已在本地取消本次草稿，但后端会话清理失败。请稍后重试或重新打开页面。',
    submittedDraft
  })
}

function appendMessage(message) {
  const messageId = `msg-${Date.now()}-${messages.value.length}`
  messages.value.push({
    id: messageId,
    images: [],
    ...message
  })
  nextTick(() => scrollToLatest(messageId))
  return messageId
}

function scrollToLatest(id) {
  scrollIntoView.value = id
}

function openAssistant() { uni.redirectTo({ url: '/pages/assistant/index' }) }
function openWorkbench() { uni.redirectTo({ url: '/pages/home/index' }) }
function openCustomers() { uni.navigateTo({ url: '/pages/customers/index' }) }
function openStatistics() { uni.navigateTo({ url: '/pages/statistics/index' }) }
function openMine() { uni.navigateTo({ url: '/pages/mine/index' }) }
</script>

<style>
.page { min-height: 100vh; background: #eef3f8; }
.topbar { height: 112rpx; padding: 26rpx 30rpx 16rpx; box-sizing: border-box; display: flex; align-items: center; justify-content: space-between; }
.brand-block { display: flex; flex-direction: column; }
.brand { color: #0f172a; font-size: 38rpx; font-weight: 900; line-height: 1; }
.brand-sub { color: #64748b; font-size: 22rpx; margin-top: 10rpx; }
.mode-badge { color: #2563eb; background: #dbeafe; border-radius: 999rpx; padding: 12rpx 18rpx; font-size: 22rpx; font-weight: 900; }
.chat { height: calc(100vh - 390rpx); padding: 12rpx 28rpx 26rpx; box-sizing: border-box; }
.message-row { display: flex; margin-bottom: 18rpx; }
.ai-row { justify-content: flex-start; }
.user-row { justify-content: flex-end; }
.bubble { max-width: 86%; border-radius: 30rpx; padding: 22rpx 24rpx; box-sizing: border-box; }
.ai-bubble { background: #ffffff; border: 1rpx solid #dbe6f0; box-shadow: 0 12rpx 32rpx rgba(15, 23, 42, 0.06); }
.user-bubble { background: #2563eb; color: #ffffff; box-shadow: 0 14rpx 34rpx rgba(37, 99, 235, 0.2); }
.bubble-name { display: block; color: #2563eb; font-size: 21rpx; font-weight: 900; margin-bottom: 8rpx; }
.bubble-text { display: block; font-size: 25rpx; line-height: 1.7; }
.voice-message { min-width: 180rpx; height: 54rpx; display: flex; align-items: center; justify-content: flex-end; gap: 14rpx; }
.voice-mini-icon { width: 34rpx; height: 30rpx; display: flex; align-items: center; justify-content: center; gap: 4rpx; transform: rotate(180deg); }
.voice-mini-line { width: 4rpx; border-radius: 999rpx; background: rgba(255,255,255,.9); }
.voice-mini-line.one { height: 12rpx; }
.voice-mini-line.two { height: 22rpx; }
.voice-mini-line.three { height: 30rpx; }
.voice-message-text { color: #ffffff; font-size: 25rpx; font-weight: 900; }
.message-status { display: block; margin-top: 8rpx; color: rgba(255,255,255,.72); font-size: 20rpx; text-align: right; }
.voice-transcript { margin-top: 12rpx; padding: 14rpx 16rpx; border-radius: 18rpx; background: rgba(255,255,255,.16); border: 1rpx solid rgba(255,255,255,.18); }
.voice-transcript-text { display: block; color: rgba(255,255,255,.92); font-size: 23rpx; line-height: 1.55; }
.intent-line { display: flex; align-items: center; gap: 12rpx; margin-top: 16rpx; flex-wrap: wrap; }
.intent-chip { background: #eff6ff; color: #2563eb; border-radius: 999rpx; padding: 8rpx 14rpx; font-size: 20rpx; font-weight: 900; }
.intent-note { color: #64748b; font-size: 20rpx; font-weight: 800; }
.submitted-card { margin-top: 18rpx; border: 1rpx solid #dbeafe; border-radius: 24rpx; background: #f8fbff; overflow: hidden; }
.submitted-head { width: 100%; min-height: 78rpx; background: #f8fbff; display: flex; align-items: center; justify-content: space-between; padding: 16rpx 18rpx; box-sizing: border-box; text-align: left; }
.submitted-head::after { border: 0; }
.submitted-title { display: block; color: #0f172a; font-size: 24rpx; font-weight: 900; }
.submitted-sub { display: block; max-width: 420rpx; color: #64748b; font-size: 20rpx; margin-top: 6rpx; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.submitted-toggle { color: #2563eb; font-size: 22rpx; font-weight: 900; }
.submitted-summary { display: flex; flex-wrap: wrap; gap: 10rpx; padding: 0 18rpx 16rpx; }
.submitted-summary-item { max-width: 100%; background: #eff6ff; border-radius: 999rpx; padding: 8rpx 14rpx; box-sizing: border-box; display: flex; align-items: center; gap: 8rpx; }
.submitted-summary-label { color: #64748b; font-size: 19rpx; font-weight: 800; }
.submitted-summary-value { color: #1d4ed8; font-size: 20rpx; font-weight: 900; max-width: 260rpx; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.submitted-detail { border-top: 1rpx solid #dbeafe; padding: 8rpx 18rpx 18rpx; }
.submitted-detail-row { display: flex; justify-content: space-between; gap: 20rpx; padding: 13rpx 0; border-bottom: 1rpx solid #eaf1f8; }
.submitted-detail-row:last-child { border-bottom: 0; }
.submitted-detail-label { width: 180rpx; flex-shrink: 0; color: #64748b; font-size: 21rpx; font-weight: 800; }
.submitted-detail-value { flex: 1; color: #0f172a; font-size: 22rpx; line-height: 1.45; text-align: right; word-break: break-all; }
.image-row { display: flex; gap: 12rpx; flex-wrap: wrap; margin-top: 16rpx; }
.attach-image { width: 150rpx; height: 150rpx; border-radius: 22rpx; background: #e2e8f0; }
.draft-card { background: #ffffff; border: 1rpx solid #dbe6f0; border-radius: 34rpx; padding: 26rpx; box-sizing: border-box; margin: 12rpx 0 24rpx; box-shadow: 0 14rpx 34rpx rgba(15, 23, 42, 0.06); }
.draft-head { display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: 18rpx; }
.draft-title { display: block; color: #0f172a; font-size: 31rpx; font-weight: 900; }
.draft-sub { display: block; color: #64748b; font-size: 22rpx; margin-top: 8rpx; }
.draft-state { border-radius: 999rpx; padding: 8rpx 14rpx; font-size: 20rpx; font-weight: 900; color: #2563eb; background: #eff6ff; }
.draft-state.warn { color: #c2410c; background: #ffedd5; }
.draft-state.danger { color: #b91c1c; background: #fee2e2; }
.field-row { margin-top: 18rpx; }
.field-label-row { display: flex; align-items: center; gap: 6rpx; margin-bottom: 10rpx; }
.required-star { color: #ef4444; font-size: 25rpx; font-weight: 900; line-height: 1; }
.field-label { display: block; color: #64748b; font-size: 23rpx; }
.field-input { height: 72rpx; background: #f8fafc; border: 1rpx solid #dbe6f0; border-radius: 22rpx; padding: 0 20rpx; box-sizing: border-box; color: #0f172a; font-size: 25rpx; }
.datetime-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12rpx; }
.datetime-trigger { min-height: 72rpx; background: #f8fafc; border: 1rpx solid #dbe6f0; border-radius: 22rpx; padding: 0 20rpx; box-sizing: border-box; color: #0f172a; font-size: 25rpx; display: flex; align-items: center; }
.select-trigger { min-height: 72rpx; width: 100%; background: #f8fafc; border: 1rpx solid #dbe6f0; border-radius: 22rpx; padding: 0 20rpx; box-sizing: border-box; display: flex; align-items: center; justify-content: space-between; text-align: left; }
.select-trigger::after { border: 0; }
.select-value { flex: 1; color: #0f172a; font-size: 25rpx; line-height: 1.4; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.select-placeholder { color: #94a3b8; }
.select-arrow { width: 34rpx; color: #64748b; font-size: 28rpx; font-weight: 900; text-align: right; transition: transform 160ms ease; }
.select-arrow-open { transform: rotate(180deg); }
.select-menu { max-height: 360rpx; margin-top: 10rpx; border: 1rpx solid #dbe6f0; border-radius: 22rpx; background: #ffffff; box-shadow: 0 18rpx 42rpx rgba(15, 23, 42, .08); overflow: hidden; }
.select-option-list { padding: 8rpx; box-sizing: border-box; }
.select-option { min-height: 68rpx; width: 100%; border-radius: 18rpx; background: #ffffff; color: #334155; display: flex; align-items: center; justify-content: space-between; padding: 0 18rpx; box-sizing: border-box; text-align: left; }
.select-option::after { border: 0; }
.select-option + .select-option { margin-top: 4rpx; }
.select-option-active { background: #eff6ff; color: #2563eb; }
.select-option-text { flex: 1; font-size: 24rpx; font-weight: 800; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.select-check { width: 34rpx; color: #2563eb; font-size: 24rpx; font-weight: 900; text-align: right; }
.missing-panel { margin-top: 20rpx; background: #fff7ed; border: 1rpx solid #fed7aa; border-radius: 24rpx; padding: 20rpx; box-sizing: border-box; }
.missing-title { display: block; color: #9a3412; font-size: 24rpx; font-weight: 900; }
.missing-text { display: block; color: #c2410c; font-size: 23rpx; margin-top: 8rpx; }
.draft-actions { display: flex; gap: 16rpx; margin-top: 22rpx; }
.secondary-btn, .primary-btn { flex: 1; height: 76rpx; border-radius: 24rpx; display: flex; align-items: center; justify-content: center; font-size: 25rpx; font-weight: 900; }
.secondary-btn { background: #eef2f7; color: #334155; }
.primary-btn { background: #2563eb; color: #ffffff; box-shadow: 0 14rpx 30rpx rgba(37, 99, 235, 0.22); }
.disabled-btn { background: #cbd5e1; color: #ffffff; box-shadow: none; }
.composer { position: relative; min-height: 154rpx; padding: 14rpx 18rpx 18rpx; box-sizing: border-box; background: rgba(255,255,255,.98); border-top: 1rpx solid #dbe6f0; }
.recording-panel { position: absolute; left: 26rpx; right: 26rpx; bottom: 128rpx; height: 112rpx; border-radius: 30rpx; background: #0f172a; color: #ffffff; display: flex; align-items: center; padding: 0 24rpx; box-sizing: border-box; box-shadow: 0 18rpx 40rpx rgba(15, 23, 42, .22); animation: recordingLift 180ms ease-out; z-index: 5; }
.recording-mic { width: 58rpx; height: 58rpx; border-radius: 50%; background: rgba(255,255,255,.14); position: relative; margin-right: 20rpx; animation: recordingPulse 1200ms ease-in-out infinite; }
.recording-mic-head { position: absolute; left: 23rpx; top: 12rpx; width: 12rpx; height: 22rpx; border-radius: 999rpx; background: #ffffff; }
.recording-mic-head::after { content: ""; position: absolute; left: -7rpx; top: 11rpx; width: 22rpx; height: 16rpx; border: 4rpx solid #ffffff; border-top: 0; border-radius: 0 0 16rpx 16rpx; }
.recording-mic-stem { position: absolute; left: 27rpx; bottom: 12rpx; width: 4rpx; height: 10rpx; border-radius: 999rpx; background: #ffffff; }
.recording-mic-stem::after { content: ""; position: absolute; left: -7rpx; bottom: 0; width: 18rpx; height: 4rpx; border-radius: 999rpx; background: #ffffff; }
.wave-row { height: 56rpx; width: 148rpx; display: flex; align-items: center; justify-content: center; gap: 8rpx; margin-right: 20rpx; }
.wave-bar { width: 8rpx; border-radius: 999rpx; background: #60a5fa; animation: recordingWave 760ms ease-in-out infinite; }
.wave-one { height: 18rpx; animation-delay: 0ms; }
.wave-two { height: 34rpx; animation-delay: 90ms; }
.wave-three { height: 48rpx; animation-delay: 180ms; }
.wave-four { height: 30rpx; animation-delay: 270ms; }
.wave-five { height: 22rpx; animation-delay: 360ms; }
.recording-text { flex: 1; color: rgba(255,255,255,.9); font-size: 25rpx; font-weight: 900; }
.selected-images { display: flex; gap: 12rpx; padding: 0 8rpx 12rpx; }
.selected-image-wrap { width: 88rpx; height: 88rpx; border-radius: 20rpx; overflow: hidden; border: 1rpx solid #dbe6f0; }
.selected-image { width: 88rpx; height: 88rpx; }
.input-row { display: flex; align-items: flex-end; gap: 10rpx; }
.mode-btn, .image-btn { width: 62rpx; height: 62rpx; border-radius: 50%; background: #f1f5f9; color: #334155; display: flex; align-items: center; justify-content: center; border: 1rpx solid #dbe6f0; }
.mic-icon { width: 32rpx; height: 38rpx; position: relative; }
.mic-head { position: absolute; left: 8rpx; top: 0; width: 16rpx; height: 24rpx; border-radius: 999rpx; background: #334155; }
.mic-head::after { content: ""; position: absolute; left: -7rpx; top: 11rpx; width: 28rpx; height: 20rpx; border: 4rpx solid #334155; border-top: 0; border-radius: 0 0 18rpx 18rpx; }
.mic-stem { position: absolute; left: 14rpx; bottom: 0; width: 4rpx; height: 13rpx; background: #334155; border-radius: 999rpx; }
.mic-stem::after { content: ""; position: absolute; left: -8rpx; bottom: 0; width: 20rpx; height: 4rpx; background: #334155; border-radius: 999rpx; }
.keyboard-icon { width: 36rpx; height: 28rpx; border: 4rpx solid #334155; border-radius: 8rpx; box-sizing: border-box; position: relative; }
.keyboard-line { position: absolute; left: 6rpx; right: 6rpx; top: 7rpx; height: 4rpx; background-image: linear-gradient(90deg, #334155 0 4rpx, transparent 4rpx 8rpx, #334155 8rpx 12rpx, transparent 12rpx 16rpx, #334155 16rpx 20rpx); }
.keyboard-space { position: absolute; left: 10rpx; right: 10rpx; bottom: 5rpx; height: 4rpx; border-radius: 999rpx; background: #334155; }
.picture-icon { width: 34rpx; height: 30rpx; border: 4rpx solid #334155; border-radius: 8rpx; box-sizing: border-box; position: relative; overflow: hidden; }
.picture-sun { position: absolute; right: 5rpx; top: 5rpx; width: 6rpx; height: 6rpx; border-radius: 50%; background: #334155; }
.picture-mountain { position: absolute; left: 4rpx; bottom: 2rpx; width: 24rpx; height: 15rpx; background: #334155; transform: rotate(45deg); transform-origin: left bottom; border-radius: 3rpx; }
.input-shell { flex: 1; min-height: 68rpx; border-radius: 26rpx; background: #ffffff; border: 1rpx solid #dbe6f0; box-sizing: border-box; display: flex; align-items: center; box-shadow: inset 0 1rpx 0 rgba(15,23,42,.03); }
.message-input { width: 100%; min-height: 66rpx; max-height: 150rpx; border-radius: 26rpx; background: transparent; padding: 16rpx 20rpx; box-sizing: border-box; color: #0f172a; font-size: 25rpx; line-height: 1.45; }
.voice-bar { width: 100%; height: 66rpx; border-radius: 26rpx; background: #ffffff; color: #0f172a; display: flex; align-items: center; justify-content: center; }
.voice-bar.recording { background: #dbeafe; color: #1d4ed8; box-shadow: inset 0 0 0 3rpx rgba(37,99,235,.18); animation: voiceBarPulse 900ms ease-in-out infinite; }
.voice-bar::after, .mode-btn::after, .image-btn::after { border: 0; }
.voice-bar-text { font-size: 26rpx; font-weight: 900; letter-spacing: 0; }
.send-btn { width: 88rpx; height: 62rpx; border-radius: 24rpx; background: #2563eb; color: #ffffff; display: flex; align-items: center; justify-content: center; font-size: 24rpx; font-weight: 900; }
.tabbar { height: 114rpx; padding: 10rpx 14rpx 16rpx; box-sizing: border-box; background: rgba(255,255,255,.96); border-top: 1rpx solid #dbe6f0; display: flex; justify-content: space-between; }
.tab-item { width: 136rpx; height: 88rpx; border-radius: 26rpx; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #64748b; }
.active-tab { background: #dbeafe; color: #2563eb; }
.tab-icon { font-size: 26rpx; font-weight: 900; }
.tab-text { font-size: 20rpx; font-weight: 800; margin-top: 6rpx; }

@keyframes recordingLift {
  from { opacity: 0; transform: translateY(16rpx); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes recordingPulse {
  0%, 100% { transform: scale(1); box-shadow: 0 0 0 0 rgba(96,165,250,.36); }
  50% { transform: scale(1.08); box-shadow: 0 0 0 14rpx rgba(96,165,250,0); }
}

@keyframes recordingWave {
  0%, 100% { transform: scaleY(.46); opacity: .55; }
  50% { transform: scaleY(1.08); opacity: 1; }
}

@keyframes voiceBarPulse {
  0%, 100% { background: #dbeafe; }
  50% { background: #bfdbfe; }
}
</style>
