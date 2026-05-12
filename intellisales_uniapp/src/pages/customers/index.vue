<template>
  <view class="page">
    <view class="topbar">
      <view class="brand-block">
        <text class="title">客户</text>
        <text class="subtitle">客户、联系人、关系状态统一查看</text>
      </view>
      <button class="add-btn" @click="openManualEntry">新增</button>
    </view>

    <view class="search-panel">
      <input class="search-input" placeholder="搜索客户、联系人、手机号" :value="keyword" @input="onKeywordInput" />
    </view>

    <scroll-view class="content" scroll-y>
      <view class="segment">
        <button class="segment-item active">全部</button>
        <button class="segment-item">重点</button>
        <button class="segment-item">待跟进</button>
        <button class="segment-item">风险</button>
      </view>

      <view class="summary-strip">
        <view class="summary-item">
          <text class="summary-number">128</text>
          <text class="summary-label">我的客户</text>
        </view>
        <view class="summary-item">
          <text class="summary-number">42</text>
          <text class="summary-label">本月新增</text>
        </view>
        <view class="summary-item">
          <text class="summary-number">18</text>
          <text class="summary-label">待补充</text>
        </view>
      </view>

      <view class="section-title-row">
        <text class="section-title">最近保存</text>
        <button class="link-btn" @click="openStatistics">看统计</button>
      </view>

      <button class="customer-item primary-customer" @click="openCustomerDetail">
        <view class="customer-avatar"><text>HF</text></view>
        <view class="customer-copy">
          <view class="customer-head">
            <text class="customer-name">华峰矿业</text>
            <text class="level">重点</text>
          </view>
          <text class="customer-sub">张总 · 采购负责人 · 今天新增</text>
          <view class="tag-row">
            <text class="tag ok">信息完整</text>
            <text class="tag">下周三报价</text>
          </view>
        </view>
      </button>

      <button class="customer-item" @click="openCustomerDetail">
        <view class="customer-avatar blue"><text>AC</text></view>
        <view class="customer-copy">
          <view class="customer-head">
            <text class="customer-name">Acme Corporation</text>
            <text class="level calm">核心</text>
          </view>
          <text class="customer-sub">Robert Chen · 采购副总裁 · 2 天前联系</text>
          <view class="tag-row">
            <text class="tag ok">关系稳定</text>
            <text class="tag warn">Q3 审查</text>
          </view>
        </view>
      </button>

      <button class="customer-item" @click="openCustomerDetail">
        <view class="customer-avatar gray"><text>GL</text></view>
        <view class="customer-copy">
          <view class="customer-head">
            <text class="customer-name">Global Logistics</text>
            <text class="level risk">待补齐</text>
          </view>
          <text class="customer-sub">缺少关键联系人 · 建议补充决策人</text>
          <view class="tag-row">
            <text class="tag warn">关系缺口</text>
            <text class="tag">AI 建议跟进</text>
          </view>
        </view>
      </button>

      <view class="section-title-row">
        <text class="section-title">AI 建议</text>
        <button class="link-btn" @click="openReview">去处理</button>
      </view>

      <view class="assistant-panel">
        <text class="assistant-title">今天优先处理 3 个客户</text>
        <text class="assistant-text">华峰矿业刚新增联系人，建议补全职位；Global Logistics 缺少关键联系人；TechCorp 超过 60 天未联系。</text>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="openAssistant"><text class="tab-icon">AI</text><text class="tab-text">首页</text></button>
      <button class="tab-item" @click="goHome"><text class="tab-icon">⌂</text><text class="tab-text">工作台</text></button>
      <button class="tab-item active-tab" @click="openCustomers"><text class="tab-icon">◇</text><text class="tab-text">客户</text></button>
      <button class="tab-item" @click="openStatistics"><text class="tab-icon">▦</text><text class="tab-text">统计</text></button>
      <button class="tab-item" @click="openMine"><text class="tab-icon">◉</text><text class="tab-text">我的</text></button>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'

const keyword = ref('')

function onKeywordInput(event) {
  keyword.value = event.detail.value
}

function goHome() { uni.redirectTo({ url: '/pages/home/index' }) }
function openAssistant() { uni.redirectTo({ url: '/pages/assistant/index' }) }
function openCustomers() { uni.redirectTo({ url: '/pages/customers/index' }) }
function openCustomerDetail() { uni.navigateTo({ url: '/pages/customer-detail/index' }) }
function openStatistics() { uni.navigateTo({ url: '/pages/statistics/index' }) }
function openMine() { uni.navigateTo({ url: '/pages/mine/index' }) }
function openManualEntry() { uni.navigateTo({ url: '/pages/manual-entry/index' }) }
function openReview() { uni.navigateTo({ url: '/pages/review/index' }) }
</script>

