<template>
  <view class="page">
    <view class="topbar">
      <text class="top-icon">☰</text>
      <text class="brand">智捷销售</text>
      <text class="top-icon">⌕</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="customer-card">
        <view class="company-icon">
          <text class="company-symbol">▦</text>
        </view>
        <view class="company-main">
          <view class="company-row">
            <text class="company-name">Acme Corporation</text>
            <text class="tag">核心客户</text>
          </view>
          <text class="industry">制造业</text>
          <view class="metric-row">
            <view class="metric-item">
              <text class="metric-label">年营收</text>
              <text class="metric-value">$50M+</text>
            </view>
            <view class="metric-split"></view>
            <view class="metric-item">
              <text class="metric-label">所在地</text>
              <text class="metric-dark">Seattle, WA</text>
            </view>
          </view>
        </view>
      </view>

      <view class="panel">
        <view class="panel-head">
          <view class="head-left">
            <text class="panel-icon">▣</text>
            <text class="panel-title">关键联系人</text>
          </view>
          <button class="add-btn">＋</button>
        </view>
        <view class="contact-row">
          <image class="avatar-img" mode="aspectFill" src="/static/images/screen.png" />
          <view class="contact-copy">
            <text class="contact-name">Robert Chen</text>
            <text class="contact-role">采购副总裁</text>
          </view>
          <text class="mail-icon">□</text>
        </view>
        <view class="contact-row last-row">
          <image class="avatar-img" mode="aspectFill" src="/static/images/screen___1_1.png" />
          <view class="contact-copy">
            <text class="contact-name">Sarah Jenkins</text>
            <text class="contact-role">运营总监</text>
          </view>
          <text class="mail-icon">□</text>
        </view>
      </view>

      <view class="panel">
        <view class="panel-head">
          <view class="head-left">
            <text class="panel-icon">▤</text>
            <text class="panel-title">负责人</text>
          </view>
        </view>
        <view class="owner-card">
          <view class="owner-avatar">
            <text class="owner-initial">JD</text>
          </view>
          <view>
            <text class="owner-name">Jane Doe</text>
            <text class="owner-role">高级企业客户经理</text>
          </view>
        </view>
      </view>

      <view class="panel">
        <view class="panel-head">
          <view class="head-left">
            <text class="panel-icon">≡</text>
            <text class="panel-title">关系备注</text>
          </view>
          <button class="edit-btn">编辑</button>
        </view>
        <view class="remark-box">
          <text class="remark-text">Acme目前正在评估其第三季度的供应链需求。Robert表示他们希望整合供应商。我们需要在下个月前提交综合物流方案。如果我们达到即将到来的SLA目标，这是一个具有强大扩展潜力的高优先级客户。</text>
          <view class="tag-row">
            <text class="small-pill">◇ 追加销售机会</text>
            <text class="small-pill">△ Q3 审查</text>
          </view>
        </view>
      </view>

      <view class="panel timeline-panel">
        <view class="panel-head">
          <view class="head-left">
            <text class="panel-icon">↺</text>
            <text class="panel-title">活动时间线</text>
          </view>
        </view>
        <view class="timeline-item active-time">
          <text class="time-date">2023年10月24日 - 下午2:00</text>
          <text class="time-title">初步沟通电话与采购部</text>
          <text class="time-body">讨论了整合方案的初步要求。Sarah要求提供技术简报。</text>
        </view>
        <view class="timeline-item">
          <text class="time-date">2023年10月15日 - 上午10:30</text>
          <text class="time-title">邮件已发送</text>
          <text class="time-body">发送了第二季度绩效报告，并提议了第三季度同步会议的时间。</text>
        </view>
        <view class="timeline-item">
          <text class="time-date">2023年9月28日</text>
          <text class="time-title">合同续约</text>
          <text class="time-body">基础合同续约12个月。</text>
        </view>
        <button class="history-btn">查看完整历史记录</button>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="goHome">
        <text class="tab-icon">⌂</text>
        <text class="tab-text">首页</text>
      </button>
      <button class="tab-item active-tab" @click="openCustomer">
        <text class="tab-icon">♙</text>
        <text class="tab-text">客户</text>
      </button>
      <button class="tab-item" @click="openStatistics">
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
  uni.redirectTo({ url: '/pages/customer-detail/index' })
}

function openStatistics() {
  uni.navigateTo({ url: '/pages/statistics/index' })
}

function openMine() {
  uni.navigateTo({ url: '/pages/mine/index' })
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
  font-size: 42rpx;
  font-weight: 900;
}

.top-icon {
  font-size: 42rpx;
}

.content {
  height: calc(100vh - 214rpx);
  padding: 28rpx 22rpx 34rpx;
  box-sizing: border-box;
}

