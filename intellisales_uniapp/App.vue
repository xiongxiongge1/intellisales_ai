<script setup>
import { onLaunch } from '@dcloudio/uni-app'

onLaunch(() => {
  const apiBaseUrl = uni.getStorageSync('apiBaseUrl')
  if (!apiBaseUrl) {
    uni.setStorageSync('apiBaseUrl', 'http://127.0.0.1:8000/api/v1')
  }
})
</script>

<style>
page {
  background: #eef3f8;
  color: #0f172a;
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
}

button {
  margin: 0;
  padding: 0;
  background: transparent;
  line-height: 1;
}

button::after {
  border: 0;
}

image {
  display: block;
}
</style>
