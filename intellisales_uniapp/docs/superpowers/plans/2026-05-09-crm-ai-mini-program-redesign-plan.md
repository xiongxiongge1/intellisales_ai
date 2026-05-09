# CRM AI Mini Program Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the uni-app mini program pages around the approved CRM AI assistant visual direction.

**Architecture:** Keep the existing uni-app + Vue3 project and route structure. Rework page-level `.vue` files using only mini-program components, preserving the `uni.request` wrapper and local storage constraints.

**Tech Stack:** uni-app, Vue3 single-file components, WeChat mini program build target, plain CSS.

---

### Task 1: Global Visual Baseline

**Files:**
- Modify: `src/App.vue`
- Keep: `src/utils/request.js`

- [ ] Replace global page background and button reset with the approved light enterprise surface.
- [ ] Keep `uni.getStorageSync` and `uni.setStorageSync` API base URL initialization.
- [ ] Do not add browser-only APIs.

### Task 2: Home Task Workbench

**Files:**
- Modify: `src/pages/home/index.vue`

- [ ] Replace the old heavy topbar with a compact brand row.
- [ ] Add the deep-blue AI recording hero.
- [ ] Add image/manual quick actions.
- [ ] Add pending draft queue with status chips.
- [ ] Preserve navigation calls and `createAiEntrySession`.

### Task 3: AI Confirmation Flow

**Files:**
- Modify: `src/pages/review/index.vue`
- Modify: `src/pages/draft-detail/index.vue`
- Modify: `src/pages/image-recognition/index.vue`
- Modify: `src/pages/manual-entry/index.vue`

- [ ] Make confirmation page conversational: AI bubble, source bubble, structured fields, missing field prompt, fixed actions.
- [ ] Make draft detail a structured recognition review surface.
- [ ] Make image recognition a clean upload/recognition status page.
- [ ] Make manual entry a fallback form that generates a draft.

### Task 4: CRM Context Pages

**Files:**
- Modify: `src/pages/customer-detail/index.vue`
- Modify: `src/pages/relation-map/index.vue`
- Modify: `src/pages/statistics/index.vue`
- Modify: `src/pages/mine/index.vue`

- [ ] Rebuild customer detail with summary, contacts, relationship notes, timeline, and graph entry.
- [ ] Rebuild relation map with the same visual system.
- [ ] Rebuild statistics as a sales cockpit.
- [ ] Rebuild mine page as settings and assistant profile.

### Task 5: Verification

**Files:**
- Check all `src/**/*.vue` and `src/**/*.js`

- [ ] Run static scan for forbidden H5 tags.
- [ ] Run static scan for forbidden browser APIs and non-uni network calls.
- [ ] Run `npm run build:mp-weixin`.
- [ ] Copy updated `src` files back to root-level mirror folders for project readability.
