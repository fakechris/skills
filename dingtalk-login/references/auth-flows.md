# Auth Flows (Backend)

Use this when explaining DingTalk login flows, backend endpoints, or user mapping logic.

## Endpoints
- GET `/api/auth/dingtalk/config`: Build JSAPI config for in-app DingTalk login. Requires `corpId` + `url`.
- POST `/api/auth/dingtalk/login`: Exchange JSAPI `auth_code` for DingTalk user; create/map local user; return JWT tokens.
- GET `/api/auth/dingtalk/qr-url`: Return QR login URL + state for DingTalk QR connect (uses `DINGTALK_QR_REDIRECT_URI`).
- GET `/api/auth/dingtalk/qr-callback`: Validate state, resolve user by QR code, return redirect + tokens.
- GET `/api/auth/dingtalk/web-url`: Return DingTalk web OAuth URL + state (redirect to `DINGTALK_WEB_REDIRECT_URI` or `FRONTEND_BASE_URL/login`).
- GET `/api/auth/dingtalk/web-params`: Return parameters for embedded QR login (clientId, state, redirectUri).
- POST `/api/auth/dingtalk/web-login`: Exchange web OAuth code for DingTalk user; validate state; return JWT tokens.

## User Mapping
- `_resolve_or_create_user`:
  - Look up `DingtalkIdentity` by `corp_id` + `unionid` or `userid`.
  - If missing, create `User` with username `dingtalk_{userid|unionid}`, set random password, assign `guest` role.
  - Create/refresh `DingtalkIdentity` fields (`corp_id`, `userid`, `unionid`, `name`, `avatar`).
- `_apply_dingtalk_role_overrides`:
  - If `userid` or `unionid` is listed in `DINGTALK_ADMIN_USERIDS`/`DINGTALK_ADMIN_UNIONIDS`, add `admin` role.

## Password Login Restriction
- `/api/auth/login` rejects password login if a user has `DingtalkIdentity` (HTTP 403).

## State Handling
- `generate_state` uses `SECRET_KEY`, timestamp, and nonce.
- `validate_state` TTL = 600 seconds.

## DingTalk API Calls (backend/app/services/dingtalk.py)
- `/gettoken`, `/get_jsapi_ticket`
- `/user/getuserinfo`, `/topapi/v2/user/get`
- `/sns/getuserinfo_bycode`, `/topapi/user/getbyunionid`
- `/v1.0/oauth2/userAccessToken`, `/v1.0/contact/users/me`

## Token Cache
- Stores `dingtalk_access_token` and `dingtalk_jsapi_ticket` in `AppSetting` with `*_expires`.
