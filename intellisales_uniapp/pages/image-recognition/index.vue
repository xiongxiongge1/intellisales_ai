<template>
  <view class="page">
    <view class="topbar">
      <button class="back-btn" @click="goHome">‹</button>
      <view class="title-block">
        <text class="title">图片识别</text>
        <text class="subtitle">上传名片、截图或客户资料</text>
      </view>
      <text class="status">待识别</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="upload-card">
        <view class="upload-head">
          <text class="upload-title">上传预览</text>
          <text class="upload-tip">请确保文字清晰</text>
        </view>
        <image class="preview-image" mode="aspectFill" src="/static/images/screen___4_1.png" />
      </view>

      <view class="recognize-card">
        <text class="recognize-title">识别后将生成草稿</text>
        <text class="recognize-text">AI 会先抽取客户、联系人、职位、电话、邮箱和备注，不会直接写入 CRM。</text>
        <view class="step-row">
          <text class="step active">上传</text>
          <text class="step">识别</text>
          <text class="step">核对</text>
          <text class="step">保存</text>
        </view>
      </view>

      <button class="secondary-action">重新上传</button>
      <button class="primary-action" @click="openDraft">开始识别</button>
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
.page { min-height: 100vh; background:#eef3f8; }
.topbar { min-height:120rpx; padding:24rpx 28rpx 18rpx; box-sizing:border-box; display:flex; align-items:center; }
.back-btn { width:70rpx; height:70rpx; border-radius:22rpx; background:#ffffff; border:1rpx solid #dbe6f0; color:#0f172a; font-size:58rpx; line-height:1; display:flex; align-items:center; justify-content:center; }
.title-block { flex:1; margin-left:18rpx; }
.title { display:block; color:#0f172a; font-size:38rpx; font-weight:900; }
.subtitle { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.status { color:#2563eb; background:#eff6ff; border-radius:999rpx; padding:10rpx 16rpx; font-size:21rpx; font-weight:900; }
.content { height:calc(100vh - 120rpx); padding:8rpx 28rpx 40rpx; box-sizing:border-box; }
.upload-card, .recognize-card { background:#ffffff; border:1rpx solid #dbe6f0; border-radius:34rpx; padding:26rpx; box-sizing:border-box; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.upload-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:22rpx; }
.upload-title, .recognize-title { color:#0f172a; font-size:31rpx; font-weight:900; }
.upload-tip { color:#64748b; font-size:22rpx; }
.preview-image { width:100%; height:620rpx; border-radius:28rpx; }
.recognize-card { margin-top:22rpx; }
.recognize-text { display:block; color:#64748b; font-size:25rpx; line-height:1.6; margin-top:14rpx; }
.step-row { display:flex; gap:10rpx; flex-wrap:wrap; margin-top:22rpx; }
.step { border-radius:999rpx; padding:10rpx 18rpx; background:#f1f5f9; color:#64748b; font-size:22rpx; font-weight:900; }
.step.active { background:#dbeafe; color:#2563eb; }
.secondary-action, .primary-action { height:84rpx; border-radius:26rpx; display:flex; align-items:center; justify-content:center; font-size:27rpx; font-weight:900; margin-top:22rpx; }
.secondary-action { background:#ffffff; border:1rpx solid #cbd5e1; color:#334155; }
.primary-action { background:#2563eb; color:#ffffff; box-shadow:0 14rpx 30rpx rgba(37,99,235,.22); }
</style>
