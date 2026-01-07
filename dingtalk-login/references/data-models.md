# Data Models

Use this when explaining DB tables or identity mapping.

## Tables (backend/app/models/dingtalk.py)
- `dingtalk_identities`: links local users to DingTalk `corp_id` + `userid`/`unionid`.
- `dingtalk_departments`: cached org departments.
- `dingtalk_users`: cached org users (department_ids is a comma-separated string).
- `dingtalk_sync_runs`: status/history of sync.

## Mapping rules
- `DingtalkIdentity.user_id` -> `users.id` (local user).
- `serialize_user` attaches DingTalk identity + profile using `DingtalkUser` (see `backend/app/auth/permissions.py`).
