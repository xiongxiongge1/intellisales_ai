<template>
  <view class="page">
    <view class="topbar">
      <button class="back-btn" @click="goHome">‹</button>
      <view class="title-block">
        <text class="title">确认草稿</text>
        <text class="subtitle">AI 已整理，保存前请核对</text>
      </view>
      <text class="missing-badge">缺 1 项</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="bubble ai-bubble">
        <text class="bubble-label">AI 助手</text>
        <text class="bubble-text">我已整理出客户、联系人和跟进计划。保存前还缺“职位”，你可以补充，也可以先保存为待完善。</text>
      </view>

      <view class="bubble user-bubble">
        <text class="bubble-text">今天见了华峰矿业张总，他负责采购，电话 13800138000。下周三提醒我报价。</text>
      </view>

      <view class="field-card">
        <view class="field-head">
          <text class="field-title">结构化识别结果</text>
          <text class="confidence">置信度 92%</text>
        </view>
        <view class="field-row">
          <text class="field-label">客户</text>
          <text class="field-value">华峰矿业</text>
        </view>
        <view class="field-row">
          <text class="field-label">联系人</text>
          <text class="field-value">张总</text>
        </view>
        <view class="field-row">
          <text class="field-label">手机</text>
          <text class="field-value">13800138000</text>
        </view>
        <view class="field-row missing-row">
          <text class="field-label">职位</text>
          <button class="missing-value">点击补充</button>
        </view>
        <view class="field-row">
          <text class="field-label">下一步</text>
          <text class="field-value">下周三提醒报价</text>
        </view>
      </view>

      <view class="prompt-card">
        <text class="prompt-title">建议追问</text>
        <text class="prompt-text">张总在客户公司里是采购经理、采购总监，还是其他职位？</text>
        <view class="prompt-options">
          <button class="prompt-option">采购经理</button>
          <button class="prompt-option">采购总监</button>
          <button class="prompt-option">暂不确定</button>
        </view>
      </view>

      <view class="duplicate-card">
        <view class="duplicate-head">
          <text class="duplicate-title">疑似已有客户</text>
          <text class="duplicate-score">86% 匹配</text>
        </view>
        <text class="duplicate-name">四川华峰矿业有限公司</text>
        <text class="duplicate-desc">客户名称高度相似，建议使用已有客户并新增联系人。</text>
        <button class="use-existing">使用已有客户</button>
      </view>
    </scroll-view>

    <view class="bottom-actions">
      <button class="secondary-btn" @click="openDraft">继续补充</button>
      <button class="primary-btn" @click="openCustomer">确认保存</button>
    </view>
  </view>
</template>

<script setup>
function goHome() {
  uni.navigateTo({ url: '/pages/home/index' })
}

function openDraft() {
  uni.navigateTo({ url: '/pages/draft-detail/index' })
}

function openCustomer() {
  uni.navigateTo({ url: '/pages/customer-detail/index' })
}
</script>

<style>
.page {
  min-height: 100vh;
  background: #eef3f8;
}

.topbar {
  min-height: 120rpx;
  padding: 24rpx 28rpx 18rpx;
  box-sizing: border-box;
  display: flex;
  align-items: center;
}

.back-btn {
  width: 70rpx;
  height: 70rpx;
  border-radius: 22rpx;
  background: #ffffff;
  color: #0f172a;
  font-size: 58rpx;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1rpx solid #dbe6f0;
}

.title-block {
  flex: 1;
  margin-left: 18rpx;
}

.title {
  display: block;
  color: #0f172a;
  font-size: 38rpx;
  font-weight: 900;
}

.subtitle {
  display: block;
  color: #64748b;
  font-size: 22rpx;
  margin-top: 8rpx;
}

.missing-badge {
  background: #fee2e2;
  color: #b91c1c;
  border-radius: 999rpx;
  padding: 12rpx 18rpx;
  font-size: 22rpx;
  font-weight: 900;
}

.content {
  height: calc(100vh - 236rpx);
  padding: 8rpx 28rpx 34rpx;
  box-sizing: border-box;
}

