# Chat session vận hành trọn hub AGENTWORK

## Ý tưởng

Chat Console không chỉ là log. Ở mode **full_system** nó là **bảng điều khiển**:

1. **Slash commands** → hành động hub xác định (plan, flow, crew, room, lib…)
2. **Auto-reply + Grok CLI** → suy luận với context đầy đủ (COMPLIANCE, character, crew, libraries, flows, KNOWLEDGE room)
3. **Folder + project room** → multi-session Claude/Codex/Grok cùng workspace

## Bật full hub (1 session)

1. Mở http://127.0.0.1:8080/?tab=chat  
2. Chọn session (hoặc **+ New** với **Folder** = project thật, role `lead-orchestrator`)  
3. Bấm **⚡ Full hub** (hoặc gửi `/activate` / `/bootstrap`)  
4. Giữ **user** + **Auto-reply**  

Pill meta hiện `FULL HUB`.

## Lệnh nhanh

| Lệnh | Việc |
|------|------|
| `/help` | Danh sách lệnh |
| `/status` | Health hub + session |
| `/bootstrap` | Preflight MAF + full_system |
| `/ops on\|off` | Bật/tắt mode |
| `/plan <goal>` | Tạo workflow plan x16 → `E:\agents\workflows\` |
| `/crew` | Liệt kê crew profile |
| `/room` | Room + KNOWLEDGE excerpt |
| `/lib` | Libraries (gồm ai-agent-book-en) |
| `/flow list` | Templates |
| `/flow run tpl-book-ch10-multiagent` | Playground dry-run |
| `/sync-cli` | Grok TUI → Chat list |

## Chat tự nhiên (không `/`)

Grok nhận prompt gồm:

- Mode FULL_SYSTEM  
- Character card  
- Crew x16 profile  
- COMPLIANCE excerpt  
- Libraries + flow templates  
- Project room KNOWLEDGE  

→ Trả lời như lead-orchestrator điều phối hub.

## Multi-agent “trọn bộ” thực tế

| Bước | Ai làm |
|------|--------|
| Điều phối / plan | Chat full hub (`/plan`, Grok) |
| Flow graph | Tab **Flow** (template book Ch.10 / audit x16) |
| Red/blue/purple thật | Mở Claude/Codex/Grok CLI **cùng folder** + character card |
| Shared knowledge | Project room + Share error/lesson/knowledge |
| Observability | Timeline + Obs + tokens |
| Sách multi-agent | Lib `ai-agent-book-en` |

Chat **không thay** 16 process CLI song song; chat **điều phối + kích hoạt + ghi nhận** toàn hub.

## API

- `POST /api/chat/sessions/{id}/activate?profile=claude_supergrok_heavy`  
- `POST /api/chat/sessions/{id}/messages` với `auto_reply=true` (slash hoặc Grok)

## Session demo

Sau bootstrap gần nhất có thể tạo `Full hub operator` trên `E:\` — bấm Sync CLI / list sessions để tìm.
