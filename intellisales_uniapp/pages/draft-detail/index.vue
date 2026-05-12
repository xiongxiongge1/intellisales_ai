<template>
  <view class="page">
    <view class="topbar">
      <button class="back-btn" @click="goHome">‹</button>
      <view class="title-block">
        <text class="title">识别草稿</text>
        <text class="subtitle">核对 OCR 和结构化字段</text>
      </view>
      <text class="status">待完善</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="source-card">
        <view class="source-head">
          <text class="source-title">名片图像参考</text>
          <text class="source-action">放大</text>
        </view>
        <image class="source-image" mode="aspectFill" src="/static/images/screen___4_1.png" />
      </view>

      <view class="ocr-card">
        <view class="card-head">
          <text class="card-title">原始识别文本</text>
          <text class="confidence">85%</text>
        </view>
        <textarea class="ocr-text" :value="ocrText" />
      </view>

      <view class="field-card">
        <view class="card-head">
          <text class="card-title">字段精修</text>
          <text class="hint">可编辑</text>
        </view>
        <view class="field">
          <text class="label">姓名</text>
          <input class="input" value="张伟" />
        </view>
        <view class="field">
          <text class="label">职位</text>
          <input class="input" value="技术总监" />
        </view>
        <view class="field">
          <text class="label">公司</text>
          <input class="input" value="智汇科技（北京）有限公司" />
        </view>
        <view class="field">
          <text class="label">手机</text>
          <input class="input" value="+86 138 0013 8000" />
        </view>
      </view>
    </scroll-view>

    <view class="bottom-actions">
      <button class="secondary-btn">保存草稿</button>
      <button class="primary-btn" @click="openReview">去确认</button>
    </view>
  </view>
</template>

<script setup>
const ocrText = '张伟\n技术总监\n智汇科技（北京）有限公司\n手机：+86 138 0013 8000\n邮箱：zhangwei@smarttech.com'

function goHome() {
  uni.navigateTo({ url: '/pages/home/index' })
}

function openReview() {
  uni.navigateTo({ url: '/pages/review/index' })
}
</script>

<style>
.page { min-height: 100vh; background: #eef3f8; }
.topbar { min-height: 120rpx; padding: 24rpx 28rpx 18rpx; box-sizing: border-box; display: flex; align-items: center; }
.back-btn { width: 70rpx; height: 70rpx; border-radius: 22rpx; background: #ffffff; border: 1rpx solid #dbe6f0; color: #0f172a; font-size: 58rpx; line-height: 1; display:flex; align-items:center; justify-content:center; }
.title-block { flex: 1; margin-left: 18rpx; }
.title { display:block; color:#0f172a; font-size:38rpx; font-weight:900; }
.subtitle { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.status, .confidence, .hint { background:#eff6ff; color:#2563eb; border-radius:999rpx; padding:10rpx 16rpx; font-size:21rpx; font-weight:900; }
.content { height: calc(100vh - 236rpx); padding: 8rpx 28rpx 34rpx; box-sizing: border-box; }
.source-card, .ocr-card, .field-card { background:#ffffff; border:1rpx solid #dbe6f0; border-radius:32rpx; padding:26rpx; box-sizing:border-box; margin-bottom:22rpx; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.source-head, .card-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:18rpx; }
.source-title, .card-title { color:#0f172a; font-size:30rpx; font-weight:900; }
.source-action { color:#2563eb; font-size:24rpx; font-weight:800; }
.source-image { width:100%; height:420rpx; border-radius:26rpx; }
.ocr-text { width:100%; min-height:220rpx; background:#f8fafc; border:1rpx solid #dbe6f0; border-radius:24rpx; padding:22rpx; box-sizing:border-box; color:#0f172a; font-size:25rpx; line-height:1.7; }
.field { margin-top:20rpx; }
.label { display:block; color:#64748b; font-size:23rpx; margin-bottom:10rpx; }
.input { height:72rpx; background:#f8fafc; border:1rpx solid #dbe6f0; border-radius:20rpx; padding:0 20rpx; box-sizing:border-box; color:#0f172a; font-size:25rpx; }
.bottom-actions { height:116rpx; padding:18rpx 28rpx; box-sizing:border-box; background:rgba(255,255,255,.96); border-top:1rpx solid #dbe6f0; display:flex; gap:18rpx; }
.secondary-btn, .primary-btn { flex:1; height:78rpx; border-radius:24rpx; display:flex; align-items:center; justify-content:center; font-size:26rpx; font-weight:900; }
.secondary-btn { background:#eef2f7; color:#334155; }
.primary-btn { background:#2563eb; color:#ffffff; box-shadow:0 14rpx 30rpx rgba(37,99,235,.22); }
</style>
