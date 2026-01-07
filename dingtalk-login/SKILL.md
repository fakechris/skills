---
name: dingtalk-login
description: 钉钉登录 + 组织通讯录同步的完整实现手册（扫码登录、Web OAuth、钉钉内 JSAPI 登录、组织同步与用户激活），用于在没有任何项目代码或钉钉官方文档的情况下从零复刻同等功能。
---

# 钉钉登录与组织同步（完整实现，中文）

下面内容**不依赖任何外部文档或本项目源码**，已把“钉钉相关核心逻辑 + 必要依赖代码 + 实施步骤”完整展开。你可以直接照抄并改配置，即可实现：
- 钉钉内 JSAPI 授权登录
- Web OAuth 登录（浏览器跳转）
- 二维码扫码登录（嵌入二维码）
- 组织结构同步（部门 + 成员）
- 钉钉用户激活为系统用户

## 1. 功能流程概览

### 1.1 登录流程（三种入口）
1) **钉钉内 JSAPI**：前端调用 JSAPI 获取 `authCode` → 后端换取用户信息 → 绑定/创建本地用户 → 返回 JWT。
2) **Web OAuth**：前端打开钉钉 OAuth 登录页 → 回跳 `redirect_uri` → 前端拿 `code` 调后端 `/web-login` → 返回 JWT。
3) **二维码扫码**：前端加载 `DTFrameLogin` 生成二维码 → 回调 `code` → 后端 `/web-login` → 返回 JWT。

### 1.2 组织同步流程
- 后端拉取部门列表 → upsert `dingtalk_departments`。
- 按部门分页拉取成员 → upsert `dingtalk_users`。
- 统计同步结果 → 写入 `dingtalk_sync_runs`。
- 可选：如果本地用户绑定的钉钉身份不在通讯录里，自动禁用该用户。

## 2. 配置与依赖

### 2.1 必需环境变量（后端）
```bash
DINGTALK_CLIENT_ID=你的AppKey
DINGTALK_CLIENT_SECRET=你的AppSecret
DINGTALK_AGENT_ID=你的AgentId
DINGTALK_CORP_ID=你的CorpId               # 可选：也可由前端传
DINGTALK_QR_REDIRECT_URI=https://your.domain/login
DINGTALK_WEB_REDIRECT_URI=https://your.domain/login  # 不填则用 FRONTEND_BASE_URL/login
DINGTALK_ADMIN_USERIDS=userid1,userid2   # 可选，自动赋予 admin 角色
DINGTALK_ADMIN_UNIONIDS=unionid1,unionid2
FRONTEND_BASE_URL=https://your.domain
SECRET_KEY=替换为安全随机值
JWT_SECRET_KEY=替换为安全随机值
```

### 2.2 前端环境变量
```bash
VITE_API_BASE_URL=https://your.domain/api
VITE_DINGTALK_CORP_ID=你的CorpId  # 可选
```

### 2.3 Python 依赖（示例）
```bash
Flask
Flask-JWT-Extended
Flask-SQLAlchemy
Flask-Migrate
Flask-Cors
python-dotenv
```

### 2.4 前端依赖（示例）
```bash
npm i dingtalk-jsapi
```
二维码登录还需动态加载：
```
https://g.alicdn.com/dingding/h5-dingtalk-login/0.21.0/ddlogin.js
```

## 3. 数据模型（可直接使用以下 ORM）

> 下面是完整可运行的最小模型集合，已包含 DingTalk 登录和组织同步所需的所有表。

### 3.1 RBAC 与用户模型（必需）
**`backend/app/models/rbac.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RBAC models: users, roles, permissions, groups, identities."""

from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from app import db

user_roles = db.Table(
    'user_roles',
    db.Column('user_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
    db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True),
)

group_roles = db.Table(
    'group_roles',
    db.Column('group_id', db.Integer, db.ForeignKey('groups.id'), primary_key=True),
    db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True),
)

user_groups = db.Table(
    'user_groups',
    db.Column('user_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
    db.Column('group_id', db.Integer, db.ForeignKey('groups.id'), primary_key=True),
)

role_permissions = db.Table(
    'role_permissions',
    db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True),
    db.Column('permission_id', db.Integer, db.ForeignKey('permissions.id'), primary_key=True),
)


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login_at = db.Column(db.DateTime)

    roles = db.relationship('Role', secondary=user_roles, back_populates='users')
    groups = db.relationship('Group', secondary=user_groups, back_populates='users')
    identities = db.relationship('AuthIdentity', back_populates='user', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login_at': self.last_login_at.isoformat() if self.last_login_at else None,
        }


class Role(db.Model):
    __tablename__ = 'roles'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(200))

    permissions = db.relationship('Permission', secondary=role_permissions, back_populates='roles')
    users = db.relationship('User', secondary=user_roles, back_populates='roles')
    groups = db.relationship('Group', secondary=group_roles, back_populates='roles')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'permission_ids': [permission.id for permission in self.permissions],
        }


class Permission(db.Model):
    __tablename__ = 'permissions'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(200))

    roles = db.relationship('Role', secondary=role_permissions, back_populates='permissions')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
        }


class Group(db.Model):
    __tablename__ = 'groups'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.String(200))

    roles = db.relationship('Role', secondary=group_roles, back_populates='groups')
    users = db.relationship('User', secondary=user_groups, back_populates='groups')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'role_ids': [role.id for role in self.roles],
        }


class AuthIdentity(db.Model):
    __tablename__ = 'auth_identities'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    provider = db.Column(db.String(50), nullable=False)
    provider_user_id = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', back_populates='identities')

    __table_args__ = (
        db.UniqueConstraint('provider', 'provider_user_id', name='uq_provider_identity'),
    )
```

### 3.2 配置缓存表（用于缓存钉钉 access_token / jsapi_ticket）
**`backend/app/models/settings.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""应用全局设置"""

from datetime import datetime

from app import db


class AppSetting(db.Model):
    __tablename__ = 'app_settings'

    key = db.Column(db.String(100), primary_key=True)
    value = db.Column(db.String(200), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'key': self.key,
            'value': self.value,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
```

### 3.3 钉钉组织与身份表
**`backend/app/models/dingtalk.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DingTalk identity and org cache models."""

from datetime import datetime

from app import db


class DingtalkIdentity(db.Model):
    __tablename__ = 'dingtalk_identities'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    corp_id = db.Column(db.String(64), nullable=False, index=True)
    unionid = db.Column(db.String(128), index=True)
    userid = db.Column(db.String(128), index=True)
    openid = db.Column(db.String(128))
    name = db.Column(db.String(200))
    avatar = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('corp_id', 'unionid', name='uix_dingtalk_unionid'),
        db.UniqueConstraint('corp_id', 'userid', name='uix_dingtalk_userid'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'corp_id': self.corp_id,
            'unionid': self.unionid,
            'userid': self.userid,
            'openid': self.openid,
            'name': self.name,
            'avatar': self.avatar,
        }


class DingtalkDepartment(db.Model):
    __tablename__ = 'dingtalk_departments'

    id = db.Column(db.Integer, primary_key=True)
    corp_id = db.Column(db.String(64), nullable=False, index=True)
    dept_id = db.Column(db.Integer, nullable=False)
    parent_id = db.Column(db.Integer, nullable=False, default=0)
    name = db.Column(db.String(200), nullable=False)
    order = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('corp_id', 'dept_id', name='uix_dingtalk_dept'),
    )


class DingtalkUser(db.Model):
    __tablename__ = 'dingtalk_users'

    id = db.Column(db.Integer, primary_key=True)
    corp_id = db.Column(db.String(64), nullable=False, index=True)
    userid = db.Column(db.String(128), nullable=False)
    unionid = db.Column(db.String(128))
    name = db.Column(db.String(200))
    avatar = db.Column(db.String(500))
    mobile = db.Column(db.String(64))
    email = db.Column(db.String(200))
    department_ids = db.Column(db.Text)
    active = db.Column(db.Boolean, default=True)
    synced_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('corp_id', 'userid', name='uix_dingtalk_user'),
    )


class DingtalkSyncRun(db.Model):
    __tablename__ = 'dingtalk_sync_runs'

    id = db.Column(db.Integer, primary_key=True)
    corp_id = db.Column(db.String(64), nullable=False, index=True)
    status = db.Column(db.String(32), nullable=False, default='running')
    dept_count = db.Column(db.Integer, default=0)
    user_count = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    finished_at = db.Column(db.DateTime)

    def to_dict(self):
        return {
            'id': self.id,
            'corp_id': self.corp_id,
            'status': self.status,
            'dept_count': self.dept_count,
            'user_count': self.user_count,
            'error_message': self.error_message,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'finished_at': self.finished_at.isoformat() if self.finished_at else None,
        }
```

