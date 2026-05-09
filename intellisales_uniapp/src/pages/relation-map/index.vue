<template>
  <view class="page">
    <view class="topbar">
      <button class="back-btn" @click="goCustomer">‹</button>
      <view class="title-block">
        <text class="title">关系图谱</text>
        <text class="subtitle">Acme Corp 业务生态网络</text>
      </view>
      <text class="status">核心客户</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="toolbar">
        <button class="tool active">筛选</button>
        <button class="tool">放大</button>
        <button class="tool">缩小</button>
      </view>

      <view class="map-board">
        <view class="line line-one"></view>
        <view class="line line-two weak"></view>
        <view class="line line-three"></view>

        <view class="node customer-node"><text>AC</text></view>
        <text class="node-title customer-title">Acme Corp</text>
        <text class="node-sub customer-sub">核心客户</text>

        <view class="node contact-a"><text>JD</text></view>
        <text class="node-title jd-title">Jane Doe</text>
        <text class="node-sub jd-sub">首席技术官</text>

        <view class="node contact-b"><text>JS</text></view>
        <text class="node-title js-title">John Smith</text>
        <text class="node-sub js-sub">采购负责人</text>

        <view class="node chance-node"><text>云</text></view>
        <view class="chance-label">
          <text class="chance-title">云迁移</text>
          <text class="chance-money">$120k</text>
        </view>

        <view class="legend">
          <text class="legend-title">图例</text>
          <view class="legend-row"><text class="dot blue"></text><text>客户</text></view>
          <view class="legend-row"><text class="dot gray"></text><text>联系人</text></view>
          <view class="legend-row"><text class="dot square"></text><text>商机</text></view>
        </view>
      </view>
    </scroll-view>
  </view>
</template>

<script setup>
function goCustomer() {
  uni.navigateTo({ url: '/pages/customer-detail/index' })
}
</script>

<style>
.page { min-height:100vh; background:#eef3f8; }
.topbar { min-height:120rpx; padding:24rpx 28rpx 18rpx; box-sizing:border-box; display:flex; align-items:center; }
.back-btn { width:70rpx; height:70rpx; border-radius:22rpx; background:#ffffff; border:1rpx solid #dbe6f0; color:#0f172a; font-size:58rpx; line-height:1; display:flex; align-items:center; justify-content:center; }
.title-block { flex:1; margin-left:18rpx; }
.title { display:block; color:#0f172a; font-size:38rpx; font-weight:900; }
.subtitle { display:block; color:#64748b; font-size:22rpx; margin-top:8rpx; }
.status { color:#2563eb; background:#eff6ff; border-radius:999rpx; padding:10rpx 16rpx; font-size:21rpx; font-weight:900; }
.content { height:calc(100vh - 120rpx); padding:8rpx 28rpx 40rpx; box-sizing:border-box; }
.toolbar { height:82rpx; border-radius:28rpx; background:#ffffff; border:1rpx solid #dbe6f0; display:flex; align-items:center; padding:10rpx; gap:10rpx; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.tool { flex:1; height:60rpx; border-radius:20rpx; color:#64748b; font-size:24rpx; font-weight:900; display:flex; align-items:center; justify-content:center; }
.tool.active { background:#dbeafe; color:#2563eb; }
.map-board { margin-top:22rpx; height:920rpx; border-radius:36rpx; background:#ffffff; border:1rpx solid #dbe6f0; position:relative; overflow:hidden; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.map-board::before { content:""; position:absolute; inset:0; background-image:radial-gradient(#edf2f7 2rpx, transparent 2rpx); background-size:38rpx 38rpx; }
.node { position:absolute; z-index:2; display:flex; align-items:center; justify-content:center; font-weight:900; box-shadow:0 12rpx 28rpx rgba(15,23,42,.14); }
.customer-node { left:50%; top:370rpx; width:170rpx; height:170rpx; margin-left:-85rpx; border-radius:50%; background:#2563eb; color:#ffffff; border:8rpx solid #ffffff; font-size:38rpx; }
.contact-a, .contact-b { width:118rpx; height:118rpx; border-radius:50%; background:#e2e8f0; color:#334155; border:6rpx solid #ffffff; }
.contact-a { left:105rpx; top:150rpx; }
.contact-b { right:90rpx; top:230rpx; }
.chance-node { left:150rpx; top:660rpx; width:146rpx; height:146rpx; border-radius:28rpx; background:#0f172a; color:#ffffff; transform:rotate(-4deg); font-size:36rpx; }
.node-title, .node-sub { position:absolute; z-index:3; text-align:center; }
.node-title { color:#0f172a; font-size:28rpx; font-weight:900; }
.node-sub { color:#64748b; font-size:22rpx; }
.customer-title { left:0; right:0; top:560rpx; }
.customer-sub { left:0; right:0; top:600rpx; color:#2563eb; }
.jd-title { left:96rpx; top:288rpx; }
.jd-sub { left:102rpx; top:326rpx; }
.js-title { right:82rpx; top:368rpx; }
.js-sub { right:92rpx; top:406rpx; }
.chance-label { position:absolute; left:156rpx; top:820rpx; width:140rpx; height:72rpx; border-radius:18rpx; background:#ffffff; border:1rpx solid #dbe6f0; text-align:center; padding-top:8rpx; z-index:3; box-shadow:0 10rpx 22rpx rgba(15,23,42,.12); }
.chance-title { display:block; font-size:23rpx; color:#0f172a; }
.chance-money { display:block; font-size:23rpx; color:#2563eb; font-weight:900; }
.line { position:absolute; z-index:1; height:6rpx; background:#cbd5e1; transform-origin:left center; }
.line-one { width:250rpx; left:220rpx; top:280rpx; transform:rotate(58deg); }
.line-two { width:230rpx; left:220rpx; top:286rpx; transform:rotate(72deg); }
.line-three { width:250rpx; left:340rpx; top:540rpx; transform:rotate(66deg); }
.line.weak { background:transparent; border-top:5rpx dashed #cbd5e1; }
.legend { position:absolute; right:26rpx; bottom:26rpx; width:190rpx; border-radius:24rpx; background:#ffffff; border:1rpx solid #dbe6f0; padding:20rpx; z-index:4; }
.legend-title { display:block; color:#0f172a; font-size:24rpx; font-weight:900; margin-bottom:12rpx; }
.legend-row { display:flex; align-items:center; gap:12rpx; color:#334155; font-size:22rpx; margin-top:10rpx; }
.dot { width:22rpx; height:22rpx; border-radius:50%; }
.dot.blue { background:#2563eb; }
.dot.gray { background:#e2e8f0; }
.dot.square { border-radius:6rpx; background:#0f172a; }
</style>
