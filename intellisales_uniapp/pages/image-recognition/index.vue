<template>
  <view class="page">
    <view class="topbar">
      <button class="back-btn" @click="goHome">‹</button>
      <text class="title">图片识别</text>
      <text class="right-space"></text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="preview-card">
        <view class="preview-head">
          <text class="preview-title">上传预览</text>
          <text class="status-pill">待识别</text>
        </view>
        <view class="image-panel">
          <image class="preview-image" mode="aspectFill" src="/static/images/screen___4_1.png" />
        </view>
        <text class="tip">请确认图片清晰可见，以确保识别准确率。</text>
      </view>

      <button class="secondary-btn">
        <text class="btn-icon">⇧</text>
        <text class="btn-text">重新上传</text>
      </button>
      <button class="primary-btn" @click="openDraft">
        <text class="btn-icon">▣</text>
        <text class="btn-text">开始识别</text>
      </button>
    </scroll-view>
  </view>
</template>

<script setup>
function goHome() {
  uni.navigateTo({ url: '/pages/home/index' })
}

function openDraft() {
  uni.navigateTo({ url: '/pages/draft-detail/index' })
}
</script>

<style>
.page {
  min-height: 100vh;
  background: #f4f6fb;
}

.topbar {
  height: 112rpx;
  background: #079ee8;
  color: #ffffff;
  display: flex;
  align-items: center;
  padding: 0 34rpx;
  box-sizing: border-box;
  box-shadow: 0 8rpx 18rpx rgba(15, 35, 70, 0.18);
}

.back-btn {
  width: 82rpx;
  color: #d8f1ff;
  font-size: 64rpx;
  line-height: 1;
  text-align: left;
}

.title {
  flex: 1;
  font-size: 50rpx;
  font-weight: 900;
}

.right-space {
  width: 82rpx;
}

.content {
  height: calc(100vh - 112rpx);
  padding: 250rpx 30rpx 40rpx;
  box-sizing: border-box;
}

.preview-card {
  border: 2rpx solid #b9c5d5;
  border-radius: 18rpx;
  overflow: hidden;
  background: #ffffff;
}

.preview-head {
  height: 104rpx;
  padding: 0 34rpx;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 2rpx solid #c9d2df;
}

.preview-title {
  font-size: 38rpx;
  font-weight: 900;
}

.status-pill {
  background: #dff2ff;
  color: #079ee8;
  font-size: 25rpx;
  font-weight: 800;
  padding: 14rpx 28rpx;
  border-radius: 30rpx;
}

.image-panel {
  background: #eef4ff;
  padding: 36rpx;
}

.preview-image {
  width: 100%;
  height: 660rpx;
  border-radius: 8rpx;
  box-shadow: 0 4rpx 12rpx rgba(9, 18, 34, 0.26);
}

.tip {
  display: block;
  padding: 38rpx 20rpx 42rpx;
  text-align: center;
  color: #1f2937;
  font-size: 26rpx;
}

.secondary-btn,
.primary-btn {
  margin-top: 40rpx;
  height: 84rpx;
  border-radius: 8rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 18rpx;
  font-size: 31rpx;
}

.secondary-btn {
  border: 2rpx solid #263140;
  color: #162033;
}

.primary-btn {
  background: #079ee8;
  color: #ffffff;
}
</style>
