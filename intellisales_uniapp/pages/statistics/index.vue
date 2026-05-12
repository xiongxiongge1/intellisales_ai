<template>
  <view class="page">
    <view class="topbar">
      <view class="brand-block">
        <text class="title">数据概览</text>
        <text class="subtitle">下一步该跟谁，一眼看清</text>
      </view>
      <text class="period">本周</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="metric-grid">
        <view class="metric-card">
          <text class="metric-label">我的客户</text>
          <text class="metric-number">1,482</text>
          <text class="metric-hint">本周新增 24</text>
        </view>
        <view class="metric-card">
          <text class="metric-label">待跟进</text>
          <text class="metric-number">18</text>
          <text class="metric-hint warn">7 个已超期</text>
        </view>
      </view>

      <view class="insight-card">
        <text class="insight-kicker">关系健康度</text>
        <text class="insight-title">关键联系人覆盖率 86%</text>
        <text class="insight-text">3 个高价值客户缺少决策人或采购负责人，建议优先补齐。</text>
        <view class="progress-track">
          <view class="progress-fill"></view>
        </view>
      </view>

      <view class="section-title-row">
        <text class="section-title">销售推进</text>
        <button class="link-text" @click="openCustomers">客户池</button>
      </view>

      <view class="funnel-card">
        <view class="funnel-row">
          <text class="funnel-name">新建客户</text>
          <view class="funnel-track"><view class="funnel-fill stage-one"></view></view>
          <text class="funnel-value">42</text>
        </view>
        <view class="funnel-row">
          <text class="funnel-name">已建关系</text>
          <view class="funnel-track"><view class="funnel-fill stage-two"></view></view>
          <text class="funnel-value">31</text>
        </view>
        <view class="funnel-row">
          <text class="funnel-name">有效跟进</text>
          <view class="funnel-track"><view class="funnel-fill stage-three"></view></view>
          <text class="funnel-value">19</text>
        </view>
        <view class="funnel-row">
          <text class="funnel-name">待确认商机</text>
          <view class="funnel-track"><view class="funnel-fill stage-four"></view></view>
          <text class="funnel-value">8</text>
        </view>
      </view>

      <view class="section-title-row">
        <text class="section-title">销售人员关系</text>
        <button class="link-text" @click="openRelationMap">图谱</button>
      </view>

      <view class="owner-card">
        <view class="owner-head">
          <view class="owner-avatar"><text>LC</text></view>
          <view class="owner-copy">
            <text class="owner-name">罗经理</text>
            <text class="owner-sub">负责 128 个客户 · 28 个重点联系人</text>
          </view>
          <text class="owner-score">92</text>
        </view>
        <view class="owner-metrics">
          <view class="owner-metric">
            <text class="owner-number">16</text>
            <text class="owner-label">本周跟进</text>
          </view>
          <view class="owner-metric">
            <text class="owner-number">7</text>
            <text class="owner-label">待确认</text>
          </view>
          <view class="owner-metric">
            <text class="owner-number">3</text>
            <text class="owner-label">关系缺口</text>
          </view>
        </view>
      </view>

      <view class="section-title-row">
        <text class="section-title">风险客户</text>
        <button class="link-text" @click="openCustomers">查看全部</button>
      </view>

      <button class="risk-item" @click="openCustomer">
        <view class="risk-avatar red"><text>TC</text></view>
        <view class="risk-copy">
          <text class="risk-name">TechCorp Industries</text>
          <text class="risk-sub danger">最后联系 62 天前</text>
        </view>
        <text class="risk-action">联系</text>
      </button>
      <button class="risk-item" @click="openCustomer">
        <view class="risk-avatar blue"><text>GL</text></view>
        <view class="risk-copy">
          <text class="risk-name">Global Logistics</text>
          <text class="risk-sub">缺少关键联系人</text>
        </view>
        <text class="risk-action">补齐</text>
      </button>
      <button class="risk-item" @click="openRelationMap">
        <view class="risk-avatar gray"><text>NW</text></view>
        <view class="risk-copy">
          <text class="risk-name">New Wave Partners</text>
          <text class="risk-sub">商机关系待确认</text>
        </view>
        <text class="risk-action">查看</text>
      </button>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="openAssistant"><text class="tab-icon">AI</text><text class="tab-text">首页</text></button>
      <button class="tab-item" @click="goHome"><text class="tab-icon">⌂</text><text class="tab-text">工作台</text></button>
      <button class="tab-item" @click="openCustomers"><text class="tab-icon">◇</text><text class="tab-text">客户</text></button>
      <button class="tab-item active-tab" @click="openStatistics"><text class="tab-icon">▥</text><text class="tab-text">统计</text></button>
      <button class="tab-item" @click="openMine"><text class="tab-icon">○</text><text class="tab-text">我的</text></button>
    </view>
  </view>
</template>

<script setup>
function goHome() { uni.navigateTo({ url: '/pages/home/index' }) }
function openAssistant() { uni.redirectTo({ url: '/pages/assistant/index' }) }
function openCustomer() { uni.navigateTo({ url: '/pages/customer-detail/index' }) }
function openCustomers() { uni.navigateTo({ url: '/pages/customers/index' }) }
function openStatistics() { uni.redirectTo({ url: '/pages/statistics/index' }) }
function openMine() { uni.navigateTo({ url: '/pages/mine/index' }) }
function openRelationMap() { uni.navigateTo({ url: '/pages/relation-map/index' }) }
</script>