### 3.4 审计日志表（可选，但建议保留）
**`backend/app/models/audit.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit log models."""

from datetime import datetime

from app import db


class AuditLog(db.Model):
    __tablename__ = 'admin_audit_logs'

    id = db.Column(db.Integer, primary_key=True)
    actor_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), index=True)
    action = db.Column(db.String(120), nullable=False)
    corp_id = db.Column(db.String(64), index=True)
    target_type = db.Column(db.String(64))
    target_id = db.Column(db.String(128))
    target_userid = db.Column(db.String(128))
    target_unionid = db.Column(db.String(128))
    target_name = db.Column(db.String(200))
    target_mobile_masked = db.Column(db.String(64))
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'actor_user_id': self.actor_user_id,
            'action': self.action,
            'corp_id': self.corp_id,
            'target_type': self.target_type,
            'target_id': self.target_id,
            'target_userid': self.target_userid,
            'target_unionid': self.target_unionid,
            'target_name': self.target_name,
            'target_mobile_masked': self.target_mobile_masked,
            'details': self.details,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
```

### 3.5 脱敏工具（用于手机号展示）
**`backend/app/utils/masking.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Data masking helpers."""


def mask_mobile(mobile):
    if not mobile:
        return None
    text = str(mobile)
    if len(text) < 8:
        return text
    return f"{text[:3]}****{text[-4:]}"
```

## 4. 后端完整实现

### 4.1 权限与用户序列化（包含钉钉 profile）
**`backend/app/auth/permissions.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Permission helpers and guard decorator."""

from functools import wraps

from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request

from app.models.rbac import User


def _collect_permissions(user):
    permissions = set()
    for role in user.roles:
        permissions.update(permission.name for permission in role.permissions)
    for group in user.groups:
        for role in group.roles:
            permissions.update(permission.name for permission in role.permissions)
    return permissions


def get_current_user():
    user_id = get_jwt_identity()
    if not user_id:
        return None
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None
    return User.query.get(user_id)


def require_permission(permission_name):
    def decorator(func):
        @wraps(func)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user or not user.is_active:
                return jsonify({'error': 'unauthorized'}), 401
            permissions = _collect_permissions(user)
            if permission_name not in permissions:
                return jsonify({'error': 'forbidden'}), 403
            return func(*args, **kwargs)

        return wrapper

    return decorator


def guard_permission(permission_name):
    if request.method == 'OPTIONS':
        return None
    try:
        verify_jwt_in_request(optional=True)
    except Exception:
        return jsonify({'error': 'unauthorized'}), 401
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({'error': 'unauthorized'}), 401
    permissions = _collect_permissions(user)
    if permission_name not in permissions:
        return jsonify({'error': 'forbidden'}), 403
    return None


def guard_any_permission(permission_names):
    if request.method == 'OPTIONS':
        return None
    try:
        verify_jwt_in_request(optional=True)
    except Exception:
        return jsonify({'error': 'unauthorized'}), 401
    user = get_current_user()
    if not user or not user.is_active:
        return jsonify({'error': 'unauthorized'}), 401
    permissions = _collect_permissions(user)
    if not permissions.intersection(permission_names):
        return jsonify({'error': 'forbidden'}), 403
    return None


def serialize_user(user):
    if not user:
        return None
    from app.models.dingtalk import DingtalkDepartment, DingtalkIdentity, DingtalkUser
    from app.utils.masking import mask_mobile
    dingtalk_identity = DingtalkIdentity.query.filter_by(user_id=user.id).first()
    dingtalk_profile = None
    if dingtalk_identity:
        record = None
        if dingtalk_identity.userid:
            record = DingtalkUser.query.filter_by(
                corp_id=dingtalk_identity.corp_id,
                userid=dingtalk_identity.userid
            ).first()
        if not record and dingtalk_identity.unionid:
            record = DingtalkUser.query.filter_by(
                corp_id=dingtalk_identity.corp_id,
                unionid=dingtalk_identity.unionid
            ).first()
        if record:
            dept_ids = record.department_ids.split(',') if record.department_ids else []
            dept_id_ints = [int(item) for item in dept_ids if str(item).isdigit()]
            dept_name_map = {}
            if dept_id_ints:
                departments = DingtalkDepartment.query.filter_by(
                    corp_id=record.corp_id
                ).filter(DingtalkDepartment.dept_id.in_(dept_id_ints)).all()
                dept_name_map = {str(item.dept_id): item.name for item in departments}
            dept_names = [dept_name_map.get(str(item)) for item in dept_ids if dept_name_map.get(str(item))]
            dingtalk_profile = {
                'corp_id': record.corp_id,
                'userid': record.userid,
                'unionid': record.unionid,
                'name': record.name,
                'avatar': record.avatar,
                'mobile': mask_mobile(record.mobile),
                'email': record.email,
                'department_ids': dept_ids,
                'department_names': dept_names,
            }
    return {
        **user.to_dict(),
        'role_ids': [role.id for role in user.roles],
        'group_ids': [group.id for group in user.groups],
        'permissions': sorted(_collect_permissions(user)),
        'dingtalk': dingtalk_identity.to_dict() if dingtalk_identity else None,
        'dingtalk_profile': dingtalk_profile,
    }
```

### 4.2 审计日志服务（可选）
**`backend/app/services/audit.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Audit logging helpers."""

import json

from flask import request

from app import db
from app.auth.permissions import get_current_user
from app.models.audit import AuditLog


def log_audit(action, target_type=None, target_id=None, target_name=None, details=None, corp_id=None):
    actor = get_current_user()
    payload = None
    if details is not None:
        if isinstance(details, str):
            payload = details
        else:
            payload = json.dumps(details, ensure_ascii=True)

    log = AuditLog(
        actor_user_id=actor.id if actor else None,
        action=action,
        corp_id=corp_id,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        target_name=target_name,
        details=payload,
        ip_address=request.headers.get('X-Forwarded-For', request.remote_addr),
        user_agent=request.headers.get('User-Agent')
    )
    db.session.add(log)
    return log
```