.bubble {
  max-width: 88%;
  border-radius: 30rpx;
  padding: 22rpx 24rpx;
  box-sizing: border-box;
  margin-bottom: 18rpx;
}

.ai-bubble {
  background: #ffffff;
  border: 1rpx solid #dbe6f0;
  box-shadow: 0 12rpx 32rpx rgba(15, 23, 42, 0.06);
}

.user-bubble {
  margin-left: auto;
  background: #2563eb;
  color: #ffffff;
  box-shadow: 0 14rpx 34rpx rgba(37, 99, 235, 0.2);
}

.bubble-label {
  display: block;
  color: #2563eb;
  font-size: 21rpx;
  font-weight: 900;
  margin-bottom: 8rpx;
}

.bubble-text {
  display: block;
  font-size: 25rpx;
  line-height: 1.7;
}

.field-card,
.prompt-card,
.duplicate-card {
  border-radius: 32rpx;
  background: #ffffff;
  border: 1rpx solid #dbe6f0;
  padding: 26rpx;
  box-sizing: border-box;
  margin-top: 22rpx;
  box-shadow: 0 14rpx 34rpx rgba(15, 23, 42, 0.06);
}

.field-head,
.duplicate-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14rpx;
}

.field-title,
.prompt-title,
.duplicate-title {
  color: #0f172a;
  font-size: 30rpx;
  font-weight: 900;
}

.confidence,
.duplicate-score {
  color: #2563eb;
  background: #eff6ff;
  border-radius: 999rpx;
  padding: 8rpx 14rpx;
  font-size: 20rpx;
  font-weight: 800;
}

.field-row {
  min-height: 72rpx;
  border-bottom: 1rpx solid #edf2f7;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.field-row:last-child {
  border-bottom: 0;
}

.field-label {
  color: #64748b;
  font-size: 24rpx;
}

.field-value {
  color: #0f172a;
  font-size: 26rpx;
  font-weight: 800;
  max-width: 430rpx;
  text-align: right;
}

.missing-value {
  height: 54rpx;
  padding: 0 20rpx;
  border-radius: 999rpx;
  background: #fff7ed;
  color: #c2410c;
  font-size: 23rpx;
  font-weight: 900;
  display: flex;
  align-items: center;
  justify-content: center;
}

.prompt-card {
  background: #fff7ed;
  border-color: #fed7aa;
}

.prompt-text {
  display: block;
  color: #9a3412;
  font-size: 25rpx;
  line-height: 1.6;
  margin-top: 14rpx;
}

.prompt-options {
  display: flex;
  gap: 12rpx;
  flex-wrap: wrap;
  margin-top: 18rpx;
}

.prompt-option {
  height: 54rpx;
  padding: 0 18rpx;
  border-radius: 999rpx;
  background: #ffffff;
  color: #9a3412;
  font-size: 23rpx;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
}

.duplicate-name {
  display: block;
  color: #0f172a;
  font-size: 28rpx;
  font-weight: 900;
  margin-top: 10rpx;
}

.duplicate-desc {
  display: block;
  color: #64748b;
  font-size: 24rpx;
  line-height: 1.6;
  margin-top: 10rpx;
}

.use-existing {
  margin-top: 18rpx;
  height: 62rpx;
  border-radius: 18rpx;
  background: #eff6ff;
  color: #2563eb;
  font-size: 24rpx;
  font-weight: 900;
  display: flex;
  align-items: center;
  justify-content: center;
}

.bottom-actions {
  height: 116rpx;
  padding: 18rpx 28rpx;
  box-sizing: border-box;
  background: rgba(255, 255, 255, 0.96);
  border-top: 1rpx solid #dbe6f0;
  display: flex;
  gap: 18rpx;
}

.secondary-btn,
.primary-btn {
  flex: 1;
  height: 78rpx;
  border-radius: 24rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26rpx;
  font-weight: 900;
}

.secondary-btn {
  background: #eef2f7;
  color: #334155;
}

.primary-btn {
  background: #2563eb;
  color: #ffffff;
  box-shadow: 0 14rpx 30rpx rgba(37, 99, 235, 0.22);
}
</style>
