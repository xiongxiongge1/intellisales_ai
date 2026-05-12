<template>
  <view class="page">
    <view class="topbar">
      <view class="brand-block">
        <text class="brand">工作台</text>
        <text class="brand-sub">草稿、任务与最近保存</text>
      </view>
      <button class="search-btn" @click="openCustomers">
        <text class="search-mark">⌕</text>
      </button>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="hero-card">
        <view class="hero-copy">
          <text class="hero-title">今天要录入什么？</text>
          <text class="hero-text">说一句话、拍一张名片，系统先生成草稿，确认后再写入 CRM。</text>
        </view>
        <button class="voice-action" @click="startVoiceEntry">
          <text class="voice-main">录</text>
        </button>
        <view class="voice-meta">
          <text class="voice-title">开始语音录入</text>
          <text class="voice-sub">客户、联系人、关系、跟进都可以说</text>
        </view>
      </view>

      <view class="quick-grid">
        <button class="quick-action" @click="openImageRecognition">
          <text class="quick-icon">▧</text>
          <view class="quick-copy">
            <text class="quick-title">图片识别</text>
            <text class="quick-sub">名片 / 截图 / 资料</text>
          </view>
        </button>
        <button class="quick-action" @click="openManualEntry">
          <text class="quick-icon">✎</text>
          <view class="quick-copy">
            <text class="quick-title">手动补录</text>
            <text class="quick-sub">字段化录入</text>
          </view>
        </button>
      </view>

      <view class="section-title-row">
        <text class="section-title">待确认草稿</text>
        <text class="section-count">3</text>
      </view>

      <button class="draft-card urgent" @click="openReview">
        <view class="draft-head">
          <text class="draft-source">语音转写</text>
          <text class="draft-time">2分钟前</text>
        </view>
        <text class="draft-title">新增客户与联系人</text>
        <text class="draft-desc">“今天见了华峰矿业张总，他负责采购，电话 13800138000。”</text>
        <view class="chip-row">
          <text class="chip ok">客户已识别</text>
          <text class="chip warn">缺职位</text>
          <text class="chip">待确认</text>
        </view>
      </button>

      <button class="draft-card" @click="openDraftDetail">
        <view class="draft-head">
          <text class="draft-source">名片识别</text>
          <text class="draft-time">15分钟前</text>
        </view>
        <text class="draft-title">王明 · 采购经理</text>
        <text class="draft-desc">识别到公司、电话、邮箱，系统发现一个疑似重复联系人。</text>
        <view class="chip-row">
          <text class="chip ok">可确认</text>
          <text class="chip warn">疑似重复</text>
        </view>
      </button>

      <view class="section-title-row recent-title">
        <text class="section-title">最近保存</text>
        <button class="link-text" @click="openCustomers">查看全部</button>
      </view>

      <view class="saved-list">
        <button class="saved-item" @click="openCustomerDetail">
          <view class="saved-avatar">
            <text class="saved-initial">HF</text>
          </view>
          <view class="saved-copy">
            <text class="saved-title">华峰矿业</text>
            <text class="saved-sub">新增联系人张总 · 今天</text>
          </view>
          <text class="saved-arrow">›</text>
        </button>
        <button class="saved-item" @click="openCustomerDetail">
          <view class="saved-avatar muted">
            <text class="saved-initial">AC</text>
          </view>
          <view class="saved-copy">
            <text class="saved-title">Acme Corporation</text>
            <text class="saved-sub">补充关系备注 · 昨天</text>
          </view>
          <text class="saved-arrow">›</text>
        </button>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="openAssistant">
        <text class="tab-icon">AI</text>
        <text class="tab-text">首页</text>
      </button>
      <button class="tab-item active-tab" @click="goHome">
        <text class="tab-icon">⌂</text>
        <text class="tab-text">工作台</text>
      </button>
      <button class="tab-item" @click="openCustomers">
        <text class="tab-icon">◇</text>
        <text class="tab-text">客户</text>
      </button>
      <button class="tab-item" @click="openStatistics">
        <text class="tab-icon">▥</text>
        <text class="tab-text">统计</text>
      </button>
      <button class="tab-item" @click="openMine">
        <text class="tab-icon">○</text>
        <text class="tab-text">我的</text>
      </button>
    </view>
  </view>
</template>

<script setup>
import { createAiEntrySession } from '../../utils/request'

function openManualEntry() {
  uni.navigateTo({ url: '/pages/manual-entry/index' })
}

function openImageRecognition() {
  uni.navigateTo({ url: '/pages/image-recognition/index' })
}