<style>
.page { min-height: 100vh; background: #eef3f8; }
.topbar { height: 112rpx; padding: 26rpx 30rpx 16rpx; box-sizing: border-box; display: flex; align-items: center; justify-content: space-between; }
.brand-block { display: flex; flex-direction: column; }
.title { display: block; color: #0f172a; font-size: 38rpx; font-weight: 900; line-height: 1; }
.subtitle { display: block; color: #64748b; font-size: 22rpx; margin-top: 10rpx; }
.add-btn { height: 68rpx; padding: 0 26rpx; border-radius: 24rpx; background: #2563eb; color: #ffffff; font-size: 25rpx; font-weight: 900; display: flex; align-items: center; justify-content: center; box-shadow: 0 14rpx 30rpx rgba(37, 99, 235, 0.2); }
.search-panel { padding: 4rpx 28rpx 12rpx; box-sizing: border-box; }
.search-input { height: 78rpx; border-radius: 26rpx; background: #ffffff; border: 1rpx solid #dbe6f0; padding: 0 24rpx; box-sizing: border-box; color: #0f172a; font-size: 25rpx; box-shadow: 0 12rpx 30rpx rgba(15, 23, 42, 0.05); }
.content { height: calc(100vh - 310rpx); padding: 8rpx 28rpx 34rpx; box-sizing: border-box; }
.segment { height: 76rpx; border-radius: 26rpx; background: #ffffff; border: 1rpx solid #dbe6f0; padding: 8rpx; box-sizing: border-box; display: flex; gap: 8rpx; box-shadow: 0 12rpx 30rpx rgba(15, 23, 42, 0.05); }
.segment-item { flex: 1; height: 58rpx; border-radius: 20rpx; color: #64748b; font-size: 23rpx; font-weight: 900; display: flex; align-items: center; justify-content: center; }
.segment-item.active { background: #dbeafe; color: #2563eb; }
.summary-strip { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 14rpx; margin-top: 18rpx; }
.summary-item { min-height: 122rpx; border-radius: 28rpx; background: #ffffff; border: 1rpx solid #dbe6f0; padding: 20rpx; box-sizing: border-box; box-shadow: 0 12rpx 30rpx rgba(15, 23, 42, 0.05); }
.summary-number { display: block; color: #0f172a; font-size: 38rpx; font-weight: 900; }
.summary-label { display: block; color: #64748b; font-size: 21rpx; margin-top: 8rpx; }
.section-title-row { margin: 36rpx 4rpx 18rpx; display: flex; align-items: center; justify-content: space-between; }
.section-title { color: #0f172a; font-size: 34rpx; font-weight: 900; }
.link-btn { color: #2563eb; font-size: 24rpx; font-weight: 900; }
.customer-item { width: 100%; min-height: 166rpx; border-radius: 32rpx; background: #ffffff; border: 1rpx solid #dbe6f0; padding: 24rpx; box-sizing: border-box; margin-bottom: 18rpx; display: flex; text-align: left; box-shadow: 0 14rpx 34rpx rgba(15, 23, 42, 0.06); }
.primary-customer { border-color: rgba(37, 99, 235, 0.38); }
.customer-avatar { width: 76rpx; height: 76rpx; border-radius: 26rpx; background: #dcfce7; color: #15803d; display: flex; align-items: center; justify-content: center; font-size: 25rpx; font-weight: 900; }
.customer-avatar.blue { background: #dbeafe; color: #1d4ed8; }
.customer-avatar.gray { background: #e2e8f0; color: #334155; }
.customer-copy { flex: 1; margin-left: 20rpx; }
.customer-head { display: flex; align-items: center; justify-content: space-between; }
.customer-name { color: #0f172a; font-size: 29rpx; font-weight: 900; max-width: 360rpx; }
.level { color: #15803d; background: #dcfce7; border-radius: 999rpx; padding: 8rpx 14rpx; font-size: 20rpx; font-weight: 900; }
.level.calm { color: #2563eb; background: #eff6ff; }
.level.risk { color: #c2410c; background: #ffedd5; }
.customer-sub { display: block; color: #64748b; font-size: 22rpx; margin-top: 10rpx; line-height: 1.45; }
.tag-row { display: flex; flex-wrap: wrap; gap: 10rpx; margin-top: 14rpx; }
.tag { border-radius: 999rpx; padding: 7rpx 13rpx; background: #f1f5f9; color: #475569; font-size: 20rpx; font-weight: 800; }
.tag.ok { background: #dcfce7; color: #15803d; }
.tag.warn { background: #ffedd5; color: #c2410c; }
.assistant-panel { border-radius: 34rpx; background: linear-gradient(145deg, #0f172a, #1d4ed8 72%, #38bdf8); padding: 30rpx; box-sizing: border-box; color: #ffffff; box-shadow: 0 24rpx 54rpx rgba(37, 99, 235, 0.24); }
.assistant-title { display: block; font-size: 32rpx; font-weight: 900; }
.assistant-text { display: block; color: rgba(255,255,255,.8); font-size: 24rpx; line-height: 1.6; margin-top: 14rpx; }
.tabbar { height: 114rpx; padding: 10rpx 14rpx 16rpx; box-sizing: border-box; background: rgba(255,255,255,.96); border-top: 1rpx solid #dbe6f0; display: flex; justify-content: space-between; }
.tab-item { width: 136rpx; height: 88rpx; border-radius: 26rpx; display: flex; flex-direction: column; align-items: center; justify-content: center; color: #64748b; }
.active-tab { background: #dbeafe; color: #2563eb; }
.tab-icon { font-size: 26rpx; font-weight: 900; }
.tab-text { font-size: 20rpx; font-weight: 800; margin-top: 6rpx; }
</style>