### 4.3 钉钉 API 服务层（核心）
**`backend/app/services/dingtalk.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DingTalk API helpers."""

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from urllib.error import URLError

from flask import current_app

from app import db
from app.models.settings import AppSetting


DINGTALK_BASE_URL = 'https://oapi.dingtalk.com'
DT_WEB_LOGIN_URL = 'https://login.dingtalk.com/oauth2/auth'
DT_API_BASE_URL = 'https://api.dingtalk.com'
DEFAULT_TIMEOUT = 10


class DingTalkError(RuntimeError):
    pass


def _get_setting_value(key):
    setting = db.session.get(AppSetting, key)
    return setting.value if setting else None


def _set_setting_value(key, value):
    setting = db.session.get(AppSetting, key)
    if setting:
        setting.value = value
    else:
        db.session.add(AppSetting(key=key, value=value))


def _get_cached_value(key):
    value = _get_setting_value(key)
    expires_at = _get_setting_value(f'{key}_expires')
    if not value or not expires_at:
        return None
    try:
        expires_at = float(expires_at)
    except (TypeError, ValueError):
        return None
    if expires_at <= time.time():
        return None
    return value


def _set_cached_value(key, value, expires_in):
    expires_at = time.time() + max(expires_in - 120, 60)
    _set_setting_value(key, value)
    _set_setting_value(f'{key}_expires', str(expires_at))
    db.session.commit()


def _request_json(method, url, params=None, json_body=None, headers=None):
    if params:
        url = f"{url}?{urlencode(params)}"
    data = None
    headers = headers or {}
    if json_body is not None:
        data = json.dumps(json_body).encode('utf-8')
        headers['Content-Type'] = 'application/json; charset=utf-8'
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=DEFAULT_TIMEOUT) as resp:
            payload = resp.read().decode('utf-8')
    except URLError as exc:
        raise DingTalkError(f'request failed: {exc}') from exc
    data = json.loads(payload or '{}')
    if isinstance(data, dict):
        if 'errcode' in data and data.get('errcode', 0) != 0:
            raise DingTalkError(f"{data.get('errmsg')} ({data.get('errcode')})")
        if 'code' in data and data.get('code', 0) not in (0, '0'):
            raise DingTalkError(f"{data.get('message')} ({data.get('code')})")
    return data


def _get_app_config():
    app = current_app
    client_id = app.config.get('DINGTALK_CLIENT_ID')
    client_secret = app.config.get('DINGTALK_CLIENT_SECRET')
    agent_id = app.config.get('DINGTALK_AGENT_ID')
    if not client_id or not client_secret or not agent_id:
        raise DingTalkError('DingTalk config missing')
    return client_id, client_secret, agent_id


def get_access_token():
    cached = _get_cached_value('dingtalk_access_token')
    if cached:
        return cached
    client_id, client_secret, _ = _get_app_config()
    data = _request_json(
        'GET',
        f'{DINGTALK_BASE_URL}/gettoken',
        params={'appkey': client_id, 'appsecret': client_secret}
    )
    token = data.get('access_token')
    if not token:
        raise DingTalkError('access_token missing')
    _set_cached_value('dingtalk_access_token', token, data.get('expires_in', 7200))
    return token


def get_jsapi_ticket():
    cached = _get_cached_value('dingtalk_jsapi_ticket')
    if cached:
        return cached
    token = get_access_token()
    data = _request_json(
        'GET',
        f'{DINGTALK_BASE_URL}/get_jsapi_ticket',
        params={'access_token': token}
    )
    ticket = data.get('ticket')
    if not ticket:
        raise DingTalkError('jsapi ticket missing')
    _set_cached_value('dingtalk_jsapi_ticket', ticket, data.get('expires_in', 7200))
    return ticket


def build_signature(ticket, nonce_str, timestamp, url):
    plain = f"jsapi_ticket={ticket}&noncestr={nonce_str}&timestamp={timestamp}&url={url}"
    return hashlib.sha1(plain.encode('utf-8')).hexdigest()


def build_jsapi_config(corp_id, url, js_api_list=None):
    _, _, agent_id = _get_app_config()
    ticket = get_jsapi_ticket()
    nonce_str = secrets.token_urlsafe(8)
    timestamp = int(time.time())
    signature = build_signature(ticket, nonce_str, timestamp, url)
    return {
        'agentId': agent_id,
        'corpId': corp_id,
        'timeStamp': timestamp,
        'nonceStr': nonce_str,
        'signature': signature,
        'type': 0,
        'jsApiList': js_api_list or ['runtime.permission.requestAuthCode']
    }


def request_auth_code_user(auth_code):
    token = get_access_token()
    data = _request_json(
        'GET',
        f'{DINGTALK_BASE_URL}/user/getuserinfo',
        params={'access_token': token, 'code': auth_code}
    )
    userid = data.get('userid')
    if not userid:
        raise DingTalkError('userid missing')
    return userid


def fetch_user_detail(userid):
    token = get_access_token()
    data = _request_json(
        'POST',
        f'{DINGTALK_BASE_URL}/topapi/v2/user/get',
        params={'access_token': token},
        json_body={'userid': userid}
    )
    return data.get('result') or {}


def fetch_user_by_unionid(unionid):
    token = get_access_token()
    data = _request_json(
        'POST',
        f'{DINGTALK_BASE_URL}/topapi/user/getbyunionid',
        params={'access_token': token},
        json_body={'unionid': unionid}
    )
    result = data.get('result') or {}
    return result.get('userid')


def get_user_by_auth_code(auth_code):
    userid = request_auth_code_user(auth_code)
    detail = fetch_user_detail(userid)
    detail['userid'] = userid
    return detail


def get_user_by_qr_code(tmp_auth_code):
    token = get_access_token()
    data = _request_json(
        'POST',
        f'{DINGTALK_BASE_URL}/sns/getuserinfo_bycode',
        params={'access_token': token},
        json_body={'tmp_auth_code': tmp_auth_code}
    )
    user_info = data.get('user_info') or {}
    unionid = user_info.get('unionid')
    userid = fetch_user_by_unionid(unionid) if unionid else None
    detail = fetch_user_detail(userid) if userid else {}
    if not unionid:
        unionid = detail.get('unionid')
    return {
        'unionid': unionid,
        'userid': userid,
        'name': detail.get('name') or user_info.get('nick'),
        'avatar': detail.get('avatar'),
        'detail': detail,
    }


def build_qr_url(state):
    client_id, _, _ = _get_app_config()
    redirect_uri = current_app.config.get('DINGTALK_QR_REDIRECT_URI')
    if not redirect_uri:
        raise DingTalkError('DINGTALK_QR_REDIRECT_URI missing')
    encoded = quote(redirect_uri, safe='')
    return (
        'https://oapi.dingtalk.com/connect/qrconnect'
        f'?appid={client_id}&response_type=code&scope=snsapi_login&state={state}&redirect_uri={encoded}'
    )


def build_web_login_url(state, redirect_uri, corp_id=None):
    client_id, _, _ = _get_app_config()
    params = {
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'client_id': client_id,
        'scope': 'openid corpid',
        'state': state,
        'prompt': 'consent',
    }
    if corp_id:
        params['corpId'] = corp_id
    return f"{DT_WEB_LOGIN_URL}?{urlencode(params, safe='', quote_via=quote)}"


def exchange_auth_code_for_user_token(auth_code):
    client_id, client_secret, _ = _get_app_config()
    data = _request_json(
        'POST',
        f'{DT_API_BASE_URL}/v1.0/oauth2/userAccessToken',
        json_body={
            'clientId': client_id,
            'clientSecret': client_secret,
            'code': auth_code,
            'grantType': 'authorization_code'
        }
    )
    token = data.get('accessToken')
    if not token:
        raise DingTalkError('user access token missing')
    return token


def fetch_user_profile(user_access_token):
    data = _request_json(
        'GET',
        f'{DT_API_BASE_URL}/v1.0/contact/users/me',
        headers={'x-acs-dingtalk-access-token': user_access_token}
    )
    return data


def get_user_by_web_code(auth_code):
    user_token = exchange_auth_code_for_user_token(auth_code)
    profile = fetch_user_profile(user_token) or {}
    return {
        'unionid': profile.get('unionid') or profile.get('unionId'),
        'userid': profile.get('userid') or profile.get('userId'),
        'name': profile.get('name'),
        'avatar': profile.get('avatar'),
        'detail': profile,
    }


def generate_state():
    secret = current_app.config.get('SECRET_KEY', 'secret')
    nonce = secrets.token_urlsafe(8)
    timestamp = int(time.time())
    payload = f'{timestamp}:{nonce}'
    signature = hmac.new(secret.encode('utf-8'), payload.encode('utf-8'), hashlib.sha256).hexdigest()
    return f'{payload}:{signature}'


def validate_state(state, max_age=600):
    if not state or state.count(':') < 2:
        return False
    parts = state.split(':')
    timestamp, nonce, signature = parts[0], parts[1], parts[2]
    try:
        timestamp = int(timestamp)
    except ValueError:
        return False
    if time.time() - timestamp > max_age:
        return False
    secret = current_app.config.get('SECRET_KEY', 'secret')
    payload = f'{timestamp}:{nonce}'
    expected = hmac.new(secret.encode('utf-8'), payload.encode('utf-8'), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def fetch_departments():
    token = get_access_token()
    data = _request_json(
        'GET',
        f'{DINGTALK_BASE_URL}/department/list',
        params={'access_token': token}
    )
    return data.get('department') or data.get('result') or []


def fetch_department_users(dept_id):
    token = get_access_token()
    users = []
    offset = 0
    size = 100
    while True:
        data = _request_json(
            'GET',
            f'{DINGTALK_BASE_URL}/user/list',
            params={
                'access_token': token,
                'department_id': dept_id,
                'offset': offset,
                'size': size
            }
        )
        users.extend(data.get('userlist') or [])
        if not data.get('hasMore'):
            break
        offset += size
    return users


def sync_org(corp_id):
    from app.models.dingtalk import DingtalkDepartment, DingtalkUser, DingtalkSyncRun, DingtalkIdentity
    from app.models.rbac import User

    run = DingtalkSyncRun(corp_id=corp_id, status='running', started_at=datetime.utcnow())
    db.session.add(run)
    db.session.commit()

    try:
        departments = fetch_departments()
        dept_count = 0
        user_count = 0
        seen_users = set()
        seen_unionids = set()
        for dept in departments:
            dept_id = int(dept.get('id') or 0)
            record = DingtalkDepartment.query.filter_by(corp_id=corp_id, dept_id=dept_id).first()
            if not record:
                record = DingtalkDepartment(corp_id=corp_id, dept_id=dept_id)
                db.session.add(record)
            record.name = dept.get('name')
            record.parent_id = int(dept.get('parentid') or dept.get('parent_id') or 0)
            record.order = dept.get('order')
            dept_count += 1

            for user in fetch_department_users(dept_id):
                userid = user.get('userid')
                unionid = user.get('unionid')
                if not userid:
                    continue
                user_record = DingtalkUser.query.filter_by(corp_id=corp_id, userid=userid).first()
                if not user_record:
                    user_record = DingtalkUser(corp_id=corp_id, userid=userid)
                    db.session.add(user_record)
                user_record.unionid = user.get('unionid')
                user_record.name = user.get('name')
                user_record.avatar = user.get('avatar')
                user_record.mobile = user.get('mobile')
                user_record.email = user.get('email')
                dept_ids = user.get('department') or []
                user_record.department_ids = ','.join(str(item) for item in dept_ids)
                user_record.active = bool(user.get('active', True))
                user_record.synced_at = datetime.utcnow()
                if userid not in seen_users:
                    seen_users.add(userid)
                    user_count += 1
                if unionid:
                    seen_unionids.add(unionid)

        disabled_users = []
        identities = DingtalkIdentity.query.filter_by(corp_id=corp_id).all()
        for identity in identities:
            user = User.query.get(identity.user_id)
            if not user or not user.is_active:
                continue
            present = False
            if identity.userid:
                present = identity.userid in seen_users
            elif identity.unionid and seen_unionids:
                present = identity.unionid in seen_unionids
            else:
                continue
            if not present:
                user.is_active = False
                disabled_users.append({
                    'user_id': user.id,
                    'username': user.username,
                    'userid': identity.userid,
                    'unionid': identity.unionid,
                })

        db.session.commit()

        run.status = 'success'
        run.dept_count = dept_count
        run.user_count = user_count
        run.finished_at = datetime.utcnow()
        db.session.commit()
        return run, disabled_users
    except Exception as exc:
        db.session.rollback()
        run.status = 'failed'
        run.error_message = str(exc)
        run.finished_at = datetime.utcnow()
        db.session.commit()
        raise
```