function openDraftDetail() {
  uni.navigateTo({ url: '/pages/draft-detail/index' })
}

function openReview() {
  uni.navigateTo({ url: '/pages/review/index' })
}

function openCustomers() {
  uni.navigateTo({ url: '/pages/customers/index' })
}

function openAssistant() {
  uni.redirectTo({ url: '/pages/assistant/index' })
}

function openCustomerDetail() {
  uni.navigateTo({ url: '/pages/customer-detail/index' })
}

function openStatistics() {
  uni.navigateTo({ url: '/pages/statistics/index' })
}

function openMine() {
  uni.navigateTo({ url: '/pages/mine/index' })
}

function goHome() {
  uni.redirectTo({ url: '/pages/home/index' })
}

function startVoiceEntry() {
  createAiEntrySession({
    inputType: 'voice',
    scene: 'customer_entry',
    source: 'wechat_miniapp'
  })
    .then((session) => {
      uni.setStorageSync('currentAiEntrySession', session)
      uni.navigateTo({ url: '/pages/review/index' })
    })
    .catch(() => {
      uni.navigateTo({ url: '/pages/review/index' })
    })
}
</script>

<style>
.page {
  min-height: 100vh;
  background: #eef3f8;
}

.topbar {
  height: 112rpx;
  padding: 26rpx 30rpx 16rpx;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.brand-block {
  display: flex;
  flex-direction: column;
}

.brand {
  color: #0f172a;
  font-size: 38rpx;
  font-weight: 900;
  line-height: 1;
}

.brand-sub {
  color: #64748b;
  font-size: 22rpx;
  margin-top: 10rpx;
}

.search-btn {
  width: 76rpx;
  height: 76rpx;
  border-radius: 24rpx;
  background: #ffffff;
  border: 1rpx solid #dbe6f0;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 12rpx 32rpx rgba(15, 23, 42, 0.08);
}

.search-mark {
  color: #2563eb;
  font-size: 38rpx;
  font-weight: 900;
}

.content {
  height: calc(100vh - 226rpx);
  padding: 10rpx 28rpx 34rpx;
  box-sizing: border-box;
}

.hero-card {
  min-height: 328rpx;
  border-radius: 38rpx;
  background: linear-gradient(145deg, #0f172a 0%, #1d4ed8 66%, #38bdf8 100%);
  padding: 34rpx;
  box-sizing: border-box;
  color: #ffffff;
  position: relative;
  overflow: hidden;
  box-shadow: 0 24rpx 54rpx rgba(37, 99, 235, 0.24);
}

.hero-card::after {
  content: "";
  position: absolute;
  width: 260rpx;
  height: 260rpx;
  right: -72rpx;
  top: -82rpx;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.13);
}

.hero-copy {
  position: relative;
  z-index: 1;
  max-width: 440rpx;
}

.hero-title {
  display: block;
  font-size: 48rpx;
  line-height: 1.18;
  font-weight: 900;
}

.hero-text {
  display: block;
  margin-top: 18rpx;
  color: rgba(255, 255, 255, 0.82);
  font-size: 25rpx;
  line-height: 1.6;
}

.voice-action {
  position: relative;
  z-index: 1;
  width: 132rpx;
  height: 132rpx;
  border-radius: 50%;
  background: #ffffff;
  color: #2563eb;
  margin-top: 30rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 18rpx 36rpx rgba(2, 6, 23, 0.2);
}

.voice-main {
  font-size: 42rpx;
  font-weight: 900;
}

.voice-meta {
  position: absolute;
  left: 190rpx;
  bottom: 48rpx;
  z-index: 1;
}

.voice-title {
  display: block;
  color: #ffffff;
  font-size: 28rpx;
  font-weight: 900;
}

.voice-sub {
  display: block;
  color: rgba(255, 255, 255, 0.74);
  font-size: 21rpx;
  margin-top: 8rpx;
}

.quick-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18rpx;
  margin-top: 22rpx;
}

.quick-action {
  min-height: 128rpx;
  border-radius: 26rpx;
  background: #ffffff;
  border: 1rpx solid #dbe6f0;
  padding: 24rpx;
  display: flex;
  align-items: center;
  text-align: left;
  box-shadow: 0 14rpx 34rpx rgba(15, 23, 42, 0.06);
}

.quick-icon {
  width: 58rpx;
  height: 58rpx;
  border-radius: 18rpx;
  background: #eff6ff;
  color: #2563eb;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 30rpx;
  font-weight: 900;
}

.quick-copy {
  flex: 1;
  margin-left: 16rpx;
}

