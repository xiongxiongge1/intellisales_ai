# intellisales_uniapp

智捷销售智能录入小程序前端，使用 uni-app + Vue3 单文件组件开发。

## 目录说明

- `src/pages`: 小程序页面源码。
- `src/static/images`: 从 `demo_picture` 复制的本地图片资源。
- `src/utils/request.js`: 统一 `uni.request` 请求封装。
- `dist/build/mp-weixin`: 微信小程序构建产物。

根目录下保留了一份 `pages`、`static`、`utils`、`App.vue`、`main.js`、
`manifest.json`、`pages.json`，方便直接查看项目结构；命令行构建以 `src`
目录为入口。

## 开发

```powershell
chcp 65001
npm install
npm run build:mp-weixin
```

构建成功后，使用微信开发者工具导入：

```text
D:\siping\CRM\intellisales_uniapp\dist\build\mp-weixin
```
