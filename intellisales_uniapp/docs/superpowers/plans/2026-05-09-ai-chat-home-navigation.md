# AI Chat Home Navigation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a pure AI conversation homepage for CRM voice/text/image input and make the mini program use five main pages.

**Architecture:** Add `pages/assistant/index.vue` as the first page in `pages.json`. Keep `pages/home/index.vue` as the workbench page. Main pages share a five-item bottom navigation: AI首页, 工作台, 客户, 统计, 我的.

**Tech Stack:** uni-app, Vue 3 `<script setup>`, WeChat mini program components, `uni.request`, `uni.chooseImage`, `uni.setStorageSync`.

---

### Task 1: Add AI Assistant Page

**Files:**
- Create: `D:\siping\CRM\intellisales_uniapp\src\pages\assistant\index.vue`

- [ ] Build a chat-only UI with AI/user bubbles, image attachments, text input, voice button, image button, and send button.
- [ ] Add a local mock response flow that distinguishes query, missing-information, and write-confirmation scenarios.
- [ ] Add editable confirmation fields for write operations and a confirm button that appends an execution result.

### Task 2: Register New Default Page

**Files:**
- Modify: `D:\siping\CRM\intellisales_uniapp\src\pages.json`

- [ ] Put `pages/assistant/index` first.
- [ ] Keep `pages/home/index` as the second page and use it as the workbench.

### Task 3: Update Main Navigation

**Files:**
- Modify: `D:\siping\CRM\intellisales_uniapp\src\pages\home\index.vue`
- Modify: `D:\siping\CRM\intellisales_uniapp\src\pages\customers\index.vue`
- Modify: `D:\siping\CRM\intellisales_uniapp\src\pages\statistics\index.vue`
- Modify: `D:\siping\CRM\intellisales_uniapp\src\pages\mine\index.vue`
- Modify: `D:\siping\CRM\intellisales_uniapp\src\pages\customer-detail\index.vue`

- [ ] Replace four-item navigation with five items.
- [ ] Rename the old home tab to 工作台.
- [ ] Route AI首页 to `pages/assistant/index`.

### Task 4: Verify

**Files:**
- Sync `src` files back to the project root mirror.

- [ ] Run `npm run build:mp-weixin`.
- [ ] Scan `.vue` and `.js` files for forbidden H5 tags.
- [ ] Scan `.vue` and `.js` files for forbidden browser/request APIs.