.quick-title {
  display: block;
  color: #0f172a;
  font-size: 27rpx;
  font-weight: 900;
}

.quick-sub {
  display: block;
  color: #64748b;
  font-size: 20rpx;
  margin-top: 8rpx;
}

.section-title-row {
  margin: 36rpx 4rpx 18rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.section-title {
  color: #0f172a;
  font-size: 34rpx;
  font-weight: 900;
}

.section-count {
  min-width: 48rpx;
  height: 48rpx;
  padding: 0 12rpx;
  border-radius: 999rpx;
  background: #fee2e2;
  color: #b91c1c;
  font-size: 24rpx;
  font-weight: 900;
  display: flex;
  align-items: center;
  justify-content: center;
}

.draft-card {
  width: 100%;
  border-radius: 30rpx;
  background: #ffffff;
  border: 1rpx solid #dbe6f0;
  padding: 26rpx;
  box-sizing: border-box;
  margin-bottom: 18rpx;
  text-align: left;
  box-shadow: 0 14rpx 34rpx rgba(15, 23, 42, 0.06);
}

.urgent {
  border-color: rgba(37, 99, 235, 0.42);
}

.draft-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.draft-source {
  color: #2563eb;
  background: #eff6ff;
  border-radius: 999rpx;
  padding: 8rpx 16rpx;
  font-size: 21rpx;
  font-weight: 800;
}

.draft-time {
  color: #64748b;
  font-size: 22rpx;
}

.draft-title {
  display: block;
  color: #0f172a;
  font-size: 31rpx;
  font-weight: 900;
  margin-top: 20rpx;
}

.draft-desc {
  display: block;
  color: #475569;
  font-size: 24rpx;
  line-height: 1.6;
  margin-top: 12rpx;
}

.chip-row {
  display: flex;
  gap: 10rpx;
  flex-wrap: wrap;
  margin-top: 18rpx;
}

.chip {
  border-radius: 999rpx;
  padding: 8rpx 14rpx;
  background: #f1f5f9;
  color: #475569;
  font-size: 20rpx;
  font-weight: 800;
}

.chip.ok {
  background: #dcfce7;
  color: #15803d;
}

.chip.warn {
  background: #ffedd5;
  color: #c2410c;
}

.recent-title {
  margin-top: 42rpx;
}

.link-text {
  color: #2563eb;
  font-size: 24rpx;
  font-weight: 800;
  background: transparent;
  padding: 0;
  margin: 0;
  line-height: 1;
}

.link-text::after {
  border: 0;
}

.saved-list {
  border-radius: 30rpx;
  overflow: hidden;
  background: #ffffff;
  border: 1rpx solid #dbe6f0;
  box-shadow: 0 14rpx 34rpx rgba(15, 23, 42, 0.05);
}

.saved-item {
  width: 100%;
  min-height: 116rpx;
  padding: 22rpx 24rpx;
  box-sizing: border-box;
  background: #ffffff;
  display: flex;
  align-items: center;
  text-align: left;
  border-bottom: 1rpx solid #edf2f7;
}

.saved-item:last-child {
  border-bottom: 0;
}

.saved-avatar {
  width: 66rpx;
  height: 66rpx;
  border-radius: 22rpx;
  background: #dbeafe;
  color: #1d4ed8;
  display: flex;
  align-items: center;
  justify-content: center;
}

.saved-avatar.muted {
  background: #e2e8f0;
  color: #334155;
}

.saved-initial {
  font-size: 24rpx;
  font-weight: 900;
}

.saved-copy {
  flex: 1;
  margin-left: 20rpx;
}

.saved-title {
  display: block;
  color: #0f172a;
  font-size: 27rpx;
  font-weight: 800;
}

.saved-sub {
  display: block;
  color: #64748b;
  font-size: 22rpx;
  margin-top: 8rpx;
}

.saved-arrow {
  color: #94a3b8;
  font-size: 48rpx;
}

.tabbar {
  height: 114rpx;
  padding: 10rpx 14rpx 16rpx;
  box-sizing: border-box;
  background: rgba(255, 255, 255, 0.96);
  border-top: 1rpx solid #dbe6f0;
  display: flex;
  justify-content: space-between;
}

.tab-item {
  width: 136rpx;
  height: 88rpx;
  border-radius: 26rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #64748b;
}

.active-tab {
  background: #dbeafe;
  color: #2563eb;
}

.tab-icon {
  font-size: 26rpx;
  font-weight: 900;
}

.tab-text {
  font-size: 20rpx;
  font-weight: 800;
  margin-top: 6rpx;
}
</style>
