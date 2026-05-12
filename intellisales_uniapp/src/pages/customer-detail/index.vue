<template>
  <view class="page">
    <view class="topbar">
      <view class="brand-block">
        <text class="title">客户详情</text>
        <text class="subtitle">客户关系上下文</text>
      </view>
      <button class="ghost-btn" @click="openRelationMap">图谱</button>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="summary-card">
        <view class="company-avatar"><text>AC</text></view>
        <view class="summary-copy">
          <view class="name-row">
            <text class="company-name">Acme Corporation</text>
            <text class="level">核心客户</text>
          </view>
          <text class="company-meta">制造业 · Seattle, WA · 年营收 $50M+</text>
        </view>
      </view>

      <view class="owner-card">
        <text class="block-title">负责人</text>
        <view class="owner-row">
          <view class="owner-avatar"><text>JD</text></view>
          <view>
            <text class="owner-name">Jane Doe</text>
            <text class="owner-role">高级企业客户经理</text>
          </view>
        </view>
      </view>

      <view class="block-card">
        <view class="block-head">
          <text class="block-title">关键联系人</text>
          <button class="link-btn">新增</button>
        </view>
        <view class="contact-item">
          <view class="contact-avatar"><text>RC</text></view>
          <view class="contact-copy">
            <text class="contact-name">Robert Chen</text>
            <text class="contact-sub">采购副总裁 · 决策影响人</text>
          </view>
          <text class="contact-state">熟悉</text>
        </view>
        <view class="contact-item">
          <view class="contact-avatar soft"><text>SJ</text></view>
          <view class="contact-copy">
            <text class="contact-name">Sarah Jenkins</text>
            <text class="contact-sub">运营总监 · 技术沟通</text>
          </view>
          <text class="contact-state">活跃</text>
        </view>
      </view>

      <view class="block-card">
        <view class="block-head">
          <text class="block-title">关系备注</text>
          <button class="link-btn">编辑</button>
        </view>
        <text class="remark">Acme 正在评估第三季度供应链需求。Robert 希望整合供应商，下个月前需要提交综合物流方案。</text>
        <view class="chip-row">
          <text class="chip">追加销售机会</text>
          <text class="chip warn">Q3 审查</text>
        </view>
      </view>

      <view class="block-card">
        <text class="block-title">活动时间线</text>
        <view class="timeline">
          <view class="timeline-item active">
            <text class="time">2023-10-24 14:00</text>
            <text class="event">初步沟通电话与采购部</text>
            <text class="event-desc">讨论整合方案，Sarah 要求提供技术简报。</text>
          </view>
          <view class="timeline-item">
            <text class="time">2023-10-15 10:30</text>
            <text class="event">邮件已发送</text>
            <text class="event-desc">发送第二季度绩效报告并提出同步会议时间。</text>
          </view>
        </view>
      </view>
    </scroll-view>

    <view class="tabbar">
      <button class="tab-item" @click="openAssistant"><text class="tab-icon">AI</text><text class="tab-text">首页</text></button>
      <button class="tab-item" @click="goHome"><text class="tab-icon">⌂</text><text class="tab-text">工作台</text></button>
      <button class="tab-item active-tab" @click="openCustomers"><text class="tab-icon">◇</text><text class="tab-text">客户</text></button>
      <button class="tab-item" @click="openStatistics"><text class="tab-icon">▥</text><text class="tab-text">统计</text></button>
      <button class="tab-item" @click="openMine"><text class="tab-icon">○</text><text class="tab-text">我的</text></button>
    </view>
  </view>
</template>

<script setup>
function goHome() { uni.navigateTo({ url: '/pages/home/index' }) }
function openAssistant() { uni.redirectTo({ url: '/pages/assistant/index' }) }
function openCustomers() { uni.redirectTo({ url: '/pages/customers/index' }) }
function openStatistics() { uni.navigateTo({ url: '/pages/statistics/index' }) }
function openMine() { uni.navigateTo({ url: '/pages/mine/index' }) }
function openRelationMap() { uni.navigateTo({ url: '/pages/relation-map/index' }) }
</script>

