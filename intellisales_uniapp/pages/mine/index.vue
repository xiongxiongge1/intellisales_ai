<template>
  <view class="page">
    <view class="topbar">
      <text class="top-icon">☰</text>
      <text class="brand">SmartOne</text>
      <text class="top-icon">⌕</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="profile-card">
        <view class="avatar">
          <text class="avatar-text">AI</text>
        </view>
        <view class="profile-copy">
          <text class="profile-name">智能销售助手</text>
          <text class="profile-sub">当前服务：intellisales_ai_service</text>
        </view>
      </view>

      <view class="setting-card">
        <text class="setting-title">接口配置</text>
        <text class="setting-label">API Base URL</text>
        <input class="setting-input" :value="apiBaseUrl" @input="onApiInput" />
        <button class="save-btn" @click="saveApiBaseUrl">保存配置</button>
      </view>

      <view class="setting-card">
        <text class="setting-title">开发说明</text>
        <text class="desc">所有请求统一通过 uni.request 发起，当前页面使用 uni.setStorageSync 与 uni.getStorageSync 保存本地配置。</text>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="goHome">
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
      <button class="tab-item active-tab" @click="openMine">
        <text class="tab-icon">♙</text>
        <text class="tab-text">我的</text>
      </button>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'

const apiBaseUrl = ref(uni.getStorageSync('apiBaseUrl') || 'http://127.0.0.1:8000/api/v1')

function onApiInput(event) {
  apiBaseUrl.value = event.detail.value
}

function saveApiBaseUrl() {
  uni.setStorageSync('apiBaseUrl', apiBaseUrl.value)
  uni.showToast({
    title: '已保存',
    icon: 'none'
  })
}

function goHome() {
  uni.navigateTo({ url: '/pages/home/index' })
}

function openCustomer() {
  uni.navigateTo({ url: '/pages/customer-detail/index' })
}

function openStatistics() {
  uni.navigateTo({ url: '/pages/statistics/index' })
}

function openMine() {
  uni.redirectTo({ url: '/pages/mine/index' })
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
  font-size: 38rpx;
  font-weight: 900;
}

.top-icon {
  font-size: 42rpx;
}

.content {
  height: calc(100vh - 214rpx);
  padding: 36rpx 30rpx;
  box-sizing: border-box;
}

.profile-card,
.setting-card {
  background: #ffffff;
  border-radius: 20rpx;
  box-shadow: 0 8rpx 26rpx rgba(9, 18, 34, 0.05);
}

.profile-card {
  padding: 34rpx;
  display: flex;
  align-items: center;
}

.avatar {
  width: 96rpx;
  height: 96rpx;
  border-radius: 50%;
  background: #079ee8;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
}

.avatar-text {
  font-size: 34rpx;
  font-weight: 900;
}

.profile-copy {
  margin-left: 28rpx;
}

.profile-name {
  display: block;
  font-size: 34rpx;
  font-weight: 900;
}

.profile-sub {
  display: block;
  color: #687384;
  font-size: 23rpx;
  margin-top: 10rpx;
}

.setting-card {
  margin-top: 30rpx;
  padding: 34rpx;
}

.setting-title {
  display: block;
  color: #071225;
  font-size: 31rpx;
  font-weight: 900;
  margin-bottom: 26rpx;
}

.setting-label {
  display: block;
  color: #5e6675;
  font-size: 23rpx;
  margin-bottom: 12rpx;
}

.setting-input {
  height: 72rpx;
  border: 1rpx solid #bdc7d6;
  border-radius: 10rpx;
  background: #f6f8fc;
  padding: 0 20rpx;
  font-size: 24rpx;
}

.save-btn {
  margin-top: 24rpx;
  height: 72rpx;
  border-radius: 10rpx;
  background: #079ee8;
  color: #ffffff;
  font-size: 26rpx;
  display: flex;
  align-items: center;
  justify-content: center;
}

.desc {
  color: #303949;
  font-size: 25rpx;
  line-height: 1.7;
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
