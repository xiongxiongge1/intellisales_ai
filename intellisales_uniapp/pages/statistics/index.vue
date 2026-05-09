<template>
  <view class="page">
    <view class="topbar">
      <text class="top-icon">☰</text>
      <text class="brand">SmartOne</text>
      <text class="top-icon">⌕</text>
    </view>

    <scroll-view class="content" scroll-y>
      <text class="page-title">数据概览</text>
      <text class="page-sub">您的实时销售表现</text>

      <view class="big-card">
        <view class="card-title-row">
          <text class="blue-icon">♙</text>
          <text class="card-title">我的客户总数</text>
        </view>
        <view class="total-row">
          <text class="total-number">1,482</text>
          <text class="growth-pill">↑ 本周新增 24</text>
        </view>
      </view>

      <view class="grid-row">
        <button class="coverage-card" @click="openRelationMap">
          <view class="card-title-row">
            <text class="white-icon">○</text>
            <text class="white-title">关键联系人覆盖率</text>
          </view>
          <text class="percent">86%</text>
          <text class="percent-sub">Key Contacts</text>
          <view class="progress-track">
            <view class="progress-fill"></view>
          </view>
        </button>

        <view class="activity-card">
          <view class="card-title-row">
            <text class="blue-icon">▥</text>
            <text class="card-title">活跃度</text>
          </view>
          <view class="bar-chart">
            <text class="bar bar-a"></text>
            <text class="bar bar-b"></text>
            <text class="bar bar-c"></text>
            <text class="bar bar-d"></text>
            <text class="bar bar-e"></text>
          </view>
          <view class="week-row">
            <text>一</text><text>二</text><text>三</text><text>四</text><text>五</text>
          </view>
        </view>
      </view>

      <view class="risk-card">
        <view class="risk-head">
          <view class="card-title-row">
            <text class="risk-icon">△</text>
            <text class="risk-title">长期未联系客户</text>
          </view>
          <text class="link-text">查看全部</text>
        </view>
        <view class="risk-item">
          <view class="initial red">TC</view>
          <view class="risk-copy">
            <text class="risk-name">TechCorp Industries</text>
            <text class="risk-sub red-text">最后联系: 62 天前</text>
          </view>
          <button class="call-btn">☎</button>
        </view>
        <view class="risk-item">
          <view class="initial gray">GL</view>
          <view class="risk-copy">
            <text class="risk-name">Global Logistics</text>
            <text class="risk-sub">最后联系: 45 天前</text>
          </view>
          <button class="call-btn">☎</button>
        </view>
        <view class="risk-item last-item">
          <view class="initial purple">NW</view>
          <view class="risk-copy">
            <text class="risk-name">New Wave Partners</text>
            <text class="risk-sub">最后联系: 38 天前</text>
          </view>
          <button class="call-btn">☎</button>
        </view>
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
      <button class="tab-item active-tab" @click="openStatistics">
        <text class="tab-icon">▥</text>
        <text class="tab-text">统计</text>
      </button>
      <button class="tab-item" @click="openMine">
        <text class="tab-icon">♙</text>
        <text class="tab-text">我的</text>
      </button>
    </view>
  </view>
</template>

<script setup>
function goHome() {
  uni.navigateTo({ url: '/pages/home/index' })
}

function openCustomer() {
  uni.navigateTo({ url: '/pages/customer-detail/index' })
}

function openStatistics() {
  uni.redirectTo({ url: '/pages/statistics/index' })
}

function openMine() {
  uni.navigateTo({ url: '/pages/mine/index' })
}