### 4.4 登录与 OAuth 路由（核心）
**`backend/app/routes/auth.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Authentication API."""

from datetime import datetime
from datetime import datetime
import secrets

from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
    unset_jwt_cookies,
)

from app import db
from app.auth.permissions import serialize_user
from app.models.rbac import User, Role
from app.models.dingtalk import DingtalkIdentity
from app.services.dingtalk import (
    DingTalkError,
    build_jsapi_config,
    build_qr_url,
    build_web_login_url,
    generate_state,
    get_user_by_auth_code,
    get_user_by_qr_code,
    get_user_by_web_code,
    validate_state,
)

bp = Blueprint('auth', __name__, url_prefix='/api/auth')


@bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    identifier = data.get('username') or data.get('email') or data.get('login')
    password = data.get('password')

    if not identifier or not password:
        return jsonify({'error': 'missing credentials'}), 400

    user = User.query.filter(
        (User.username == identifier) | (User.email == identifier)
    ).first()

    if not user or not user.is_active:
        return jsonify({'error': 'invalid credentials'}), 401

    has_dingtalk_identity = DingtalkIdentity.query.filter_by(user_id=user.id).first()
    if has_dingtalk_identity:
        return jsonify({'error': 'password login disabled for dingtalk users'}), 403

    if not user.check_password(password):
        return jsonify({'error': 'invalid credentials'}), 401

    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    user.last_login_at = datetime.utcnow()
    db.session.commit()

    return jsonify({
        'user': serialize_user(user),
        'access_token': access_token,
        'refresh_token': refresh_token,
    })


@bp.route('/logout', methods=['POST'])
def logout():
    response = jsonify({'status': 'ok'})
    unset_jwt_cookies(response)
    return response


@bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    access_token = create_access_token(identity=str(user_id))
    refresh_token = create_refresh_token(identity=str(user_id))
    return jsonify({
        'access_token': access_token,
        'refresh_token': refresh_token,
    })


@bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    user_id = get_jwt_identity()
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return jsonify({'error': 'unauthorized'}), 401
    user = User.query.get(user_id)
    if not user or not user.is_active:
        return jsonify({'error': 'unauthorized'}), 401
    return jsonify({'user': serialize_user(user)})


def _ensure_role(name):
    role = Role.query.filter_by(name=name).first()
    if not role:
        role = Role(name=name, description=f'{name} role')
        db.session.add(role)
        db.session.commit()
    return role


def _parse_csv(value):
    if not value:
        return set()
    return {item.strip() for item in value.split(',') if item.strip()}


def _apply_dingtalk_role_overrides(user, identity):
    admin_userids = _parse_csv(current_app.config.get('DINGTALK_ADMIN_USERIDS'))
    admin_unionids = _parse_csv(current_app.config.get('DINGTALK_ADMIN_UNIONIDS'))
    if not admin_userids and not admin_unionids:
        return
    if identity.userid in admin_userids or identity.unionid in admin_unionids:
        admin_role = _ensure_role('admin')
        if admin_role not in user.roles:
            user.roles.append(admin_role)


def _resolve_or_create_user(corp_id, profile):
    unionid = profile.get('unionid')
    userid = profile.get('userid')
    name = profile.get('name')
    avatar = profile.get('avatar')

    identity = None
    if unionid:
        identity = DingtalkIdentity.query.filter_by(corp_id=corp_id, unionid=unionid).first()
    if not identity and userid:
        identity = DingtalkIdentity.query.filter_by(corp_id=corp_id, userid=userid).first()

    if identity:
        user = User.query.get(identity.user_id)
    else:
        username_seed = userid or unionid or f'dingtalk_{corp_id}'
        username = f'dingtalk_{username_seed}'
        if User.query.filter_by(username=username).first():
            username = f'{username}_{int(datetime.utcnow().timestamp())}'
        user = User(username=username, is_active=True)
        user.set_password(secrets.token_urlsafe(16))
        user.roles.append(_ensure_role('guest'))
        db.session.add(user)
        db.session.commit()

        identity = DingtalkIdentity(user_id=user.id, corp_id=corp_id)
        db.session.add(identity)

    identity.unionid = unionid or identity.unionid
    identity.userid = userid or identity.userid
    identity.name = name or identity.name
    identity.avatar = avatar or identity.avatar
    _apply_dingtalk_role_overrides(user, identity)
    db.session.commit()

    return user


@bp.route('/dingtalk/config', methods=['GET'])
def dingtalk_config():
    corp_id = request.args.get('corpId') or request.args.get('corp_id') or current_app.config.get('DINGTALK_CORP_ID')
    url = request.args.get('url')
    if not corp_id or not url:
        return jsonify({'error': 'corp_id and url required'}), 400
    try:
        config = build_jsapi_config(corp_id, url)
    except DingTalkError as exc:
        return jsonify({'error': str(exc)}), 400
    return jsonify(config)


@bp.route('/dingtalk/login', methods=['POST'])
def dingtalk_login():
    data = request.get_json(silent=True) or {}
    corp_id = data.get('corp_id') or data.get('corpId') or current_app.config.get('DINGTALK_CORP_ID')
    auth_code = data.get('auth_code') or data.get('code') or data.get('authCode')
    if not corp_id or not auth_code:
        return jsonify({'error': 'corp_id and auth_code required'}), 400

    try:
        profile = get_user_by_auth_code(auth_code)
    except DingTalkError as exc:
        return jsonify({'error': str(exc)}), 400

    user = _resolve_or_create_user(corp_id, profile)
    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    user.last_login_at = datetime.utcnow()
    db.session.commit()

    return jsonify({
        'user': serialize_user(user),
        'access_token': access_token,
        'refresh_token': refresh_token,
    })


@bp.route('/dingtalk/qr-url', methods=['GET'])
def dingtalk_qr_url():
    try:
        state = generate_state()
        url = build_qr_url(state)
    except DingTalkError as exc:
        return jsonify({'error': str(exc)}), 400
    return jsonify({'url': url, 'state': state})


@bp.route('/dingtalk/qr-callback', methods=['GET'])
def dingtalk_qr_callback():
    code = request.args.get('code')
    state = request.args.get('state')
    if not code or not state:
        return jsonify({'error': 'code and state required'}), 400
    if not validate_state(state):
        return jsonify({'error': 'invalid state'}), 400

    corp_id = current_app.config.get('DINGTALK_CORP_ID')
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    try:
        profile = get_user_by_qr_code(code)
    except DingTalkError as exc:
        return jsonify({'error': str(exc)}), 400

    user = _resolve_or_create_user(corp_id, profile)
    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))
    user.last_login_at = datetime.utcnow()
    db.session.commit()

    target = f"{current_app.config.get('FRONTEND_BASE_URL').rstrip('/')}/dashboard"
    return jsonify({
        'redirect': target,
        'access_token': access_token,
        'refresh_token': refresh_token,
    })


@bp.route('/dingtalk/web-url', methods=['GET'])
def dingtalk_web_url():
    corp_id = request.args.get('corpId') or request.args.get('corp_id') or current_app.config.get('DINGTALK_CORP_ID')
    redirect_uri = current_app.config.get('DINGTALK_WEB_REDIRECT_URI')
    if not redirect_uri:
        redirect_uri = f"{current_app.config.get('FRONTEND_BASE_URL').rstrip('/')}/login"
    state = generate_state()
    url = build_web_login_url(state, redirect_uri, corp_id=corp_id)
    return jsonify({'url': url, 'state': state, 'redirect_uri': redirect_uri})


@bp.route('/dingtalk/web-params', methods=['GET'])
def dingtalk_web_params():
    corp_id = request.args.get('corpId') or request.args.get('corp_id') or current_app.config.get('DINGTALK_CORP_ID')
    redirect_uri = current_app.config.get('DINGTALK_WEB_REDIRECT_URI')
    if not redirect_uri:
        redirect_uri = f"{current_app.config.get('FRONTEND_BASE_URL').rstrip('/')}/login"
    client_id = current_app.config.get('DINGTALK_CLIENT_ID')
    state = generate_state()
    return jsonify({
        'redirect_uri': redirect_uri,
        'redirectUri': redirect_uri,
        'client_id': client_id,
        'clientId': client_id,
        'scope': 'openid corpid',
        'state': state,
        'prompt': 'consent',
        'corpId': corp_id,
    })


@bp.route('/dingtalk/web-login', methods=['POST'])
def dingtalk_web_login():
    data = request.get_json(silent=True) or {}
    auth_code = data.get('auth_code') or data.get('code') or data.get('authCode')
    state = data.get('state')
    corp_id = data.get('corp_id') or data.get('corpId') or current_app.config.get('DINGTALK_CORP_ID')
    if not auth_code:
        return jsonify({'error': 'auth_code required'}), 400
    if state and not validate_state(state):
        return jsonify({'error': 'invalid state'}), 400
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400

    try:
        profile = get_user_by_web_code(auth_code)
    except DingTalkError as exc:
        return jsonify({'error': str(exc)}), 400

    user = _resolve_or_create_user(corp_id, profile)
    access_token = create_access_token(identity=str(user.id))
    refresh_token = create_refresh_token(identity=str(user.id))

    user.last_login_at = datetime.utcnow()
    db.session.commit()

    return jsonify({
        'user': serialize_user(user),
        'access_token': access_token,
        'refresh_token': refresh_token,
    })
```

