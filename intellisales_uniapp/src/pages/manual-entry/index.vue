<template>
  <view class="page">
    <view class="topbar">
      <button class="back-btn" @click="goHome">‹</button>
      <view class="title-block">
        <text class="title">手动补录</text>
        <text class="subtitle">作为语音和图片识别的兜底方式</text>
      </view>
      <text class="status">草稿</text>
    </view>

    <scroll-view class="content" scroll-y>
      <view class="form-section">
        <text class="section-title">客户信息</text>
        <view class="field">
          <text class="label">客户名称</text>
          <input class="input" placeholder="请输入完整公司或客户名称" placeholder-class="placeholder" />
        </view>
        <view class="field">
          <text class="label">行业</text>
          <button class="select-input">
            <text class="select-text">请选择行业</text>
            <text class="select-arrow">⌄</text>
          </button>
        </view>
      </view>

      <view class="form-section">
        <text class="section-title">联系人</text>
        <view class="field">
          <text class="label">姓名</text>
          <input class="input" placeholder="请输入联系人姓名" placeholder-class="placeholder" />
        </view>
        <view class="field">
          <text class="label">联系电话</text>
          <input class="input" type="number" placeholder="请输入手机或座机号码" placeholder-class="placeholder" />
        </view>
        <view class="field">
          <text class="label">职位</text>
          <input class="input" placeholder="例如 采购经理 / 技术总监" placeholder-class="placeholder" />
        </view>
      </view>

      <view class="form-section">
        <text class="section-title">沟通内容</text>
        <textarea class="textarea" placeholder="记录本次沟通内容、客户痛点、下一步计划..." placeholder-class="placeholder" />
      </view>
    </scroll-view>

    <view class="bottom-actions">
      <button class="secondary-btn">重置</button>
      <button class="primary-btn" @click="openReview">生成确认草稿</button>
    </view>
  </view>
</template>

<script setup>
function goHome() {
  uni.navigateTo({ url: '/pages/home/index' })
}

function openReview() {
  uni.navigateTo({ url: '/pages/review/index' })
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
.content { height:calc(100vh - 236rpx); padding:8rpx 28rpx 34rpx; box-sizing:border-box; }
.form-section { background:#ffffff; border:1rpx solid #dbe6f0; border-radius:34rpx; padding:26rpx; box-sizing:border-box; margin-bottom:22rpx; box-shadow:0 14rpx 34rpx rgba(15,23,42,.06); }
.section-title { display:block; color:#0f172a; font-size:31rpx; font-weight:900; margin-bottom:18rpx; }
.field { margin-top:18rpx; }
.label { display:block; color:#64748b; font-size:23rpx; margin-bottom:10rpx; }
.input, .select-input { height:76rpx; border-radius:22rpx; background:#f8fafc; border:1rpx solid #dbe6f0; padding:0 20rpx; box-sizing:border-box; color:#0f172a; font-size:25rpx; }
.select-input { display:flex; align-items:center; justify-content:space-between; width:100%; }
.select-text, .placeholder { color:#94a3b8; font-size:25rpx; }
.select-arrow { color:#64748b; font-size:30rpx; }
.textarea { width:100%; min-height:220rpx; border-radius:22rpx; background:#f8fafc; border:1rpx solid #dbe6f0; padding:20rpx; box-sizing:border-box; color:#0f172a; font-size:25rpx; line-height:1.6; }
.bottom-actions { height:116rpx; padding:18rpx 28rpx; box-sizing:border-box; background:rgba(255,255,255,.96); border-top:1rpx solid #dbe6f0; display:flex; gap:18rpx; }
.secondary-btn, .primary-btn { flex:1; height:78rpx; border-radius:24rpx; display:flex; align-items:center; justify-content:center; font-size:26rpx; font-weight:900; }
.secondary-btn { background:#eef2f7; color:#334155; }
.primary-btn { background:#2563eb; color:#ffffff; box-shadow:0 14rpx 30rpx rgba(37,99,235,.22); }
</style>
