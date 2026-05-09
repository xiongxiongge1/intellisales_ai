<template>
  <view class="page">
    <view class="topbar">
      <text class="top-icon">☰</text>
      <text class="brand">SmartOne</text>
      <text class="top-icon">⌕</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="headline-row">
        <view>
          <text class="page-title">确认信息</text>
          <text class="page-sub">请核对并补全以下缺失信息。</text>
        </view>
        <text class="missing-pill">△ 4项缺失</text>
      </view>

      <view class="section-card">
        <view class="section-head">
          <text class="section-icon">▦</text>
          <text class="section-title">客户信息</text>
        </view>
        <view class="section-body">
          <text class="label">公司名称</text>
          <input class="input readonly" value="TechNova Solutions LLC" />
          <text class="label error-label">行业 ⓘ</text>
          <button class="select-error">
            <text class="select-text">请选择行业...</text>
            <text class="select-arrow">⌄</text>
          </button>
          <text class="label">纳税人识别号 / VAT</text>
          <input class="input readonly" value="US-987654321" />
        </view>
      </view>

      <view class="section-card">
        <view class="section-head">
          <text class="section-icon">▣</text>
          <text class="section-title">联系人信息</text>
        </view>
        <view class="section-body">
          <text class="label">主要联系人</text>
          <input class="input readonly" value="Sarah Jenkins" />
          <text class="label error-label">直连电话 ⓘ</text>
          <view class="input-error">
            <input class="inner-input" placeholder="请输入电话号码" placeholder-class="error-placeholder" />
            <text class="edit-icon">✎</text>
          </view>
          <text class="label">电子邮箱</text>
          <input class="input readonly" value="s.jenkins@technova.com" />
        </view>
      </view>

      <view class="section-card">
        <view class="section-head">
          <text class="section-icon">◇</text>
          <text class="section-title">关系信息</text>
        </view>
        <view class="section-body grid-body">
          <view class="half-field">
            <text class="label">客户经理</text>
            <input class="input readonly" value="Alex Mercer" />
          </view>
          <view class="half-field">
            <text class="label">状态</text>
            <input class="input readonly" value="● Active" />
          </view>
          <view class="full-field">
            <text class="label error-label">合同类型 ⓘ</text>
            <button class="select-error">
              <text class="select-text">请选择合同类型...</text>
              <text class="select-arrow">⌄</text>
            </button>
          </view>
        </view>
      </view>

      <view class="section-card last-card">
        <view class="section-head">
          <text class="section-icon">▤</text>
          <text class="section-title">跟进记录</text>
        </view>
        <view class="section-body">
          <text class="label">最近互动</text>
          <input class="input readonly" value="Oct 24, 2023 - Initial Discovery Call" />
          <text class="label error-label">下一步计划 ⓘ</text>
          <textarea class="textarea-error" placeholder="Describe the next steps and objectives..." placeholder-class="error-placeholder" />
        </view>
      </view>
    </scroll-view>

    <view class="bottom-actions">
      <button class="save-btn" @click="openCustomer">保存并确认信息</button>
    </view>
  </view>
</template>

<script setup>
function openCustomer() {
  uni.navigateTo({ url: '/pages/customer-detail/index' })
}
</script>

<style>
.page {
  min-height: 100vh;
  background: #f4f6fb;
}

.topbar {
  height: 96rpx;
  padding: 0 30rpx;
  background: #079ee8;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 8rpx 18rpx rgba(15, 35, 70, 0.18);
}

.brand {
  font-size: 42rpx;
  font-weight: 900;
}

.top-icon {
  font-size: 40rpx;
}

.content {
  height: calc(100vh - 194rpx);
  padding: 26rpx 22rpx 36rpx;
  box-sizing: border-box;
}

.headline-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 28rpx;
}

.page-title {
  display: block;
  font-size: 32rpx;
  font-weight: 900;
}

.page-sub {
  display: block;
  color: #2f3948;
  font-size: 22rpx;
  margin-top: 12rpx;
}

.missing-pill {
  background: #ffe0dc;
  border: 1rpx solid #ef9b94;
  color: #b5121b;
  border-radius: 34rpx;
  padding: 14rpx 22rpx;
  font-size: 22rpx;
  font-weight: 800;
}

.section-card {
  background: #ffffff;
  border-radius: 14rpx;
  border: 1rpx solid #e0e6ef;
  overflow: hidden;
  margin-bottom: 28rpx;
}

.section-head {
  height: 74rpx;
  display: flex;
  align-items: center;
  padding: 0 24rpx;
  gap: 16rpx;
  border-bottom: 1rpx solid #dfe5ef;
}

.section-icon {
  color: #079ee8;
  font-size: 30rpx;
}

.section-title {
  font-size: 26rpx;
  font-weight: 900;
}

.section-body {
  padding: 20rpx 22rpx 24rpx;
}

.grid-body {
  display: flex;
  flex-wrap: wrap;
  gap: 20rpx;
}

.half-field {
  width: calc(50% - 10rpx);
}

.full-field {
  width: 100%;
}

.label {
  display: block;
  color: #5e6675;
  font-size: 21rpx;
  margin-bottom: 10rpx;
}

.error-label {
  color: #c81924;
  font-weight: 800;
}

.input,
.select-error,
.input-error {
  height: 68rpx;
  background: #f0f3fb;
  border: 1rpx solid #c8d1df;
  padding: 0 20rpx;
  box-sizing: border-box;
  font-size: 24rpx;
  color: #121b2d;
}

.select-error,
.input-error {
  border-color: #d7242d;
  background: #fff3f1;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.select-text,
.error-placeholder {
  color: #c8454d;
  font-size: 24rpx;
}

.select-arrow,
.edit-icon {
  color: #c81924;
  font-size: 30rpx;
}

.inner-input {
  flex: 1;
  height: 64rpx;
  font-size: 24rpx;
}

.textarea-error {
  width: 100%;
  min-height: 130rpx;
  background: #fff8f6;
  border: 1rpx solid #d7242d;
  padding: 20rpx;
  box-sizing: border-box;
  font-size: 24rpx;
}

.last-card {
  margin-bottom: 40rpx;
}

.bottom-actions {
  height: 98rpx;
  background: #f4f6fb;
  padding: 14rpx 22rpx;
  box-sizing: border-box;
}

.save-btn {
  height: 70rpx;
  border-radius: 10rpx;
  background: #079ee8;
  color: #ffffff;
  font-size: 24rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8rpx 16rpx rgba(7, 158, 232, 0.2);
}
</style>
