<template>
  <view class="page">
    <view class="topbar">
      <button class="back-btn" @click="goHome">‹</button>
      <text class="title">草稿详情</text>
      <text class="status">待完善</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="summary-card">
        <view class="summary-icon">
          <text class="summary-symbol">▣</text>
        </view>
        <view class="summary-copy">
          <text class="summary-title">智能名片解析</text>
          <text class="summary-time">识别于 2023-10-27 14:30</text>
        </view>
        <view class="confidence">
          <text class="confidence-label">识别置信度</text>
          <view class="bar-track">
            <view class="bar-fill"></view>
          </view>
          <text class="confidence-value">85%</text>
        </view>
      </view>

      <text class="section-title">原始影像</text>
      <image class="source-image" mode="aspectFill" src="/static/images/screen___1_1.png" />

      <text class="section-title">识别内容核对</text>
      <view class="form-card">
        <view class="top-line"></view>
        <view class="field">
          <text class="label required">姓名</text>
          <input class="input active" value="张三" />
        </view>
        <view class="field">
          <text class="label">职位</text>
          <input class="input" value="高级市场总监" />
        </view>
        <view class="field">
          <text class="label">公司名称</text>
          <input class="input" value="未来视界科技有限公司" />
        </view>
        <view class="divider"></view>
        <view class="field">
          <text class="label">手机号码</text>
          <view class="input-with-action">
            <input class="inner-input" value="138-0013-8000" />
            <text class="copy-icon">□</text>
          </view>
        </view>
        <view class="field">
          <text class="label">电子邮箱</text>
          <input class="input" value="zhangsan@future-vision.com" />
        </view>
      </view>
    </scroll-view>

    <view class="bottom-actions">
      <button class="danger-btn">删除草稿</button>
      <button class="primary-btn" @click="openReview">继续完成并保存</button>
    </view>
  </view>
</template>

<script setup>
function goHome() {
  uni.navigateTo({ url: '/pages/home/index' })
}

function openReview() {
  uni.navigateTo({ url: '/pages/review/index' })
}
</script>

<style>
.page {
  min-height: 100vh;
  background: #f4f6fb;
}

.topbar {
  height: 108rpx;
  padding: 0 30rpx;
  background: #ffffff;
  display: flex;
  align-items: center;
  border-bottom: 1rpx solid #cbd4e0;
}

.back-btn {
  width: 70rpx;
  text-align: left;
  color: #071225;
  font-size: 60rpx;
}

.title {
  flex: 1;
  color: #071225;
  font-size: 38rpx;
  font-weight: 900;
}

.status {
  background: #dff2ff;
  color: #079ee8;
  border-radius: 30rpx;
  padding: 14rpx 24rpx;
  font-size: 24rpx;
  font-weight: 800;
}

.content {
  height: calc(100vh - 220rpx);
  padding: 32rpx 28rpx;
  box-sizing: border-box;
}

.summary-card {
  background: #ffffff;
  border: 2rpx solid #b9c5d5;
  border-radius: 14rpx;
  padding: 32rpx;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}

.summary-icon {
  width: 78rpx;
  height: 78rpx;
  border-radius: 20rpx;
  background: #e2f3ff;
  color: #079ee8;
  display: flex;
  align-items: center;
  justify-content: center;
}

.summary-symbol {
  font-size: 36rpx;
}

.summary-copy {
  flex: 1;
  margin-left: 24rpx;
}

.summary-title {
  display: block;
  color: #111a2b;
  font-size: 28rpx;
  font-weight: 800;
}

.summary-time {
  display: block;
  color: #333d4d;
  font-size: 24rpx;
  margin-top: 10rpx;
}

.confidence {
  width: 100%;
  margin-top: 30rpx;
  display: flex;
  align-items: center;
  gap: 18rpx;
}

.confidence-label {
  width: 150rpx;
  font-size: 24rpx;
  color: #263140;
  font-weight: 700;
}

.bar-track {
  flex: 1;
  height: 12rpx;
  border-radius: 999rpx;
  background: #d9ecfb;
  overflow: hidden;
}

.bar-fill {
  width: 85%;
  height: 100%;
  background: #079ee8;
}

.confidence-value {
  width: 70rpx;
  color: #079ee8;
  font-size: 24rpx;
}

.section-title {
  display: block;
  margin: 40rpx 8rpx 20rpx;
  color: #071225;
  font-size: 38rpx;
  font-weight: 900;
}

.source-image {
  width: 100%;
  height: 430rpx;
  border-radius: 12rpx;
  border: 2rpx solid #aeb9c9;
}

.form-card {
  background: #ffffff;
  border: 2rpx solid #b9c5d5;
  border-radius: 14rpx;
  padding: 46rpx;
  position: relative;
  overflow: hidden;
}

.top-line {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 8rpx;
  background: #079ee8;
}

.field {
  margin-bottom: 28rpx;
}

.label {
  display: block;
  color: #273142;
  font-size: 24rpx;
  font-weight: 700;
  margin-bottom: 12rpx;
}

.required::after {
  content: " ●";
  color: #c81924;
}

.input,
.input-with-action {
  height: 72rpx;
  border: 2rpx solid #b8c4d3;
  border-radius: 8rpx;
  background: #f4f6fb;
  padding: 0 22rpx;
  box-sizing: border-box;
  font-size: 26rpx;
}

.active {
  border-color: #079ee8;
}

.divider {
  height: 2rpx;
  background: #e0e6ef;
  margin: 36rpx 0;
}

.input-with-action {
  display: flex;
  align-items: center;
}

.inner-input {
  flex: 1;
  height: 68rpx;
  font-size: 26rpx;
}

.copy-icon {
  color: #079ee8;
  font-size: 30rpx;
}

.bottom-actions {
  height: 112rpx;
  padding: 18rpx 28rpx;
  box-sizing: border-box;
  background: #ffffff;
  border-top: 1rpx solid #cbd4e0;
  display: flex;
  gap: 28rpx;
}

.danger-btn,
.primary-btn {
  height: 76rpx;
  border-radius: 12rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 27rpx;
}

.danger-btn {
  width: 210rpx;
  border: 2rpx solid #293445;
  color: #cf1d27;
}

.primary-btn {
  flex: 1;
  background: #079ee8;
  color: #ffffff;
  box-shadow: 0 8rpx 16rpx rgba(7, 158, 232, 0.22);
}
</style>
