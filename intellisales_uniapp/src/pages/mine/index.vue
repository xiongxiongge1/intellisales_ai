<template>
  <view class="page">
    <view class="topbar">
      <view class="brand-block">
        <text class="title">我的</text>
        <text class="subtitle">助手配置与调试</text>
      </view>
      <text class="status">本地</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="profile-card">
        <view class="avatar"><text>AI</text></view>
        <view class="profile-copy">
          <text class="profile-name">智能销售助手</text>
          <text class="profile-sub">面向销售录入、确认和关系维护</text>
        </view>
      </view>

      <view class="setting-card">
        <text class="card-title">接口配置</text>
        <text class="label">API Base URL</text>
        <input class="input" :value="apiBaseUrl" @input="onApiInput" />
        <button class="primary-btn" @click="saveApiBaseUrl">保存配置</button>
      </view>

      <view class="setting-card">
        <text class="card-title">录入偏好</text>
        <view class="pref-row">
          <text class="pref-label">确认后再入库</text>
          <text class="pref-state">已开启</text>
        </view>
        <view class="pref-row">
          <text class="pref-label">重复客户提醒</text>
          <text class="pref-state">已开启</text>
        </view>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="goHome"><text class="tab-icon">⌂</text><text class="tab-text">首页</text></button>
      <button class="tab-item" @click="openCustomer"><text class="tab-icon">◇</text><text class="tab-text">客户</text></button>
      <button class="tab-item" @click="openStatistics"><text class="tab-icon">▥</text><text class="tab-text">统计</text></button>
      <button class="tab-item active-tab" @click="openMine"><text class="tab-icon">○</text><text class="tab-text">我的</text></button>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'

const apiBaseUrl = ref(uni.getStorageSync('apiBaseUrl') || 'http://127.0.0.1:8000/api/v1')

function onApiInput(event) { apiBaseUrl.value = event.detail.value }
function saveApiBaseUrl() {
  uni.setStorageSync('apiBaseUrl', apiBaseUrl.value)
  uni.showToast({ title: '已保存', icon: 'none' })
}
function goHome() { uni.navigateTo({ url: '/pages/home/index' }) }
function openCustomer() { uni.navigateTo({ url: '/pages/customer-detail/index' }) }
function openStatistics() { uni.navigateTo({ url: '/pages/statistics/index' }) }
function openMine() { uni.redirectTo({ url: '/pages/mine/index' }) }
</script>

<style>
.page { min-height:100vh; background:#eef3f8; }
.topbar { height:112rpx; padding:26rpx 30rpx 16rpx; box-sizing:border-box; display:flex; align-items:center; justify-content:space-between; }
.title { display:block; color:#0f172a; font-size:38rpx; font-weight:900; line-height:1; }
.subtitle { display:block; color:#64748b; font-size:22rpx; margin-top:10rpx; }
.status { color:#2563eb; background:#dbeafe; border-radius:999rpx; padding:12rpx 18rpx; font-size:22rpx; font-weight:900; }
.content { height:calc(100vh - 226rpx); padding:10rpx 28rpx 34rpx; box-sizing:border-box; }
.profile-card, .setting-card { background:#ffffff; border:1rpx solid #dbe6f0; border-radius:34rpx; padding:26rpx; box-sizing:border-box; margin-bottom:20rpx; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.profile-card { display:flex; align-items:center; }
.avatar { width:86rpx; height:86rpx; border-radius:28rpx; background:#2563eb; color:#ffffff; display:flex; align-items:center; justify-content:center; font-size:28rpx; font-weight:900; }
.profile-copy { margin-left:20rpx; }
.profile-name { display:block; color:#0f172a; font-size:31rpx; font-weight:900; }
.profile-sub { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.card-title { display:block; color:#0f172a; font-size:30rpx; font-weight:900; margin-bottom:22rpx; }
.label { display:block; color:#64748b; font-size:23rpx; margin-bottom:10rpx; }
.input { height:76rpx; border-radius:22rpx; background:#f8fafc; border:1rpx solid #dbe6f0; padding:0 20rpx; box-sizing:border-box; color:#0f172a; font-size:24rpx; }
.primary-btn { margin-top:20rpx; height:76rpx; border-radius:24rpx; background:#2563eb; color:#ffffff; font-size:26rpx; font-weight:900; display:flex; align-items:center; justify-content:center; }
.pref-row { min-height:74rpx; border-bottom:1rpx solid #edf2f7; display:flex; align-items:center; justify-content:space-between; }
.pref-row:last-child { border-bottom:0; }
.pref-label { color:#0f172a; font-size:26rpx; font-weight:800; }
.pref-state { color:#16a34a; background:#dcfce7; border-radius:999rpx; padding:8rpx 14rpx; font-size:21rpx; font-weight:900; }
.tabbar { height:114rpx; padding:10rpx 24rpx 16rpx; box-sizing:border-box; background:rgba(255,255,255,.96); border-top:1rpx solid #dbe6f0; display:flex; justify-content:space-between; }
.tab-item { width:128rpx; height:88rpx; border-radius:26rpx; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#64748b; }
.active-tab { background:#dbeafe; color:#2563eb; }
.tab-icon { font-size:30rpx; font-weight:900; }
.tab-text { font-size:21rpx; font-weight:800; margin-top:6rpx; }
</style>
