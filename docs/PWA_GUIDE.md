# CivicPulse — Progressive Web App (PWA) Guide

## 1. Overview

CivicPulse is built as a single responsive React + TypeScript + Material UI codebase that operates both as a standard website across desktop/mobile browsers and as an installable Progressive Web App (PWA) on supported devices.

---

## 2. Web App Manifest & Icons

Configured via `vite-plugin-pwa` (`2.0.0`) in [vite.config.ts](../frontend/vite.config.ts) and metadata tags in [index.html](../frontend/index.html):

- **Application ID (`id`):** `/`
- **Name:** `CivicPulse — Smart Civic Issue Management Platform`
- **Short Name:** `CivicPulse`
- **Start URL / Scope:** `/` (`start_url: "/"`, `scope: "/"`)
- **Display Mode:** `standalone`
- **Theme Color:** `#1D4ED8` (matches MUI primary blue)
- **Background Color:** `#F8FAFC` (matches MUI light neutral background)
- **Icons (`frontend/public/icons/`):**
  - `icon-192x192.png` (`192×192`, `purpose: "any"`)
  - `icon-512x512.png` (`512×512`, `purpose: "any"`)
  - `icon-maskable-512x512.png` (`512×512`, `purpose: "maskable"`, full-bleed `#1D4ED8` background with centered safe-zone emblem)
  - `apple-touch-icon-180x180.png` (`180×180`, opaque `#1D4ED8` icon referenced via `<link rel="apple-touch-icon">`)

---

## 3. Service Worker & Caching Policy

CivicPulse uses a conservative Workbox service worker (`dist/sw.js`, generated during `npm run build` with `devOptions.enabled = false`):

### Allowed in Cache (Static Public Assets Only)
- Application shell (`index.html`, `manifest.webmanifest`)
- Versioned Vite JS/CSS bundles (`assets/*.js`, `assets/*.css`)
- Public icons and SVG marks (`favicon.svg`, `icons/*.png`)
- Standalone offline fallback page (`offline.html`)

### Strictly Excluded from Caching (`NetworkOnly`)
- **All `/api/*` endpoints** (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`) are explicitly configured with `handler: 'NetworkOnly'` and excluded from `navigateFallback` via `navigateFallbackDenylist: [/^\/api\//, /^\/docs/, /^\/redoc/, /^\/openapi\.json/]`.
- Authentication responses, session cookies/metadata, user dashboards, complaint records, photographs, geographic coordinates, and admin data are **never cached** by the service worker.
- Stale API responses are never displayed as live data. When `navigator.onLine` is `false`, `OfflineBanner` informs the user that an active internet connection is required for live civic services.

---

## 4. Cache Invalidation & Application Update Strategy

- CivicPulse uses `registerType: 'prompt'` via `useRegisterSW` (`virtual:pwa-register/react`) in [PwaUpdateNotification.tsx](../frontend/src/components/PwaUpdateNotification.tsx).
- `cleanupOutdatedCaches: true` removes old precache entries automatically after new builds deploy.
- **No forced mid-form reloads:** When a new service worker is ready (`needRefresh`), CivicPulse displays a non-intrusive bottom snackbar offering **Update Now** (invokes `updateServiceWorker(true)` -> `SKIP_WAITING` and reloads) or **Later** (keeps current form state intact).

---

## 5. Installation Behavior & Platform Instructions

Implemented in [usePwaInstall.ts](../frontend/src/hooks/usePwaInstall.ts), [PwaInstallControl.tsx](../frontend/src/components/PwaInstallControl.tsx), and [PwaInstallCard.tsx](../frontend/src/components/PwaInstallCard.tsx):

- **Automatic Prompt (`beforeinstallprompt`):** When Chrome fires `beforeinstallprompt`, CivicPulse captures the event and surfaces an **Install CivicPulse** button. Dismissals are stored in `sessionStorage` so users are not repeatedly prompted.
- **Standalone Detection:** Checks `matchMedia('(display-mode: standalone)')` and iOS `navigator.standalone`; hides install prompts when already launched as an installed app.
- **Manual Fallback Instructions (`Install App` / `How to Install App`):**
  - **Android (Google Chrome):** Open Chrome menu (`⋮`) → **Add to Home screen** or **Install app**.
  - **iPhone & iPad (Safari):** Tap the **Share** button → scroll down → **Add to Home Screen**.
  - **Desktop / Laptop (Chrome or Edge):** Click the install icon in the address bar or choose **Install CivicPulse** from the browser menu.

---

## 6. Deployment Compatibility & Local LAN Testing Note

- **Root-Relative API Integration:** Production builds call `/api/...` relative to the same origin, matching future single-domain / Render HTTPS deployment with zero hardcoded `localhost` URLs.
- **Secure Context Requirement:** Service workers and Chrome's PWA installability criteria require **HTTPS** (or `http://localhost` / `http://127.0.0.1` on the local machine).
- **Important Mobile Testing Note:** Opening a laptop's Vite dev/preview server from a phone over a plain local LAN IP (`http://192.168.x.x:5173` or `:4173`) uses insecure HTTP and **will not** register a service worker or trigger Android Chrome's native PWA install prompt. Real Android/iOS installation verification must be performed against an HTTPS deployment (such as Render) or an HTTPS tunnel.
