<template>
  <view class="page">
    <view class="topbar">
      <view class="brand-block">
        <text class="title">我的</text>
        <text class="subtitle">助手配置与调试</text>
      </view>
      <text class="status">本地</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="profile-card">
        <view class="avatar"><text>AI</text></view>
        <view class="profile-copy">
          <text class="profile-name">罗经理</text>
          <text class="profile-sub">华东销售一部 · CRM 智能录入助手</text>
        </view>
      </view>

      <view class="work-card">
        <view class="work-item">
          <text class="work-number">12</text>
          <text class="work-label">今日录入</text>
        </view>
        <view class="work-item">
          <text class="work-number">5</text>
          <text class="work-label">待确认</text>
        </view>
        <view class="work-item">
          <text class="work-number">96%</text>
          <text class="work-label">识别通过</text>
        </view>
      </view>

      <view class="setting-card">
        <view class="card-head">
          <text class="card-title">接口配置</text>
          <text class="card-badge">开发环境</text>
        </view>
        <text class="label">Python API Base URL</text>
        <input class="input" :value="apiBaseUrl" @input="onApiInput" />
        <button class="primary-btn" @click="saveApiBaseUrl">保存接口地址</button>
      </view>

      <view class="setting-card">
        <view class="card-head">
          <text class="card-title">大模型通道</text>
          <text class="card-badge calm">可切换</text>
        </view>
        <view class="model-row active-model">
          <view class="model-dot"></view>
          <view class="model-copy">
            <text class="model-name">Qwen OpenAI Compatible</text>
            <text class="model-sub">用于语音结构化、图片 OCR 后字段抽取</text>
          </view>
          <text class="model-state">当前</text>
        </view>
        <view class="model-row">
          <view class="model-dot muted"></view>
          <view class="model-copy">
            <text class="model-name">备用中转站</text>
            <text class="model-sub">后端通过 Provider Factory 切换</text>
          </view>
          <text class="model-state muted-text">未启用</text>
        </view>
      </view>

      <view class="setting-card">
        <view class="card-head">
          <text class="card-title">录入偏好</text>
          <text class="card-badge calm">安全写入</text>
        </view>
        <view class="pref-row">
          <text class="pref-label">确认后再入库</text>
          <text class="pref-state">已开启</text>
        </view>
        <view class="pref-row">
          <text class="pref-label">重复客户提醒</text>
          <text class="pref-state">已开启</text>
        </view>
        <view class="pref-row">
          <text class="pref-label">缺少必填项时追问</text>
          <text class="pref-state">已开启</text>
        </view>
      </view>

      <view class="setting-card">
        <text class="card-title">常用入口</text>
        <button class="menu-row" @click="openReview">
          <text class="menu-title">待确认草稿</text>
          <text class="menu-meta">5 条</text>
        </button>
        <button class="menu-row" @click="openCustomers">
          <text class="menu-title">我的客户池</text>
          <text class="menu-meta">128 个</text>
        </button>
        <button class="menu-row" @click="openStatistics">
          <text class="menu-title">关系统计</text>
          <text class="menu-meta">本周</text>
        </button>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="openAssistant"><text class="tab-icon">AI</text><text class="tab-text">首页</text></button>
      <button class="tab-item" @click="goHome"><text class="tab-icon">⌂</text><text class="tab-text">工作台</text></button>
      <button class="tab-item" @click="openCustomers"><text class="tab-icon">◇</text><text class="tab-text">客户</text></button>
      <button class="tab-item" @click="openStatistics"><text class="tab-icon">▥</text><text class="tab-text">统计</text></button>
      <button class="tab-item active-tab" @click="openMine"><text class="tab-icon">○</text><text class="tab-text">我的</text></button>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'

const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8001/api/v1'

function getInitialApiBaseUrl() {
  const savedUrl = uni.getStorageSync('apiBaseUrl')
  if (!savedUrl) {
    return DEFAULT_API_BASE_URL
  }

  // 如果开发工具缓存了旧端口，进入“我的”页面时同步修正，避免继续请求 8000。
  if (savedUrl.indexOf('127.0.0.1:8000/api/v1') > -1 || savedUrl.indexOf('localhost:8000/api/v1') > -1) {
    const migratedUrl = savedUrl.replace(':8000/api/v1', ':8001/api/v1')
    uni.setStorageSync('apiBaseUrl', migratedUrl)
    return migratedUrl
  }

  return savedUrl
}

const apiBaseUrl = ref(getInitialApiBaseUrl())

function onApiInput(event) { apiBaseUrl.value = event.detail.value }
function saveApiBaseUrl() {
  uni.setStorageSync('apiBaseUrl', apiBaseUrl.value)
  uni.showToast({ title: '已保存', icon: 'none' })
}
function goHome() { uni.navigateTo({ url: '/pages/home/index' }) }
function openAssistant() { uni.redirectTo({ url: '/pages/assistant/index' }) }
function openCustomers() { uni.navigateTo({ url: '/pages/customers/index' }) }
function openStatistics() { uni.navigateTo({ url: '/pages/statistics/index' }) }
function openMine() { uni.redirectTo({ url: '/pages/mine/index' }) }
function openReview() { uni.navigateTo({ url: '/pages/review/index' }) }
</script>