<style>
.page { min-height:100vh; background:#eef3f8; }
.topbar { height:112rpx; padding:26rpx 30rpx 16rpx; box-sizing:border-box; display:flex; align-items:center; justify-content:space-between; }
.title { display:block; color:#0f172a; font-size:38rpx; font-weight:900; line-height:1; }
.subtitle { display:block; color:#64748b; font-size:22rpx; margin-top:10rpx; }
.ghost-btn { height:64rpx; padding:0 24rpx; border-radius:22rpx; background:#ffffff; border:1rpx solid #dbe6f0; color:#2563eb; font-size:24rpx; font-weight:900; display:flex; align-items:center; justify-content:center; }
.content { height:calc(100vh - 226rpx); padding:10rpx 28rpx 34rpx; box-sizing:border-box; }
.summary-card, .owner-card, .block-card { background:#ffffff; border:1rpx solid #dbe6f0; border-radius:34rpx; padding:26rpx; box-sizing:border-box; margin-bottom:20rpx; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.summary-card { display:flex; align-items:center; }
.company-avatar, .owner-avatar, .contact-avatar { width:78rpx; height:78rpx; border-radius:26rpx; background:#dbeafe; color:#1d4ed8; display:flex; align-items:center; justify-content:center; font-weight:900; }
.summary-copy { flex:1; margin-left:20rpx; }
.name-row, .block-head { display:flex; align-items:center; justify-content:space-between; }
.company-name { color:#0f172a; font-size:31rpx; font-weight:900; }
.level { color:#2563eb; background:#eff6ff; border-radius:999rpx; padding:8rpx 14rpx; font-size:20rpx; font-weight:900; }
.company-meta { display:block; color:#64748b; font-size:23rpx; margin-top:12rpx; }
.block-title { color:#0f172a; font-size:30rpx; font-weight:900; }
.owner-row { display:flex; align-items:center; margin-top:20rpx; }
.owner-name, .contact-name { display:block; color:#0f172a; font-size:27rpx; font-weight:900; }
.owner-role, .contact-sub { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.owner-row view:last-child { margin-left:18rpx; }
.link-btn { color:#2563eb; font-size:24rpx; font-weight:900; }
.contact-item { display:flex; align-items:center; padding:22rpx 0; border-bottom:1rpx solid #edf2f7; }
.contact-item:last-child { border-bottom:0; }
.contact-avatar.soft { background:#e2e8f0; color:#334155; }
.contact-copy { flex:1; margin-left:18rpx; }
.contact-state { color:#16a34a; background:#dcfce7; border-radius:999rpx; padding:8rpx 14rpx; font-size:20rpx; font-weight:900; }
.remark { display:block; color:#334155; font-size:25rpx; line-height:1.7; margin-top:18rpx; }
.chip-row { display:flex; gap:10rpx; flex-wrap:wrap; margin-top:18rpx; }
.chip { border-radius:999rpx; padding:8rpx 14rpx; background:#eff6ff; color:#2563eb; font-size:20rpx; font-weight:900; }
.chip.warn { background:#ffedd5; color:#c2410c; }
.timeline { margin-top:18rpx; }
.timeline-item { border-left:4rpx solid #dbe6f0; padding:0 0 24rpx 22rpx; }
.timeline-item.active { border-left-color:#2563eb; }
.time { color:#64748b; font-size:21rpx; }
.event { display:block; color:#0f172a; font-size:26rpx; font-weight:900; margin-top:8rpx; }
.event-desc { display:block; color:#475569; font-size:23rpx; line-height:1.5; margin-top:8rpx; }
.tabbar { height:114rpx; padding:10rpx 14rpx 16rpx; box-sizing:border-box; background:rgba(255,255,255,.96); border-top:1rpx solid #dbe6f0; display:flex; justify-content:space-between; }
.tab-item { width:136rpx; height:88rpx; border-radius:26rpx; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#64748b; }
.active-tab { background:#dbeafe; color:#2563eb; }
.tab-icon { font-size:26rpx; font-weight:900; }
.tab-text { font-size:20rpx; font-weight:800; margin-top:6rpx; }
</style>
