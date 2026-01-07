# Config & Env

Use this when explaining required config for DingTalk auth/sync.

## Backend env vars (backend/app/config.py)
- `DINGTALK_CLIENT_ID`
- `DINGTALK_CLIENT_SECRET`
- `DINGTALK_AGENT_ID`
- `DINGTALK_CORP_ID` (optional if provided by frontend)
- `DINGTALK_QR_REDIRECT_URI` (required for `/auth/dingtalk/qr-url`)
- `DINGTALK_WEB_REDIRECT_URI` (optional; defaults to `FRONTEND_BASE_URL/login`)
- `DINGTALK_ADMIN_USERIDS`, `DINGTALK_ADMIN_UNIONIDS` (comma-separated)
- `FRONTEND_BASE_URL` (used for QR callback redirect and web-login fallback)
- `SECRET_KEY` (signs login state; used by JWT config)

## Notes
- DingTalk access token and JSAPI ticket are cached in `AppSetting` (`dingtalk_access_token`, `dingtalk_jsapi_ticket`).
- Deployment guidance is in `docs/OPS_DEPLOYMENT.md`.
