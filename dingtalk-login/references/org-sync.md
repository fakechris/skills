# Org Sync & Admin

Use this for DingTalk directory sync or admin UI questions.

## Admin endpoints (backend/app/routes/admin.py)
- POST `/api/admin/dingtalk/sync` (permission: `org:sync`)
- GET `/api/admin/dingtalk/sync/status` (`org:sync`)
- GET `/api/admin/dingtalk/departments` (`org:sync`)
- GET `/api/admin/dingtalk/users?dept_id=...` (`org:sync`)
- POST `/api/admin/dingtalk/users/activate` (`users:manage`)
- GET `/api/admin/dingtalk/users/by-identity` (`org:sync`)
- GET `/api/admin/dingtalk/users/mobile` (`users:manage`, writes audit log)

## Sync behavior (backend/app/services/dingtalk.py)
- Fetch departments -> upsert `DingtalkDepartment`.
- For each department, fetch users -> upsert `DingtalkUser`.
- Track seen `userid`/`unionid`; disable local users with `DingtalkIdentity` not present in org (`is_active = False`).
- Record sync run in `DingtalkSyncRun` with status + counts.

## Admin UI (frontend/src/views/Admin.vue)
- "组织同步" panel calls sync + status endpoints.
- "通讯录" tab renders department tree + user list.
- "激活为用户" calls `/users/activate` to create local user and identity link.
