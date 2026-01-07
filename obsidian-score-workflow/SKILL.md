---
name: obsidian-score-workflow
description: Maintain Obsidian vault workflows and best practices for the Score project. Use when the user mentions Obsidian, vault, Score notes, specstory summary, 笔记整理, 工作流, or asks to update/organize the Score vault.
allowed-tools: shell_command
---

# Obsidian Score Workflow

This skill maintains the Score project's Obsidian workflow and best practices.

## Scope and boundaries
- Vault root: `$HOME/source/obsidian/obsidian-kickstart-vault/`
- Project notes: `Projects/Score/`
- Only read/write inside the vault. Do not modify repository code, `docs/`, or scripts unless the user explicitly asks.
- Do not use network access. Work from local files or user-provided content.

## Quick start
When the user asks to整理/维护/更新 Obsidian 内容 for Score:
1. Open the project index: `Projects/Score/Score.md`.
2. Update or create notes only under `Projects/Score/`.
3. Keep navigation and Base views in sync.

## Core workflow
1. **Classify the request**
   - Capture/triage → `Score - Inbox.md`
   - Decision/choice → `Score - Decision Log.md`
   - Uncertainty/TODO → `Score - Open Questions.md`
   - Requirement/behavior change → `Score - Change Log.md`
   - Source extraction → `Score - Research Pipeline.md`
   - Artifact index → `Score - Artifacts Index.md`

2. **Update Specstory summaries** (if the request mentions sessions/specstory)
   - Update `Score - Specstory Summary.md`.
   - Keep 15–25 key excerpts; tag each with `#topic/...`.
   - Update topic notes:
     - `Score - Specstory Mapping.md`
     - `Score - Specstory Risk Service.md`
     - `Score - Specstory Build & Release.md`
     - `Score - Specstory Process & Docs.md`

3. **Maintain best practices**
   - Keep vault separate from repo (no code edits).
   - Prefer clean, stable filenames (ASCII unless required).
   - Ensure frontmatter fields exist: `project`, `status`, `stage`, `keywords`.
   - Use `#topic/...` tags for cross-cutting themes.
   - Add decisions and open questions immediately to prevent drift.

4. **Update index + Base view**
   - Ensure `Score.md` links to all new notes.
   - Update `Score.base` when new fields or views are introduced.

5. **Specstory sync (when needed)**
   - If updates require refreshing `.specstory`, run:
     - `specstory sync --no-cloud-sync`

## Templates

### New note frontmatter
```yaml
---
project: score
status: active
stage: 
keywords:
  - 
---
```

### Decision log entry
```
- 日期：
- 决策：
- 原因：
- 影响范围：
- 关联文档/代码：
```

### Change log entry
```
- 日期：
- 变更内容：
- 原因/背景：
- 影响范围：
- 关联文档/代码：
```

## Examples (user prompts that should trigger this skill)
- "整理一下 Score 的 Obsidian 笔记"
- "更新 Specstory summary 并按主题拆分"
- "把 Obsidian 工作流写成索引"
- "给 Score vault 加一个检索 Base"

## Validation checklist
- [ ] All edits stay within `Projects/Score/`
- [ ] Index links updated in `Score.md`
- [ ] Base view updated if new fields added
- [ ] Specstory excerpts tagged with `#topic/...`