### 4.5 组织同步与激活路由（精简版，已包含全部钉钉相关逻辑）
> 以下内容从项目 `admin.py` 中抽取并整理为独立蓝图，功能完整且可直接注册。

**`backend/app/routes/admin_dingtalk.py`**
```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Admin DingTalk org sync APIs (extracted from project)."""

import secrets

from flask import Blueprint, jsonify, request, current_app

from app import db
from app.auth.permissions import require_permission, serialize_user
from app.models.rbac import Role, User
from app.models.dingtalk import DingtalkDepartment, DingtalkIdentity, DingtalkSyncRun, DingtalkUser
from app.services.audit import log_audit
from app.services.dingtalk import DingTalkError, sync_org
from app.utils.masking import mask_mobile

bp = Blueprint('admin', __name__, url_prefix='/api/admin')


def _resolve_corp_id():
    return request.args.get('corp_id') or current_app.config.get('DINGTALK_CORP_ID')


def _parse_department_ids(value):
    if not value:
        return []
    return [item for item in value.split(',') if item]


def _ensure_role(name):
    role = Role.query.filter_by(name=name).first()
    if not role:
        role = Role(name=name, description=f'{name} role')
        db.session.add(role)
        db.session.commit()
    return role


def _build_identity_maps(corp_id):
    identities = DingtalkIdentity.query.filter_by(corp_id=corp_id).all()
    user_ids = set()
    by_userid = {}
    by_unionid = {}
    for identity in identities:
        if identity.userid:
            by_userid[identity.userid] = identity
        if identity.unionid:
            by_unionid[identity.unionid] = identity
        user_ids.add(identity.user_id)
    users = {}
    if user_ids:
        users = {user.id: user for user in User.query.filter(User.id.in_(user_ids)).all()}
    return by_userid, by_unionid, users


def _department_to_dict(dept):
    return {
        'id': dept.id,
        'corp_id': dept.corp_id,
        'dept_id': dept.dept_id,
        'parent_id': dept.parent_id,
        'name': dept.name,
        'order': dept.order,
        'updated_at': dept.updated_at.isoformat() if dept.updated_at else None,
    }


def _user_to_dict(user):
    dept_ids = _parse_department_ids(user.department_ids or '')
    return {
        'id': user.id,
        'corp_id': user.corp_id,
        'userid': user.userid,
        'unionid': user.unionid,
        'name': user.name,
        'avatar': user.avatar,
        'mobile': mask_mobile(user.mobile),
        'email': user.email,
        'department_ids': dept_ids,
        'active': user.active,
        'synced_at': user.synced_at.isoformat() if user.synced_at else None,
    }


@bp.route('/dingtalk/sync', methods=['POST'])
@require_permission('org:sync')
def sync_dingtalk_org():
    data = request.get_json(silent=True) or {}
    corp_id = data.get('corp_id') or current_app.config.get('DINGTALK_CORP_ID')
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    try:
        run, disabled_users = sync_org(corp_id)
    except DingTalkError as exc:
        return jsonify({'error': str(exc)}), 400
    log_audit(
        'dingtalk.sync',
        target_type='dingtalk_org',
        target_id=corp_id,
        details={
            'status': run.status,
            'dept_count': run.dept_count,
            'user_count': run.user_count,
        },
        corp_id=corp_id
    )
    for disabled in disabled_users:
        log_audit(
            'user.disable.auto',
            target_type='user',
            target_id=disabled.get('user_id'),
            target_name=disabled.get('username'),
            details={
                'reason': 'dingtalk_missing',
                'identity_userid': disabled.get('userid'),
                'identity_unionid': disabled.get('unionid'),
            },
            corp_id=corp_id
        )
    db.session.commit()
    return jsonify({'run': run.to_dict()}), 200


@bp.route('/dingtalk/sync/status', methods=['GET'])
@require_permission('org:sync')
def sync_dingtalk_status():
    corp_id = _resolve_corp_id()
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    run = (
        DingtalkSyncRun.query.filter_by(corp_id=corp_id)
        .order_by(DingtalkSyncRun.started_at.desc())
        .first()
    )
    return jsonify({'run': run.to_dict() if run else None})


@bp.route('/dingtalk/departments', methods=['GET'])
@require_permission('org:sync')
def list_dingtalk_departments():
    corp_id = _resolve_corp_id()
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    items = (
        DingtalkDepartment.query.filter_by(corp_id=corp_id)
        .order_by(DingtalkDepartment.parent_id.asc(), DingtalkDepartment.order.asc())
        .all()
    )
    return jsonify({'items': [_department_to_dict(item) for item in items]})


@bp.route('/dingtalk/users', methods=['GET'])
@require_permission('org:sync')
def list_dingtalk_users():
    corp_id = _resolve_corp_id()
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    dept_id = request.args.get('dept_id')
    users = (
        DingtalkUser.query.filter_by(corp_id=corp_id)
        .order_by(DingtalkUser.name.asc())
        .all()
    )
    identity_by_userid, identity_by_unionid, users_by_id = _build_identity_maps(corp_id)
    items = []
    for record in users:
        item = _user_to_dict(record)
        identity = None
        if record.userid and record.userid in identity_by_userid:
            identity = identity_by_userid[record.userid]
        elif record.unionid and record.unionid in identity_by_unionid:
            identity = identity_by_unionid[record.unionid]
        if identity:
            linked_user = users_by_id.get(identity.user_id)
            if linked_user:
                item['linked_user'] = {
                    'id': linked_user.id,
                    'username': linked_user.username,
                    'email': linked_user.email,
                    'is_active': linked_user.is_active,
                }
        items.append(item)
    if dept_id:
        items = [item for item in items if str(dept_id) in item.get('department_ids', [])]
    return jsonify({'items': items})


@bp.route('/dingtalk/users/activate', methods=['POST'])
@require_permission('users:manage')
def activate_dingtalk_user():
    corp_id = _resolve_corp_id()
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    data = request.get_json(silent=True) or {}
    userid = data.get('userid')
    unionid = data.get('unionid')
    if not userid and not unionid:
        return jsonify({'error': 'userid or unionid required'}), 400

    record = None
    if userid:
        record = DingtalkUser.query.filter_by(corp_id=corp_id, userid=userid).first()
    if not record and unionid:
        record = DingtalkUser.query.filter_by(corp_id=corp_id, unionid=unionid).first()
    if not record:
        return jsonify({'error': 'dingtalk user not found'}), 404

    identity = None
    if record.userid:
        identity = DingtalkIdentity.query.filter_by(corp_id=corp_id, userid=record.userid).first()
    if not identity and record.unionid:
        identity = DingtalkIdentity.query.filter_by(corp_id=corp_id, unionid=record.unionid).first()

    user = None
    created = False
    if identity:
        user = User.query.get(identity.user_id)

    if not user:
        username_seed = record.userid or record.unionid or f'dingtalk_{corp_id}'
        username = f'dingtalk_{username_seed}'
        if User.query.filter_by(username=username).first():
            username = f'{username}_{int(datetime.utcnow().timestamp())}'
        user = User(username=username, email=record.email, is_active=True)
        user.set_password(secrets.token_urlsafe(16))
        user.roles.append(_ensure_role('guest'))
        db.session.add(user)
        db.session.flush()
        created = True

    if not identity:
        identity = DingtalkIdentity(user_id=user.id, corp_id=corp_id)
        db.session.add(identity)

    identity.unionid = record.unionid or identity.unionid
    identity.userid = record.userid or identity.userid
    identity.name = record.name or identity.name
    identity.avatar = record.avatar or identity.avatar

    log_audit(
        'dingtalk.user.activate',
        target_type='user',
        target_id=user.id,
        target_name=user.username,
        details={
            'corp_id': corp_id,
            'userid': record.userid,
            'unionid': record.unionid,
            'created': created,
        }
    )
    db.session.commit()
    return jsonify({'user': serialize_user(user)}), 201 if created else 200


@bp.route('/dingtalk/users/by-identity', methods=['GET'])
@require_permission('org:sync')
def get_dingtalk_user_by_identity():
    corp_id = _resolve_corp_id()
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    userid = request.args.get('userid')
    unionid = request.args.get('unionid')
    if not userid and not unionid:
        return jsonify({'error': 'userid or unionid required'}), 400
    record = None
    if userid:
        record = DingtalkUser.query.filter_by(corp_id=corp_id, userid=userid).first()
    if not record and unionid:
        record = DingtalkUser.query.filter_by(corp_id=corp_id, unionid=unionid).first()
    return jsonify({'user': _user_to_dict(record) if record else None})


@bp.route('/dingtalk/users/mobile', methods=['GET'])
@require_permission('users:manage')
def get_dingtalk_user_mobile():
    corp_id = _resolve_corp_id()
    if not corp_id:
        return jsonify({'error': 'corp_id required'}), 400
    userid = request.args.get('userid')
    unionid = request.args.get('unionid')
    if not userid and not unionid:
        return jsonify({'error': 'userid or unionid required'}), 400
    record = None
    if userid:
        record = DingtalkUser.query.filter_by(corp_id=corp_id, userid=userid).first()
    if not record and unionid:
        record = DingtalkUser.query.filter_by(corp_id=corp_id, unionid=unionid).first()
    if not record:
        return jsonify({'error': 'user not found'}), 404

    log_audit(
        'dingtalk.mobile.view',
        target_type='dingtalk_user',
        target_id=record.userid or record.unionid,
        target_name=record.name,
        details={'mobile_masked': mask_mobile(record.mobile)},
        corp_id=corp_id
    )
    db.session.commit()

    return jsonify({'mobile': record.mobile, 'masked': mask_mobile(record.mobile)})
```

