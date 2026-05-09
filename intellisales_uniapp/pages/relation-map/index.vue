<template>
  <view class="page">
    <view class="topbar">
      <text class="top-icon">☰</text>
      <text class="brand">SmartOne</text>
      <text class="top-icon">⌕</text>
    </view>

    <scroll-view class="content" scroll-y>
      <text class="page-title">关系图谱</text>
      <text class="page-sub">Acme Corp 业务生态网络</text>

      <view class="toolbox">
        <button class="filter-btn">
          <text class="filter-icon">≡</text>
          <text class="filter-text">筛选</text>
        </button>
        <text class="tool-split"></text>
        <button class="tool-btn">⌕</button>
        <button class="tool-btn">⊖</button>
      </view>

      <view class="map-board">
        <view class="line line-a"></view>
        <view class="line line-b"></view>
        <view class="line line-c strong"></view>
        <view class="line line-d weak"></view>

        <view class="node contact jane">
          <text class="node-icon">♙</text>
        </view>
        <text class="label jane-label">Jane Doe</text>
        <text class="sub-label jane-sub">首席技术官</text>

        <view class="node contact john">
          <text class="node-icon">♙</text>
        </view>
        <text class="label john-label">John Smith</text>
        <text class="sub-label john-sub">采购负责人</text>

        <view class="node customer">
          <text class="customer-icon">▦</text>
        </view>
        <text class="label customer-label">Acme Corp</text>
        <text class="sub-label customer-sub">核心客户</text>

        <view class="node chance">
          <text class="chance-icon">○</text>
        </view>
        <view class="chance-caption">
          <text class="caption-title">云迁移</text>
          <text class="caption-money">$120k</text>
        </view>

        <view class="legend">
          <text class="legend-title">图例</text>
          <view class="legend-row"><text class="dot blue"></text><text class="legend-text">客户节点</text></view>
          <view class="legend-row"><text class="dot gray"></text><text class="legend-text">联系人节点</text></view>
          <view class="legend-row"><text class="dot square"></text><text class="legend-text">商机节点</text></view>
          <view class="legend-line"></view>
          <view class="legend-row"><text class="solid-sample"></text><text class="legend-text">强关联</text></view>
          <view class="legend-row"><text class="dash-sample"></text><text class="legend-text">弱关联</text></view>
        </view>
      </view>
    </scroll-view>
  </view>
</template>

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
  font-size: 46rpx;
  font-weight: 900;
}

.top-icon {
  font-size: 42rpx;
}

.content {
  height: calc(100vh - 104rpx);
  padding: 36rpx 30rpx;
  box-sizing: border-box;
}

.page-title {
  display: block;
  font-size: 38rpx;
  font-weight: 900;
}

.page-sub {
  display: block;
  color: #303949;
  font-size: 27rpx;
  margin-top: 10rpx;
}

.toolbox {
  margin-top: 18rpx;
  width: 330rpx;
  height: 92rpx;
  border: 2rpx solid #b9c5d5;
  border-radius: 24rpx;
  background: #ffffff;
  display: flex;
  align-items: center;
  justify-content: space-around;
}

.filter-btn {
  width: 140rpx;
  height: 58rpx;
  border-radius: 14rpx;
  background: #dff2ff;
  color: #079ee8;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10rpx;
}

.filter-text {
  font-size: 25rpx;
}

.tool-split {
  width: 2rpx;
  height: 54rpx;
  background: #bdc7d6;
}

.tool-btn {
  color: #303949;
  font-size: 34rpx;
}

.map-board {
  margin-top: 44rpx;
  height: 980rpx;
  background: #ffffff;
  border: 2rpx solid #b9c5d5;
  border-radius: 24rpx;
  position: relative;
  overflow: hidden;
}

.map-board::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image: radial-gradient(#eef1f7 2rpx, transparent 2rpx);
  background-size: 38rpx 38rpx;
}

.node {
  position: absolute;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8rpx 18rpx rgba(9, 18, 34, 0.16);
}

