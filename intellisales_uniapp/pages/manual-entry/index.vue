<template>
  <view class="page">
    <view class="topbar">
      <text class="top-icon">☰</text>
      <text class="brand">SmartOne</text>
      <text class="top-icon">⌕</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="title-row">
        <text class="page-title">手动录入信息</text>
        <button class="cancel-btn" @click="goBack">
          <text class="cancel-icon">×</text>
          <text class="cancel-text">取消</text>
        </button>
      </view>

      <view class="form-card">
        <view class="field">
          <text class="label">客户名称</text>
          <view class="input-shell">
            <text class="input-icon">▦</text>
            <input class="input" placeholder="请输入完整公司或客户名称" placeholder-class="placeholder" />
          </view>
        </view>

        <view class="field">
          <text class="label">联系人</text>
          <view class="input-shell">
            <text class="input-icon">♙</text>
            <input class="input" placeholder="请输入联系人姓名" placeholder-class="placeholder" />
          </view>
        </view>

        <view class="field">
          <text class="label">联系电话</text>
          <view class="input-shell">
            <text class="input-icon">☎</text>
            <input class="input" type="number" placeholder="请输入手机或座机号码" placeholder-class="placeholder" />
          </view>
        </view>

        <view class="field">
          <text class="label">初步意向</text>
          <button class="select-shell">
            <text class="select-placeholder">请选择初步意向</text>
            <text class="select-arrow">⌄</text>
          </button>
        </view>

        <view class="field">
          <text class="label">沟通内容记录</text>
          <textarea class="textarea" placeholder="请详细记录本次沟通的核心内容、客户痛点及下一步计划..." placeholder-class="placeholder" />
          <text class="hint">尽量详尽描述，有助于后续跟进分析</text>
        </view>

        <view class="field">
          <text class="label">附件（可选）</text>
          <button class="upload-box">
            <text class="upload-icon">☁</text>
            <text class="upload-main">点击或拖拽文件上传</text>
            <text class="upload-sub">支持名片扫描件、合同草稿等（最大 10MB）</text>
          </button>
        </view>
      </view>
    </scroll-view>

    <view class="bottom-actions">
      <button class="reset-btn">重置</button>
      <button class="submit-btn" @click="openReview">
        <text class="submit-icon">✓</text>
        <text class="submit-text">提交录入</text>
      </button>
    </view>
  </view>
</template>

<script setup>
function goBack() {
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
  height: 104rpx;
  padding: 0 36rpx;
  background: #079ee8;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.brand {
  font-size: 46rpx;
  font-weight: 900;
}

.top-icon {
  font-size: 46rpx;
}

.content {
  height: calc(100vh - 208rpx);
  box-sizing: border-box;
  padding: 42rpx 28rpx 32rpx;
}

.title-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.page-title {
  font-size: 42rpx;
  font-weight: 900;
  color: #071225;
}

.cancel-btn {
  display: flex;
  align-items: center;
  gap: 20rpx;
  color: #303949;
}

.cancel-icon {
  font-size: 44rpx;
}

.cancel-text {
  font-size: 26rpx;
}

.form-card {
  margin-top: 48rpx;
  background: #ffffff;
  border-radius: 18rpx;
  padding: 46rpx;
  box-shadow: 0 8rpx 24rpx rgba(15, 35, 70, 0.05);
}

.field {
  margin-bottom: 42rpx;
}

.field:last-child {
  margin-bottom: 0;
}

.label {
  display: block;
  font-size: 34rpx;
  font-weight: 900;
  margin-bottom: 20rpx;
}

.input-shell,
.select-shell {
  height: 72rpx;
  border: 2rpx solid #b8c4d3;
  border-radius: 8rpx;
  background: #ffffff;
  display: flex;
  align-items: center;
  padding: 0 24rpx;
  box-sizing: border-box;
}

.input-icon {
  width: 44rpx;
  color: #263140;
  font-size: 32rpx;
}

.input {
  flex: 1;
  height: 68rpx;
  font-size: 26rpx;
  color: #111a2b;
}

.placeholder,
.select-placeholder {
  color: #8a94a3;
  font-size: 26rpx;
}

.select-shell {
  justify-content: space-between;
}

.select-arrow {
  color: #263140;
  font-size: 34rpx;
}

.textarea {
  width: 100%;
  min-height: 250rpx;
  border: 2rpx solid #b8c4d3;
  border-radius: 8rpx;
  padding: 28rpx;
  box-sizing: border-box;
  font-size: 27rpx;
  color: #111a2b;
}

.hint {
  display: block;
  text-align: right;
  color: #303949;
  font-size: 24rpx;
  margin-top: 20rpx;
}

.upload-box {
  height: 210rpx;
  border: 4rpx dashed #b8c4d3;
  border-radius: 8rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #283344;
}

.upload-icon {
  font-size: 54rpx;
}

.upload-main {
  font-size: 27rpx;
  margin-top: 16rpx;
}

.upload-sub {
  font-size: 23rpx;
  margin-top: 14rpx;
  color: #3e4757;
}

.bottom-actions {
  height: 104rpx;
  padding: 18rpx 28rpx;
  box-sizing: border-box;
  background: #ffffff;
  border-top: 1rpx solid #cbd4e0;
  display: flex;
  gap: 28rpx;
  justify-content: flex-end;
}

.reset-btn,
.submit-btn {
  height: 68rpx;
  border-radius: 8rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26rpx;
}

.reset-btn {
  width: 138rpx;
  border: 2rpx solid #293445;
  color: #1d2634;
}

.submit-btn {
  width: 230rpx;
  background: #079ee8;
  color: #ffffff;
  gap: 10rpx;
}
</style>
