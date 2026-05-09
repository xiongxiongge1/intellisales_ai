<template>
  <view class="page">
    <view class="topbar">
      <text class="top-icon">☰</text>
      <text class="brand">智捷销售</text>
      <text class="top-icon">⌕</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="quick-panel">
        <text class="quick-title">快速记录</text>
        <button class="mic-button" @click="startVoiceEntry">
          <text class="mic-symbol">录</text>
        </button>
        <text class="mic-caption">点击语音输入</text>

        <view class="action-row">
          <button class="outline-action" @click="openImageRecognition">
            <text class="action-icon">▧</text>
            <text class="action-text">图片上传</text>
          </button>
          <button class="outline-action" @click="openManualEntry">
            <text class="action-icon">✎</text>
            <text class="action-text">手动录入</text>
          </button>
        </view>
      </view>

      <view class="section-head">
        <text class="section-title">待确认</text>
        <text class="count-badge">2</text>
      </view>

      <view class="confirm-card active-card">
        <view class="card-meta">
          <text class="soft-tag">语音转写</text>
          <text class="time-text">10分钟前</text>
        </view>
        <text class="card-title">核对联系人数据</text>
        <view class="quote-box">
          <text class="quote-text">“将Acme公司的John Smith添加到我的线索中。他的号码是555-0192。”</text>
        </view>
        <view class="button-row">
          <button class="primary-btn" @click="openReview">确认</button>
          <button class="ghost-btn" @click="openDraftDetail">编辑详情</button>
        </view>
      </view>

      <view class="confirm-card compact-card">
        <view class="card-meta">
          <text class="soft-tag">名片扫描</text>
          <text class="time-text">2小时前</text>
        </view>
        <text class="person-name">Sarah Jenkins</text>
        <view class="line-info">
          <text class="small-icon">▦</text>
          <text class="line-text">TechGlobal Solutions</text>
        </view>
        <button class="wide-btn" @click="openReview">确认</button>
      </view>

      <view class="section-head draft-head">
        <text class="section-title">最近草稿</text>
        <text class="link-text">查看全部</text>
      </view>

      <view class="draft-list">
        <button class="draft-item" @click="openDraftDetail">
          <view class="file-dot">
            <text class="file-icon">□</text>
          </view>
          <view class="draft-copy">
            <text class="draft-title">第三季度战略会议纪要</text>
            <text class="draft-sub">今天保存 · 420字</text>
          </view>
          <text class="chevron">›</text>
        </button>
        <button class="draft-item" @click="openDraftDetail">
          <view class="file-dot">
            <text class="file-icon">□</text>
          </view>
          <view class="draft-copy">
            <text class="draft-title">跟进邮件：项目X</text>
            <text class="draft-sub">昨天 · 待审核</text>
          </view>
          <text class="chevron">›</text>
        </button>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item active-tab" @click="goHome">
        <text class="tab-icon">⌂</text>
        <text class="tab-text">首页</text>
      </button>
      <button class="tab-item" @click="openCustomer">
        <text class="tab-icon">♙</text>
        <text class="tab-text">客户</text>
      </button>
      <button class="tab-item" @click="openStatistics">
        <text class="tab-icon">▥</text>
        <text class="tab-text">统计</text>
      </button>
      <button class="tab-item" @click="openMine">
        <text class="tab-icon">♙</text>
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

function openCustomer() {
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
  background: #f4f6fb;
}

.topbar {
  height: 104rpx;
  padding: 0 36rpx;
  background: #079ee8;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 8rpx 18rpx rgba(15, 35, 70, 0.18);
}

.brand {
  font-size: 42rpx;
  font-weight: 800;
}

.top-icon {
  font-size: 46rpx;
  font-weight: 600;
}

.content {
  height: calc(100vh - 214rpx);
  box-sizing: border-box;
  padding: 48rpx 28rpx 30rpx;
}

.quick-panel {
  background: #ffffff;
  border-radius: 24rpx;
  padding: 46rpx 42rpx 42rpx;
  text-align: center;
  overflow: hidden;
  position: relative;
}

.quick-panel::after {
  content: "";
  position: absolute;
  right: -80rpx;
  top: -80rpx;
  width: 280rpx;
  height: 280rpx;
  border-radius: 50%;
  background: #eef9fc;
}

.quick-title {
  display: block;
  font-size: 30rpx;
  font-weight: 800;
  margin-bottom: 44rpx;
}

.mic-button {
  width: 158rpx;
  height: 158rpx;
  border-radius: 50%;
  background: #0b9fe8;
  color: #ffffff;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 22rpx 42rpx rgba(9, 159, 232, 0.25);
}