<style>
.page { min-height:100vh; background:#eef3f8; }
.topbar { height:112rpx; padding:26rpx 30rpx 16rpx; box-sizing:border-box; display:flex; align-items:center; justify-content:space-between; }
.title { display:block; color:#0f172a; font-size:38rpx; font-weight:900; line-height:1; }
.subtitle { display:block; color:#64748b; font-size:22rpx; margin-top:10rpx; }
.period { color:#2563eb; background:#dbeafe; border-radius:999rpx; padding:12rpx 18rpx; font-size:22rpx; font-weight:900; }
.content { height:calc(100vh - 226rpx); padding:10rpx 28rpx 34rpx; box-sizing:border-box; }
.metric-grid { display:grid; grid-template-columns:1fr 1fr; gap:18rpx; }
.metric-card { min-height:190rpx; background:#ffffff; border:1rpx solid #dbe6f0; border-radius:34rpx; padding:26rpx; box-sizing:border-box; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.metric-label { display:block; color:#64748b; font-size:23rpx; font-weight:800; }
.metric-number { display:block; color:#0f172a; font-size:58rpx; font-weight:900; margin-top:24rpx; }
.metric-hint { display:block; color:#16a34a; font-size:22rpx; font-weight:800; margin-top:8rpx; }
.metric-hint.warn { color:#dc2626; }
.insight-card { margin-top:22rpx; border-radius:38rpx; background:linear-gradient(145deg,#0f172a,#1d4ed8 72%,#38bdf8); padding:32rpx; color:#ffffff; box-shadow:0 24rpx 54rpx rgba(37,99,235,.24); }
.insight-kicker { display:block; color:rgba(255,255,255,.72); font-size:22rpx; font-weight:800; }
.insight-title { display:block; font-size:42rpx; font-weight:900; margin-top:18rpx; }
.insight-text { display:block; color:rgba(255,255,255,.8); font-size:25rpx; line-height:1.6; margin-top:14rpx; }
.progress-track { height:14rpx; border-radius:999rpx; background:rgba(255,255,255,.22); margin-top:28rpx; overflow:hidden; }
.progress-fill { width:86%; height:100%; background:#ffffff; border-radius:999rpx; }
.section-title-row { margin:38rpx 4rpx 18rpx; display:flex; align-items:center; justify-content:space-between; }
.section-title { color:#0f172a; font-size:34rpx; font-weight:900; }
.link-text { color:#2563eb; font-size:24rpx; font-weight:800; background:transparent; padding:0; margin:0; line-height:1; }
.link-text::after { border:0; }
.funnel-card, .owner-card { background:#ffffff; border:1rpx solid #dbe6f0; border-radius:34rpx; padding:26rpx; box-sizing:border-box; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.funnel-row { min-height:72rpx; display:flex; align-items:center; gap:16rpx; }
.funnel-name { width:150rpx; color:#334155; font-size:23rpx; font-weight:800; }
.funnel-track { flex:1; height:18rpx; border-radius:999rpx; background:#e2e8f0; overflow:hidden; }
.funnel-fill { height:100%; border-radius:999rpx; background:#2563eb; }
.stage-one { width:92%; }
.stage-two { width:74%; }
.stage-three { width:48%; }
.stage-four { width:28%; background:#f97316; }
.funnel-value { width:54rpx; text-align:right; color:#0f172a; font-size:24rpx; font-weight:900; }
.owner-head { display:flex; align-items:center; }
.owner-avatar { width:76rpx; height:76rpx; border-radius:26rpx; background:#dbeafe; color:#1d4ed8; display:flex; align-items:center; justify-content:center; font-size:25rpx; font-weight:900; }
.owner-copy { flex:1; margin-left:20rpx; }
.owner-name { display:block; color:#0f172a; font-size:29rpx; font-weight:900; }
.owner-sub { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.owner-score { width:70rpx; height:70rpx; border-radius:50%; background:#dcfce7; color:#15803d; display:flex; align-items:center; justify-content:center; font-size:28rpx; font-weight:900; }
.owner-metrics { display:grid; grid-template-columns:1fr 1fr 1fr; gap:12rpx; margin-top:24rpx; }
.owner-metric { min-height:96rpx; border-radius:24rpx; background:#f8fafc; padding:16rpx; box-sizing:border-box; }
.owner-number { display:block; color:#0f172a; font-size:32rpx; font-weight:900; }
.owner-label { display:block; color:#64748b; font-size:20rpx; margin-top:6rpx; }
.risk-item { width:100%; min-height:120rpx; border-radius:30rpx; background:#ffffff; border:1rpx solid #dbe6f0; padding:22rpx; margin-bottom:16rpx; box-sizing:border-box; display:flex; align-items:center; text-align:left; box-shadow:0 12rpx 30rpx rgba(15,23,42,.05); }
.risk-avatar { width:70rpx; height:70rpx; border-radius:24rpx; display:flex; align-items:center; justify-content:center; font-weight:900; }
.risk-avatar.red { background:#fee2e2; color:#b91c1c; }
.risk-avatar.blue { background:#dbeafe; color:#1d4ed8; }
.risk-avatar.gray { background:#e2e8f0; color:#334155; }
.risk-copy { flex:1; margin-left:20rpx; }
.risk-name { display:block; color:#0f172a; font-size:27rpx; font-weight:900; }
.risk-sub { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.risk-sub.danger { color:#dc2626; }
.risk-action { color:#2563eb; font-size:23rpx; font-weight:900; }
.tabbar { height:114rpx; padding:10rpx 14rpx 16rpx; box-sizing:border-box; background:rgba(255,255,255,.96); border-top:1rpx solid #dbe6f0; display:flex; justify-content:space-between; }
.tab-item { width:136rpx; height:88rpx; border-radius:26rpx; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#64748b; }
.active-tab { background:#dbeafe; color:#2563eb; }
.tab-icon { font-size:26rpx; font-weight:900; }
.tab-text { font-size:20rpx; font-weight:800; margin-top:6rpx; }
</style>