.customer-card,
.panel {
  background: #ffffff;
  border: 1rpx solid #e0e6ef;
  border-radius: 18rpx;
  box-shadow: 0 8rpx 22rpx rgba(9, 18, 34, 0.06);
}

.customer-card {
  padding: 22rpx;
  display: flex;
  align-items: center;
}

.company-icon {
  width: 116rpx;
  height: 116rpx;
  border-radius: 12rpx;
  background: #e8ebf5;
  color: #079ee8;
  display: flex;
  align-items: center;
  justify-content: center;
}

.company-symbol {
  font-size: 54rpx;
}

.company-main {
  flex: 1;
  margin-left: 28rpx;
}

.company-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.company-name {
  font-size: 33rpx;
  font-weight: 900;
}

.tag {
  color: #079ee8;
  background: #dff2ff;
  border-radius: 24rpx;
  padding: 9rpx 18rpx;
  font-size: 20rpx;
}

.industry {
  display: block;
  color: #3e4757;
  font-size: 24rpx;
  margin-top: 14rpx;
}

.metric-row {
  display: flex;
  align-items: center;
  margin-top: 26rpx;
}

.metric-item {
  flex: 1;
}

.metric-label {
  display: block;
  color: #8892a1;
  font-size: 20rpx;
}

.metric-value {
  display: block;
  color: #079ee8;
  font-size: 28rpx;
  font-weight: 800;
  margin-top: 6rpx;
}

.metric-dark {
  display: block;
  color: #172033;
  font-size: 25rpx;
  margin-top: 6rpx;
}

.metric-split {
  width: 1rpx;
  height: 54rpx;
  background: #dde4ed;
  margin: 0 22rpx;
}

.panel {
  margin-top: 28rpx;
  padding: 0 24rpx 24rpx;
}

.panel-head {
  height: 74rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1rpx solid #dfe5ef;
}

.head-left {
  display: flex;
  align-items: center;
  gap: 14rpx;
}

.panel-icon {
  color: #079ee8;
  font-size: 30rpx;
}

.panel-title {
  font-size: 28rpx;
  font-weight: 900;
}

.add-btn,
.edit-btn {
  color: #079ee8;
  font-size: 28rpx;
}

.contact-row {
  display: flex;
  align-items: center;
  padding: 24rpx 0;
  border-bottom: 1rpx solid #edf1f7;
}

.last-row {
  border-bottom: 0;
}

.avatar-img {
  width: 66rpx;
  height: 66rpx;
  border-radius: 50%;
}

.contact-copy {
  flex: 1;
  margin-left: 24rpx;
}

.contact-name,
.owner-name {
  display: block;
  color: #111a2b;
  font-size: 26rpx;
}

.contact-role,
.owner-role {
  display: block;
  color: #5e6675;
  font-size: 21rpx;
  margin-top: 6rpx;
}

.mail-icon {
  color: #079ee8;
  font-size: 30rpx;
}

.owner-card {
  margin-top: 22rpx;
  background: #eef1fb;
  border-radius: 12rpx;
  padding: 22rpx;
  display: flex;
  align-items: center;
}

.owner-avatar {
  width: 70rpx;
  height: 70rpx;
  border-radius: 50%;
  background: #079ee8;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 24rpx;
}

.owner-initial {
  font-weight: 900;
}

.remark-box {
  margin-top: 18rpx;
  background: #f7f8fd;
  border-radius: 12rpx;
  padding: 24rpx;
}

.remark-text {
  color: #172033;
  font-size: 25rpx;
  line-height: 1.75;
}

.tag-row {
  display: flex;
  gap: 14rpx;
  margin-top: 24rpx;
}

.small-pill {
  background: #e4e8f2;
  color: #465162;
  font-size: 20rpx;
  padding: 8rpx 16rpx;
  border-radius: 20rpx;
}

.timeline-item {
  border-left: 4rpx solid #dde4ef;
  padding: 0 0 32rpx 34rpx;
  margin-left: 22rpx;
  position: relative;
}

.timeline-item::before {
  content: "";
  position: absolute;
  left: -10rpx;
  top: 0;
  width: 16rpx;
  height: 16rpx;
  border-radius: 50%;
  background: #d5dbea;
}

.active-time::before {
  background: #079ee8;
}

.time-date {
  color: #828c9b;
  font-size: 21rpx;
}

.time-title {
  display: block;
  color: #111a2b;
  font-weight: 900;
  font-size: 27rpx;
  margin-top: 10rpx;
}

.time-body {
  display: block;
  color: #303949;
  font-size: 24rpx;
  line-height: 1.6;
  margin-top: 12rpx;
}

.history-btn {
  height: 60rpx;
  border: 1rpx solid #aeb9c9;
  border-radius: 10rpx;
  color: #079ee8;
  font-size: 23rpx;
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