### 4.6 后端注册蓝图（示例）
在 `create_app` 中注册路由：
```python
from app.routes import auth
from app.routes import admin_dingtalk

app.register_blueprint(auth.bp)
app.register_blueprint(admin_dingtalk.bp)
```

## 5. 前端完整实现

### 5.1 API 封装
**`frontend/src/api/auth.js`**
```javascript
import apiClient from './config'

const login = (payload) => apiClient.post('/auth/login', payload)
const logout = () => apiClient.post('/auth/logout')
const fetchMe = () => apiClient.get('/auth/me')
const fetchDingTalkConfig = (params) => apiClient.get('/auth/dingtalk/config', { params })
const loginWithDingTalkCode = (payload) => apiClient.post('/auth/dingtalk/login', payload)
const fetchDingTalkQrUrl = () => apiClient.get('/auth/dingtalk/qr-url')
const fetchDingTalkWebUrl = (params) => apiClient.get('/auth/dingtalk/web-url', { params })
const fetchDingTalkWebParams = (params) => apiClient.get('/auth/dingtalk/web-params', { params })
const loginWithDingTalkWebCode = (payload) => apiClient.post('/auth/dingtalk/web-login', payload)

export {
  login,
  logout,
  fetchMe,
  fetchDingTalkConfig,
  loginWithDingTalkCode,
  fetchDingTalkQrUrl,
  fetchDingTalkWebUrl,
  fetchDingTalkWebParams,
  loginWithDingTalkWebCode
}
```

**`frontend/src/api/admin.js`**
```javascript
import apiClient from './config'

const fetchPermissions = () => apiClient.get('/admin/permissions')
const fetchRoles = () => apiClient.get('/admin/roles')
const createRole = (payload) => apiClient.post('/admin/roles', payload)
const updateRole = (id, payload) => apiClient.put(`/admin/roles/${id}`, payload)

const fetchGroups = () => apiClient.get('/admin/groups')
const createGroup = (payload) => apiClient.post('/admin/groups', payload)
const updateGroup = (id, payload) => apiClient.put(`/admin/groups/${id}`, payload)

const fetchUsers = () => apiClient.get('/admin/users')
const createUser = (payload) => apiClient.post('/admin/users', payload)
const updateUser = (id, payload) => apiClient.put(`/admin/users/${id}`, payload)

const syncDingTalkOrg = (payload) => apiClient.post('/admin/dingtalk/sync', payload)
const fetchDingTalkSyncStatus = (params) => apiClient.get('/admin/dingtalk/sync/status', { params })
const fetchDingTalkDepartments = (params) => apiClient.get('/admin/dingtalk/departments', { params })
const fetchDingTalkUsers = (params) => apiClient.get('/admin/dingtalk/users', { params })
const activateDingTalkUser = (payload) => apiClient.post('/admin/dingtalk/users/activate', payload)
const fetchDingTalkUserByIdentity = (params) =>
  apiClient.get('/admin/dingtalk/users/by-identity', { params })
const fetchDingTalkUserMobile = (params) =>
  apiClient.get('/admin/dingtalk/users/mobile', { params })
const fetchAuditLogs = (params) => apiClient.get('/admin/audit-logs', { params })

export {
  fetchPermissions,
  fetchRoles,
  createRole,
  updateRole,
  fetchGroups,
  createGroup,
  updateGroup,
  fetchUsers,
  createUser,
  updateUser,
  syncDingTalkOrg,
  fetchDingTalkSyncStatus,
  fetchDingTalkDepartments,
  fetchDingTalkUsers,
  activateDingTalkUser,
  fetchDingTalkUserByIdentity,
  fetchDingTalkUserMobile,
  fetchAuditLogs
}
```

