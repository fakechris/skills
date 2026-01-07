# Frontend Login UX

Use this when explaining how the Login page triggers DingTalk login flows.

## Entry points (frontend/src/views/Login.vue)
- `corpId` source: route query `corpId` or `VITE_DINGTALK_CORP_ID`.
- In-app DingTalk login:
  - GET `/api/auth/dingtalk/config` (corpId + current URL).
  - `dd.config` -> `dd.runtime.permission.requestAuthCode` -> POST `/api/auth/dingtalk/login`.
- Web login:
  - GET `/api/auth/dingtalk/web-url` -> redirect browser to DingTalk OAuth.
  - On return to `/login?code=...`, call POST `/api/auth/dingtalk/web-login`.
- Embedded QR login:
  - Load `ddlogin.js`.
  - GET `/api/auth/dingtalk/web-params` -> `DTFrameLogin(...)` to render QR.
  - Receive code from callback -> POST `/api/auth/dingtalk/web-login`.