<style>
.page { min-height:100vh; background:#eef3f8; }
.topbar { height:112rpx; padding:26rpx 30rpx 16rpx; box-sizing:border-box; display:flex; align-items:center; justify-content:space-between; }
.title { display:block; color:#0f172a; font-size:38rpx; font-weight:900; line-height:1; }
.subtitle { display:block; color:#64748b; font-size:22rpx; margin-top:10rpx; }
.status { color:#2563eb; background:#dbeafe; border-radius:999rpx; padding:12rpx 18rpx; font-size:22rpx; font-weight:900; }
.content { height:calc(100vh - 226rpx); padding:10rpx 28rpx 34rpx; box-sizing:border-box; }
.profile-card, .setting-card, .work-card { background:#ffffff; border:1rpx solid #dbe6f0; border-radius:34rpx; padding:26rpx; box-sizing:border-box; margin-bottom:20rpx; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.profile-card { display:flex; align-items:center; }
.avatar { width:86rpx; height:86rpx; border-radius:28rpx; background:#2563eb; color:#ffffff; display:flex; align-items:center; justify-content:center; font-size:28rpx; font-weight:900; }
.profile-copy { margin-left:20rpx; }
.profile-name { display:block; color:#0f172a; font-size:31rpx; font-weight:900; }
.profile-sub { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.work-card { display:grid; grid-template-columns:1fr 1fr 1fr; gap:12rpx; }
.work-item { min-height:104rpx; border-radius:24rpx; background:#f8fafc; padding:16rpx; box-sizing:border-box; }
.work-number { display:block; color:#0f172a; font-size:34rpx; font-weight:900; }
.work-label { display:block; color:#64748b; font-size:20rpx; margin-top:8rpx; }
.card-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:22rpx; }
.card-title { display:block; color:#0f172a; font-size:30rpx; font-weight:900; margin-bottom:22rpx; }
.card-head .card-title { margin-bottom:0; }
.card-badge { color:#2563eb; background:#eff6ff; border-radius:999rpx; padding:8rpx 14rpx; font-size:20rpx; font-weight:900; }
.card-badge.calm { color:#15803d; background:#dcfce7; }
.label { display:block; color:#64748b; font-size:23rpx; margin-bottom:10rpx; }
.input { height:76rpx; border-radius:22rpx; background:#f8fafc; border:1rpx solid #dbe6f0; padding:0 20rpx; box-sizing:border-box; color:#0f172a; font-size:24rpx; }
.primary-btn { margin-top:20rpx; height:76rpx; border-radius:24rpx; background:#2563eb; color:#ffffff; font-size:26rpx; font-weight:900; display:flex; align-items:center; justify-content:center; }
.model-row { min-height:92rpx; display:flex; align-items:center; border-bottom:1rpx solid #edf2f7; }
.model-row:last-child { border-bottom:0; }
.model-dot { width:18rpx; height:18rpx; border-radius:50%; background:#16a34a; margin-right:18rpx; }
.model-dot.muted { background:#cbd5e1; }
.model-copy { flex:1; }
.model-name { display:block; color:#0f172a; font-size:25rpx; font-weight:900; }
.model-sub { display:block; color:#64748b; font-size:21rpx; margin-top:7rpx; }
.model-state { color:#16a34a; font-size:21rpx; font-weight:900; }
.muted-text { color:#94a3b8; }
.pref-row { min-height:74rpx; border-bottom:1rpx solid #edf2f7; display:flex; align-items:center; justify-content:space-between; }
.pref-row:last-child { border-bottom:0; }
.pref-label { color:#0f172a; font-size:26rpx; font-weight:800; }
.pref-state { color:#16a34a; background:#dcfce7; border-radius:999rpx; padding:8rpx 14rpx; font-size:21rpx; font-weight:900; }
.menu-row { width:100%; min-height:78rpx; background:#ffffff; display:flex; align-items:center; justify-content:space-between; border-bottom:1rpx solid #edf2f7; text-align:left; }
.menu-row:last-child { border-bottom:0; }
.menu-row::after { border:0; }
.menu-title { color:#0f172a; font-size:26rpx; font-weight:800; }
.menu-meta { color:#64748b; font-size:22rpx; }
.tabbar { height:114rpx; padding:10rpx 14rpx 16rpx; box-sizing:border-box; background:rgba(255,255,255,.96); border-top:1rpx solid #dbe6f0; display:flex; justify-content:space-between; }
.tab-item { width:136rpx; height:88rpx; border-radius:26rpx; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#64748b; }
.active-tab { background:#dbeafe; color:#2563eb; }
.tab-icon { font-size:26rpx; font-weight:900; }
.tab-text { font-size:20rpx; font-weight:800; margin-top:6rpx; }
</style>