### 5.2 登录页（完整）
**`frontend/src/views/Login.vue`**
```vue
<template>
  <div class="login">
    <el-card class="login-card">
      <template #header>
        <div class="card-header">
          <span>系统登录</span>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <el-tab-pane label="钉钉登录" name="dingtalk">
          <el-alert
            title="建议从钉钉工作台打开应用"
            type="info"
            show-icon
            :closable="false"
            class="mb-16"
          />

          <div class="ding-section">
            <el-button
              type="primary"
              :loading="dingLoading"
              :disabled="!corpId || !isDingTalk"
              @click="loginWithDingTalk"
            >
              钉钉内授权登录
            </el-button>
            <span v-if="!corpId" class="tip">请通过工作台打开应用获取 corpId</span>
            <span v-else-if="!isDingTalk" class="tip">非钉钉环境，请使用扫码登录</span>
          </div>

          <div class="web-section">
            <div class="qr-header">
              <span>网页登录授权</span>
              <el-button :loading="webLoading" @click="loginWithWeb">打开钉钉登录页</el-button>
            </div>
            <span class="tip">支持外部浏览器登录，回调到当前登录页</span>
          </div>

          <div class="qr-section">
            <div class="qr-header">
              <span>扫码登录（嵌入二维码）</span>
              <el-button :loading="qrLoading" @click="initQrLogin">刷新二维码</el-button>
            </div>
            <div class="qr-body">
              <div :id="qrContainerId" class="qr-frame" />
              <span v-if="qrError" class="tip error">{{ qrError }}</span>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="账号密码" name="password">
          <el-form :model="form" label-width="80px" @submit.prevent="submit">
            <el-form-item label="账号">
              <el-input v-model="form.identifier" placeholder="用户名或邮箱" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="form.password" type="password" show-password />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="loading" @click="submit">登录</el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import dd from 'dingtalk-jsapi'
import {
  fetchDingTalkConfig,
  fetchDingTalkWebParams,
  fetchDingTalkWebUrl,
  login,
  loginWithDingTalkCode,
  loginWithDingTalkWebCode
} from '../api/auth'
import { setAuthTokens, setUser } from '../stores/auth'

const router = useRouter()
const route = useRoute()
const loading = ref(false)
const dingLoading = ref(false)
const qrLoading = ref(false)
const webLoading = ref(false)
const qrError = ref('')
const activeTab = ref('dingtalk')
const qrContainerId = 'ding-qrcode'

const form = reactive({
  identifier: '',
  password: ''
})

const corpId = computed(() => route.query.corpId || import.meta.env.VITE_DINGTALK_CORP_ID || '')
const isDingTalk = computed(() => /DingTalk/i.test(navigator.userAgent))

const showError = (message, error) => {
  if (error?.response?.data?.error) {
    ElMessage.error(error.response.data.error)
    return
  }
  ElMessage.error(message)
}

const submit = async () => {
  if (!form.identifier || !form.password) {
    ElMessage.error('请输入账号和密码')
    return
  }
  loading.value = true
  try {
    const data = await login({
      username: form.identifier,
      password: form.password
    })
    setAuthTokens(data)
    setUser(data.user)
    ElMessage.success('登录成功')
    router.push(route.query.redirect || '/dashboard')
  } catch (error) {
    ElMessage.error('登录失败，请确认后端地址一致')
  } finally {
    loading.value = false
  }
}

const loginWithDingTalk = async () => {
  if (!corpId.value) {
    ElMessage.error('缺少 corpId')
    return
  }
  dingLoading.value = true
  try {
    const url = window.location.href.split('#')[0]
    const config = await fetchDingTalkConfig({ corpId: corpId.value, url })
    dd.config(config)
    dd.ready(async () => {
      dd.runtime.permission.requestAuthCode({
        corpId: config.corpId,
        onSuccess: async (result) => {
          const data = await loginWithDingTalkCode({
            corp_id: config.corpId,
            auth_code: result.code
          })
          setAuthTokens(data)
          setUser(data.user)
          ElMessage.success('登录成功')
          router.push(route.query.redirect || '/dashboard')
        },
        onFail: () => {
          ElMessage.error('获取授权码失败')
        }
      })
    })
    dd.error(() => {
      ElMessage.error('钉钉鉴权失败')
    })
  } catch (error) {
    ElMessage.error('钉钉登录失败')
  } finally {
    dingLoading.value = false
  }
}

const loginWithWeb = async () => {
  webLoading.value = true
  try {
    const data = await fetchDingTalkWebUrl({ corpId: corpId.value || undefined })
    window.location.href = data.url
  } catch (error) {
    showError('打开钉钉登录页失败', error)
  } finally {
    webLoading.value = false
  }
}

const loadDingTalkLoginSdk = () => new Promise((resolve, reject) => {
  if (window.DTFrameLogin) {
    resolve()
    return
  }
  const script = document.createElement('script')
  script.src = 'https://g.alicdn.com/dingding/h5-dingtalk-login/0.21.0/ddlogin.js'
  script.async = true
  script.onload = () => resolve()
  script.onerror = () => reject(new Error('load failed'))
  document.head.appendChild(script)
})

const handleWebLogin = async (code, state) => {
  if (!code) {
    return
  }
  loading.value = true
  try {
    const data = await loginWithDingTalkWebCode({
      auth_code: code,
      state,
      corp_id: corpId.value || undefined
    })
    setAuthTokens(data)
    setUser(data.user)
    ElMessage.success('登录成功')
    router.replace(route.query.redirect || '/dashboard')
  } catch (error) {
    showError('钉钉网页登录失败', error)
  } finally {
    loading.value = false
  }
}

const initQrLogin = async () => {
  qrLoading.value = true
  qrError.value = ''
  try {
    await loadDingTalkLoginSdk()
    const params = await fetchDingTalkWebParams({ corpId: corpId.value || undefined })
    const container = document.getElementById(qrContainerId)
    if (!container) {
      throw new Error('missing container')
    }
    container.innerHTML = ''
    const redirectUri = params.redirectUri || params.redirect_uri
    const encodedRedirectUri = redirectUri ? encodeURIComponent(redirectUri) : ''
    const clientId = params.clientId || params.client_id
    window.DTFrameLogin(
      {
        id: qrContainerId,
        width: 320,
        height: 320
      },
      {
        clientId,
        client_id: clientId,
        redirectUri,
        redirect_uri: encodedRedirectUri,
        responseType: 'code',
        response_type: 'code',
        scope: params.scope,
        state: params.state,
        prompt: params.prompt,
        corpId: params.corpId
      },
      (result) => {
        if (result?.redirectUrl) {
          window.location.href = result.redirectUrl
          return
        }
        const code = result?.authCode || result?.code
        handleWebLogin(code, params.state)
      },
      (errorMsg) => {
        qrError.value = errorMsg || '二维码加载失败'
      }
    )
  } catch (error) {
    qrError.value = '二维码加载失败'
  } finally {
    qrLoading.value = false
  }
}

onMounted(() => {
  const code = route.query.code || route.query.authCode
  if (code) {
    handleWebLogin(code, route.query.state)
  }
  initQrLogin()
  if (!isDingTalk.value) {
    activeTab.value = 'dingtalk'
  }
})
</script>

<style scoped>
.login {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
}

.login-card {
  width: 520px;
}

.card-header {
  text-align: center;
  font-weight: 600;
}

.mb-16 {
  margin-bottom: 16px;
}

.ding-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 16px;
}

.tip {
  color: #909399;
  font-size: 12px;
}

.qr-section {
  border-top: 1px solid #ebeef5;
  padding-top: 16px;
}

.web-section {
  border-top: 1px solid #ebeef5;
  padding-top: 16px;
  margin-bottom: 16px;
}

.qr-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.qr-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.qr-frame {
  width: 100%;
  height: 320px;
  border: 1px solid #ebeef5;
}

.error {
  color: #f56c6c;
}
</style>
```