.contact {
  width: 116rpx;
  height: 116rpx;
  border-radius: 50%;
  background: #d9deeb;
  color: #303949;
  border: 6rpx solid #ffffff;
}

.jane {
  left: 110rpx;
  top: 150rpx;
}

.john {
  right: 110rpx;
  top: 260rpx;
}

.customer {
  left: 50%;
  top: 440rpx;
  width: 172rpx;
  height: 172rpx;
  margin-left: -86rpx;
  border-radius: 50%;
  background: #079ee8;
  color: #ffffff;
  border: 8rpx solid #ffffff;
}

.chance {
  left: 165rpx;
  top: 750rpx;
  width: 150rpx;
  height: 150rpx;
  border-radius: 18rpx;
  background: #079ee8;
  color: #ffffff;
  transform: rotate(3deg);
}

.node-icon,
.customer-icon,
.chance-icon {
  font-size: 58rpx;
}

.label,
.sub-label {
  position: absolute;
  z-index: 3;
  color: #111a2b;
  text-align: center;
}

.label {
  font-size: 29rpx;
  font-weight: 700;
}

.sub-label {
  font-size: 23rpx;
}

.jane-label {
  left: 110rpx;
  top: 282rpx;
}

.jane-sub {
  left: 122rpx;
  top: 322rpx;
}

.john-label {
  right: 90rpx;
  top: 390rpx;
}

.john-sub {
  right: 112rpx;
  top: 430rpx;
}

.customer-label {
  left: 250rpx;
  top: 625rpx;
  font-size: 34rpx;
  font-weight: 900;
}

.customer-sub {
  left: 286rpx;
  top: 672rpx;
  color: #079ee8;
}

.chance-caption {
  position: absolute;
  left: 166rpx;
  top: 895rpx;
  width: 148rpx;
  height: 70rpx;
  background: #ffffff;
  border-radius: 14rpx;
  box-shadow: 0 6rpx 16rpx rgba(9, 18, 34, 0.12);
  z-index: 3;
  text-align: center;
  padding-top: 8rpx;
}

.caption-title {
  display: block;
  font-size: 24rpx;
}

.caption-money {
  display: block;
  color: #079ee8;
  font-size: 24rpx;
  font-weight: 800;
}

.line {
  position: absolute;
  z-index: 1;
  height: 4rpx;
  background: #c7cfdd;
  transform-origin: left center;
}

.line-a {
  width: 210rpx;
  left: 222rpx;
  top: 360rpx;
  transform: rotate(67deg);
}

.line-b {
  width: 130rpx;
  left: 435rpx;
  top: 395rpx;
  transform: rotate(-50deg);
}

.line-c {
  width: 250rpx;
  left: 332rpx;
  top: 610rpx;
  transform: rotate(66deg);
}

.line-d {
  width: 260rpx;
  left: 226rpx;
  top: 285rpx;
  transform: rotate(68deg);
}

.strong {
  height: 8rpx;
}

.weak {
  background: transparent;
  border-top: 5rpx dashed #b9c5d5;
}

.legend {
  position: absolute;
  right: 34rpx;
  bottom: 34rpx;
  width: 200rpx;
  background: #ffffff;
  border: 2rpx solid #b9c5d5;
  border-radius: 14rpx;
  padding: 22rpx;
  z-index: 5;
}

.legend-title {
  display: block;
  font-size: 24rpx;
  margin-bottom: 14rpx;
}

.legend-row {
  display: flex;
  align-items: center;
  gap: 16rpx;
  margin-top: 12rpx;
}

.legend-text {
  font-size: 23rpx;
}

.dot {
  width: 24rpx;
  height: 24rpx;
  border-radius: 50%;
}

.blue,
.square {
  background: #079ee8;
}

.gray {
  background: #d9deeb;
}

.square {
  border-radius: 6rpx;
}

.legend-line {
  height: 1rpx;
  background: #b9c5d5;
  margin-top: 20rpx;
}

.solid-sample,
.dash-sample {
  width: 36rpx;
  height: 0;
  border-top: 4rpx solid #b9c5d5;
}

.dash-sample {
  border-top-style: dashed;
}
</style>