function openRelationMap() {
  uni.navigateTo({ url: '/pages/relation-map/index' })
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

.page-title {
  display: block;
  color: #071225;
  font-size: 38rpx;
  font-weight: 900;
}

.page-sub {
  display: block;
  color: #767f8f;
  font-size: 28rpx;
  margin-top: 12rpx;
}

.big-card,
.activity-card,
.risk-card {
  background: #ffffff;
  border-radius: 24rpx;
  box-shadow: 0 8rpx 26rpx rgba(9, 18, 34, 0.05);
}

.big-card {
  margin-top: 58rpx;
  padding: 50rpx 40rpx;
}

.card-title-row {
  display: flex;
  align-items: center;
  gap: 16rpx;
}

.blue-icon {
  color: #079ee8;
  font-size: 30rpx;
}

.card-title {
  color: #303949;
  font-size: 27rpx;
}

.total-row {
  display: flex;
  align-items: center;
  gap: 28rpx;
  margin-top: 56rpx;
}

.total-number {
  color: #141b29;
  font-size: 72rpx;
  font-weight: 900;
}

.growth-pill {
  color: #079ee8;
  background: #dfefff;
  border-radius: 26rpx;
  padding: 10rpx 20rpx;
  font-size: 24rpx;
  font-weight: 800;
}

.grid-row {
  margin-top: 28rpx;
  display: flex;
  gap: 24rpx;
}

.coverage-card,
.activity-card {
  width: calc(50% - 12rpx);
  min-height: 310rpx;
  border-radius: 22rpx;
  padding: 34rpx;
  box-sizing: border-box;
}

.coverage-card {
  background: #079ee8;
  color: #ffffff;
  text-align: left;
}

.white-icon,
.white-title {
  color: #ffffff;
  font-size: 26rpx;
}

.percent {
  display: block;
  color: #ffffff;
  font-size: 70rpx;
  font-weight: 900;
  margin-top: 58rpx;
}

.percent-sub {
  display: block;
  color: rgba(255, 255, 255, 0.86);
  font-size: 24rpx;
}

.progress-track {
  margin-top: 64rpx;
  height: 14rpx;
  border-radius: 999rpx;
  background: rgba(255, 255, 255, 0.22);
  overflow: hidden;
}

.progress-fill {
  width: 86%;
  height: 100%;
  background: #ffffff;
}

.bar-chart {
  height: 150rpx;
  margin-top: 60rpx;
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
}

.bar {
  width: 42rpx;
  border-radius: 4rpx 4rpx 0 0;
}

.bar-a { height: 54rpx; background: #e2e7f2; }
.bar-b { height: 94rpx; background: #9bd6ef; }
.bar-c { height: 130rpx; background: #50b7e8; }
.bar-d { height: 152rpx; background: #079ee8; }
.bar-e { height: 72rpx; background: #079ee8; }

.week-row {
  display: flex;
  justify-content: space-around;
  color: #7d8796;
  font-size: 22rpx;
  margin-top: 18rpx;
}

.risk-card {
  margin-top: 38rpx;
  overflow: hidden;
}

.risk-head {
  height: 96rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 34rpx;
  border-bottom: 1rpx solid #dfe5ef;
}

.risk-icon {
  color: #c81924;
  font-size: 30rpx;
}

.risk-title {
  font-size: 32rpx;
  font-weight: 900;
}

.link-text {
  color: #079ee8;
  font-size: 24rpx;
}

.risk-item {
  min-height: 132rpx;
  padding: 24rpx 34rpx;
  display: flex;
  align-items: center;
  border-bottom: 1rpx solid #e9edf5;
}

.last-item {
  border-bottom: 0;
}

.initial {
  width: 66rpx;
  height: 66rpx;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28rpx;
  font-weight: 900;
}

.red {
  background: #ffd9d7;
  color: #a9111b;
}

.gray {
  background: #dfeaf1;
  color: #071225;
}

.purple {
  background: #dce4ff;
  color: #071b55;
}

.risk-copy {
  flex: 1;
  margin-left: 28rpx;
}

.risk-name {
  display: block;
  color: #071225;
  font-size: 30rpx;
  font-weight: 700;
}

.risk-sub {
  display: block;
  color: #7d8796;
  font-size: 24rpx;
  margin-top: 8rpx;
}

.red-text {
  color: #c81924;
}

.call-btn {
  width: 64rpx;
  height: 64rpx;
  border-radius: 50%;
  border: 2rpx solid #bdc7d6;
  color: #6f7a8a;
  display: flex;
  align-items: center;
  justify-content: center;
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