### 5.3 组织同步页面（精简版，可直接使用）
**`frontend/src/views/DingtalkOrg.vue`**
```vue
<template>
  <div class="dingtalk-org">
    <el-card class="sync-panel" v-if="canSyncOrg">
      <div class="sync-info">
        <div class="sync-title">组织同步</div>
        <div class="sync-meta">
          <span>最近状态：{{ syncStatus?.status || '未同步' }}</span>
          <span v-if="syncStatus?.dept_count">部门数：{{ syncStatus.dept_count }}</span>
          <span v-if="syncStatus?.user_count">成员数：{{ syncStatus.user_count }}</span>
          <span v-if="syncStatus?.finished_at">完成时间：{{ syncStatus.finished_at }}</span>
        </div>
        <div v-if="syncStatus?.error_message" class="sync-error">{{ syncStatus.error_message }}</div>
      </div>
      <el-button type="primary" :loading="syncLoading" @click="triggerSync">同步组织结构</el-button>
    </el-card>

    <el-row :gutter="16" v-if="canSyncOrg">
      <el-col :xs="24" :sm="10" :md="8">
        <el-card class="org-card">
          <template #header>
            <div class="card-header">
              <span>部门结构</span>
              <el-button type="text" @click="refreshOrgData">刷新</el-button>
            </div>
          </template>
          <el-tree
            :data="deptTree"
            node-key="dept_id"
            :props="{ label: 'label', children: 'children' }"
            :expand-on-click-node="false"
            highlight-current
            @node-click="handleDeptSelect"
          />
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="14" :md="16">
        <el-card class="org-card">
          <template #header>
            <div class="card-header">
              <span>成员列表</span>
              <span class="muted">{{ selectedDeptLabel }}</span>
            </div>
          </template>
          <el-table :data="orgUsers" stripe>
            <el-table-column prop="name" label="姓名" />
            <el-table-column prop="userid" label="用户ID" min-width="160" />
            <el-table-column prop="unionid" label="UnionID" min-width="160" />
            <el-table-column prop="mobile" label="手机号" min-width="120" />
            <el-table-column prop="email" label="邮箱" min-width="160" />
            <el-table-column label="系统用户" min-width="180">
              <template #default="{ row }">
                <div v-if="row.linked_user">
                  <span>{{ row.linked_user.username || '已关联' }}</span>
                  <div v-if="row.linked_user.email" class="muted">{{ row.linked_user.email }}</div>
                </div>
                <el-button
                  v-else
                  size="small"
                  type="primary"
                  :loading="orgUserActivating[getOrgUserKey(row)]"
                  @click="activateOrgUser(row)"
                >
                  激活为用户
                </el-button>
              </template>
            </el-table-column>
            <el-table-column label="部门" min-width="180">
              <template #default="{ row }">
                {{ formatDeptNames(row.department_ids) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="160">
              <template #default="{ row }">
                <el-button type="text" @click="revealMobile(row)">查看手机号</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  syncDingTalkOrg,
  fetchDingTalkSyncStatus,
  fetchDingTalkDepartments,
  fetchDingTalkUsers,
  activateDingTalkUser,
  fetchDingTalkUserMobile
} from '../api/admin'
import { hasPermission } from '../stores/auth'

const canSyncOrg = computed(() => hasPermission('org:sync'))
const canViewMobile = computed(() => hasPermission('users:manage'))

const syncLoading = ref(false)
const syncStatus = ref(null)
const deptTree = ref([])
const orgUsers = ref([])
const selectedDeptId = ref(null)
const selectedDeptLabel = ref('全部部门')
const orgUserActivating = reactive({})

const loadSyncStatus = async () => {
  const data = await fetchDingTalkSyncStatus()
  syncStatus.value = data.run || null
}

const triggerSync = async () => {
  try {
    syncLoading.value = true
    await syncDingTalkOrg({})
    await loadSyncStatus()
    await loadOrgData()
    ElMessage.success('同步完成')
  } finally {
    syncLoading.value = false
  }
}

const buildDeptTree = (departments) => {
  const map = new Map()
  departments.forEach((dept) => {
    map.set(dept.dept_id, { ...dept, label: dept.name, children: [] })
  })
  const roots = []
  map.forEach((dept) => {
    if (dept.parent_id && map.has(dept.parent_id)) {
      map.get(dept.parent_id).children.push(dept)
    } else {
      roots.push(dept)
    }
  })
  deptTree.value = [{ label: '全部部门', dept_id: null, children: roots }]
}

const loadOrgData = async () => {
  const deptData = await fetchDingTalkDepartments({})
  const userData = await fetchDingTalkUsers({})
  buildDeptTree(deptData.items || [])
  orgUsers.value = userData.items || []
  selectedDeptLabel.value = '全部部门'
  selectedDeptId.value = null
}

const handleDeptSelect = (node) => {
  selectedDeptId.value = node.dept_id || null
  selectedDeptLabel.value = node.label
  if (!node.dept_id) {
    loadOrgData()
    return
  }
  fetchDingTalkUsers({ dept_id: node.dept_id }).then((data) => {
    orgUsers.value = data.items || []
  })
}

const refreshOrgData = () => loadOrgData()

const getOrgUserKey = (row) => row.userid || row.unionid || row.id

const activateOrgUser = async (row) => {
  const key = getOrgUserKey(row)
  if (!key) return
  try {
    orgUserActivating[key] = true
    const data = await activateDingTalkUser({ userid: row.userid, unionid: row.unionid })
    const user = data.user
    if (user) {
      row.linked_user = {
        id: user.id,
        username: user.username,
        email: user.email,
        is_active: user.is_active
      }
    }
    ElMessage.success('已激活为系统用户')
  } catch (error) {
    const message = error?.response?.data?.error || '激活失败'
    ElMessage.error(message)
  } finally {
    delete orgUserActivating[key]
  }
}

const revealMobile = async (row) => {
  if (!canViewMobile.value) {
    ElMessage.error('没有权限查看手机号')
    return
  }
  const data = await fetchDingTalkUserMobile({ userid: row.userid, unionid: row.unionid })
  row.mobile = data.mobile
}

const formatDeptNames = (deptIds) => {
  if (!deptIds?.length) return '-'
  const names = []
  deptIds.forEach((id) => {
    const found = findDeptName(id, deptTree.value)
    if (found) names.push(found)
  })
  return names.join(' / ') || '-'
}

const findDeptName = (deptId, nodes) => {
  for (const node of nodes) {
    if (node.dept_id === deptId) return node.label
    if (node.children?.length) {
      const found = findDeptName(deptId, node.children)
      if (found) return found
    }
  }
  return ''
}

onMounted(async () => {
  if (canSyncOrg.value) {
    await loadSyncStatus()
    await loadOrgData()
  }
})
</script>

<style scoped>
.sync-panel {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.sync-info {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.sync-title {
  font-weight: 600;
}

.sync-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  color: #909399;
  font-size: 12px;
}

.sync-error {
  color: #f56c6c;
  font-size: 12px;
}

.org-card {
  margin-bottom: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.muted {
  color: #909399;
  font-size: 12px;
}
</style>
```

## 6. 端到端使用步骤

1) **配置环境变量**（见 2.1）并确保数据库已迁移。
2) **后端启动**，确认 `/api/auth/dingtalk/web-url` 能返回 URL。
3) **前端启动**，登录页会自动初始化二维码；
4) **钉钉内登录**：在钉钉工作台打开 → 点击“钉钉内授权登录”。
5) **Web 登录**：浏览器点击“打开钉钉登录页”或扫码 → 回跳 `/login?code=...`。
6) **组织同步**：进入组织同步页面 → 点击“同步组织结构”。
7) **激活用户**：在成员列表点击“激活为用户”。

## 7. 安全与边界说明

- 钉钉身份绑定用户后，**密码登录会被拒绝**（安全限制）。
- `DINGTALK_ADMIN_USERIDS`/`DINGTALK_ADMIN_UNIONIDS` 可强制赋予管理员角色。
- `validate_state` 时效为 10 分钟（600 秒）。
- access_token / jsapi_ticket 缓存到 `app_settings`，避免频繁调用钉钉接口。

以上即为完整可复刻实现。