.mic-symbol {
  font-size: 62rpx;
}

.mic-caption {
  display: block;
  margin-top: 24rpx;
  color: #687384;
  font-size: 24rpx;
}

.action-row {
  display: flex;
  gap: 24rpx;
  margin-top: 42rpx;
}

.outline-action {
  flex: 1;
  height: 78rpx;
  border: 2rpx solid #bdc7d6;
  border-radius: 14rpx;
  color: #079ee8;
  background: #f8faff;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14rpx;
}

.action-icon,
.action-text {
  font-size: 28rpx;
  font-weight: 700;
}

.section-head {
  display: flex;
  align-items: center;
  gap: 16rpx;
  margin: 48rpx 0 24rpx;
}

.section-title {
  font-size: 32rpx;
  font-weight: 900;
}

.count-badge {
  min-width: 54rpx;
  height: 54rpx;
  padding: 0 10rpx;
  border-radius: 50%;
  background: #c81924;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
}

.confirm-card {
  background: #ffffff;
  border-radius: 20rpx;
  padding: 28rpx;
  box-shadow: 0 10rpx 28rpx rgba(10, 24, 45, 0.06);
  margin-bottom: 24rpx;
}

.active-card {
  border-left: 8rpx solid #079ee8;
}

.card-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.soft-tag {
  background: #e5f4fc;
  color: #5f7080;
  padding: 10rpx 18rpx;
  border-radius: 12rpx;
  font-size: 22rpx;
}

.time-text {
  color: #303949;
  font-size: 24rpx;
}

.card-title {
  display: block;
  margin-top: 22rpx;
  font-size: 30rpx;
  font-weight: 800;
}

.quote-box {
  margin-top: 18rpx;
  background: #f6f7fc;
  border-radius: 12rpx;
  padding: 24rpx;
}

.quote-text {
  font-size: 27rpx;
  color: #172033;
  line-height: 1.7;
  font-style: italic;
}

.button-row {
  display: flex;
  gap: 18rpx;
  margin-top: 26rpx;
}

.primary-btn,
.ghost-btn,
.wide-btn {
  height: 76rpx;
  border-radius: 14rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 27rpx;
}

.primary-btn,
.wide-btn {
  background: #079ee8;
  color: #ffffff;
}

.primary-btn,
.ghost-btn {
  flex: 1;
}

.ghost-btn {
  background: #e9ecf6;
  color: #222a38;
}

.person-name {
  display: block;
  margin-top: 22rpx;
  font-size: 34rpx;
  font-weight: 800;
}

.line-info {
  display: flex;
  align-items: center;
  gap: 14rpx;
  margin-top: 14rpx;
}

.small-icon,
.line-text {
  color: #354052;
  font-size: 26rpx;
}

.wide-btn {
  width: 100%;
  margin-top: 28rpx;
}

.draft-head {
  justify-content: space-between;
}

.link-text {
  color: #079ee8;
  font-size: 24rpx;
}

.draft-list {
  background: #ffffff;
  border-radius: 18rpx;
  overflow: hidden;
  border: 1rpx solid #dfe5ef;
}

.draft-item {
  min-height: 110rpx;
  padding: 20rpx 26rpx;
  display: flex;
  align-items: center;
  background: #ffffff;
  border-bottom: 1rpx solid #e8edf5;
}

.draft-item:last-child {
  border-bottom: 0;
}

.file-dot {
  width: 64rpx;
  height: 64rpx;
  border-radius: 50%;
  background: #f2f4fb;
  display: flex;
  align-items: center;
  justify-content: center;
}

.file-icon {
  color: #7b8497;
  font-size: 30rpx;
}

.draft-copy {
  flex: 1;
  margin-left: 22rpx;
  text-align: left;
}

.draft-title {
  display: block;
  color: #192234;
  font-size: 28rpx;
}

.draft-sub {
  display: block;
  color: #7d8796;
  font-size: 22rpx;
  margin-top: 8rpx;
}

.chevron {
  color: #bac2d0;
  font-size: 58rpx;
}

.tabbar {
  height: 110rpx;
  background: #ffffff;
  border-top: 1rpx solid #c8d0dd;
  display: flex;
  align-items: center;
  justify-content: space-around;
}

.tab-item {
  width: 120rpx;
  height: 88rpx;
  border-radius: 18rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #293242;
}

.active-tab {
  background: #dff2ff;
  color: #079ee8;
}

.tab-icon {
  font-size: 30rpx;
}

.tab-text {
  font-size: 22rpx;
  margin-top: 6rpx;
}
</style>
