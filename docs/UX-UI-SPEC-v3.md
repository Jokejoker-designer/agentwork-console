# Agentwork Console v3 — Đặc tả bố cục UX / UI chi tiết

> Tài liệu mô tả **đúng** layout, design system và từng màn hình của bản Console v3 đã build (React + Tailwind dark ops UI).  
> Mục đích: handoff design, design review, hoặc làm blueprint để refine / redesign.

| Meta | Giá trị |
|------|---------|
| Sản phẩm | Agentwork Console |
| Version UI | v3.0.0 |
| Kiểu giao diện | Local-first multi-agent **ops console** (dark) |
| Shell | Left rail + top bar + main content |
| Viewport mục tiêu | Desktop ≥1280px · Laptop · Mobile ~390px |
| Ngôn ngữ UI | English (labels) · copy có thể localize VI sau |

---

## 1. Tóm tắt trải nghiệm (UX concept)

### 1.1 Persona & job-to-be-done

| Persona | Mục tiêu trên console |
|---------|------------------------|
| **Operator / Lead** | Theo dõi crew x16, kích full hub, plan workflow, approve HITL |
| **Host agent user** | Chat điều phối, slash commands, sync CLI sessions |
| **Auditor** | Timeline, tokens, observability, compliance hard stops |

### 1.2 Mental model

```
┌──────────────────────────────────────────────────────────┐
│  Agentwork = bảng điều khiển vận hành (không phải IDE)   │
│                                                          │
│  Rail = điều hướng module                                │
│  TopBar = ngữ cảnh hub + KPI sống                        │
│  Main = workspace chuyên biệt theo tab                   │
│  Toast = phản hồi hành động ngắn                         │
└──────────────────────────────────────────────────────────┘
```

- **Một hub root** (`PathConfig`) hiển thị mọi nơi (TopBar, Workspace, Settings, Chat folder).
- **Tab = module**, không phải multi-window. Chuyển tab không reload full app.
- **HITL** luôn lộ diện (badge TopBar + chấm Timeline trên rail + nút Approve/Reject).
- **Hard stops** (no auto-merge, no production destructive test) hiện cố định trên Home.

### 1.3 Thông điệp visual

| Thuộc tính | Quyết định |
|------------|------------|
| Tone | Dark industrial / ops — không pastel, không “AI purple gradient” |
| Hierarchy | Surface layers: `bg` → `surface` → `elevated` / `panel` |
| Accent | Xanh cold `#6b9eff` cho link/status, không dùng làm nền lớn |
| Team color | Red / Blue / Purple / Recon — chỉ cho badge crew |
| Typography | System UI (Segoe / SF) + mono cho path, id, terminal |
| Motion | 150ms color transition; không animation nặng |

---

## 2. Design tokens (Design System)

Nguồn: `src/styles.css` — CSS variables trong `@theme`.

### 2.1 Màu nền & chữ

| Token | Hex | Vai trò |
|-------|-----|---------|
| `--color-bg` | `#0a0a0c` | Nền app (body) |
| `--color-rail` | `#0e0e12` | Nền left rail |
| `--color-surface` | `#121216` | Card / header / panel chính |
| `--color-panel` | `#16161c` | Lớp panel trong card |
| `--color-elevated` | `#1a1a20` | Hover / active / bubble user |
| `--color-fg` | `#e8e8ed` | Chữ chính |
| `--color-muted` | `#8b8b98` | Chữ phụ |
| `--color-subtle` | `#5c5c6a` | Label uppercase / meta |
| `--color-border` | `#26262f` | Viền mặc định |
| `--color-border-strong` | `#34343f` | Viền active / stronger |

### 2.2 Semantic & team

| Token | Hex | Dùng cho |
|-------|-----|----------|
| `--color-primary` | `#d4d6dc` | Button primary (light-on-dark) |
| `--color-primary-fg` | `#0a0a0c` | Chữ trên primary |
| `--color-accent` | `#6b9eff` | Focus ring, accent badge, live status |
| `--color-success` | `#3dba7a` | Online, ok, approve |
| `--color-warn` | `#d4a017` | HITL pending, warn |
| `--color-danger` | `#e25555` | Error, hard-stop bullets, reject |
| `--color-red-team` | `#c45c5c` | Crew red |
| `--color-blue-team` | `#5c8bc4` | Crew blue |
| `--color-purple-team` | `#8b6bb8` | Crew purple |
| `--color-recon` | `#6a9b7a` | Crew recon |
| `--color-hitl` | `#c4a35c` | (token sẵn; HITL UI dùng warn) |

### 2.3 Radius & type

| Token | Giá trị |
|-------|---------|
| `--radius-xs` | 4px |
| `--radius-sm` | 8px — button, nav item, input |
| `--radius-md` | 12px — message bubble, agent card |
| `--radius-lg` | 16px — section card |
| `--radius-xl` | 20px |
| `--font-sans` | Segoe UI, system-ui, -apple-system, sans-serif |
| `--font-mono` | ui-monospace, SF Mono, Menlo, Consolas |

### 2.4 Spacing pattern (thực tế trong UI)

| Vùng | Padding / gap |
|------|----------------|
| Main content | `p-3` mobile · `p-4` md+ |
| Card section | `p-4` / `p-5` |
| Rail nav item | `px-2.5 py-2.5` |
| TopBar title row | `px-4 py-3` |
| Grid gaps | `gap-3` (12px) chuẩn giữa cards |
| Stack vertical | `space-y-3` / `space-y-4` |

### 2.5 Scrollbar

- Width/height 8px, track transparent, thumb `border-strong`, pill radius.

---

## 3. Shell layout (khung ứng dụng)

### 3.1 Cấu trúc tổng

```
┌──────────┬────────────────────────────────────────────┐
│          │  TOP BAR                                   │
│          │  title · hub path · conn · HITL · Poll     │
│   RAIL   │────────────────────────────────────────────│
│  72 /    │  KPI STRIP (6 cells)                       │
│  220px   │  Crew · Live · Sessions · Events · Tokens  │
│          │────────────────────────────────────────────│
│  logo    │                                            │
│  nav×14  │  MAIN (scroll Y, overflow-x hidden)        │
│  footer  │  view theo tab · ErrorBoundary per tab     │
│          │                                            │
└──────────┴────────────────────────────────────────────┘
         Toast: bottom-right (sonner dark)
```

### 3.2 Grid shell

| Breakpoint | Grid columns | Rail behavior |
|------------|--------------|---------------|
| `< 1024px` | `72px 1fr` | Icon-only · `title` tooltip |
| `≥ 1024px` | `220px 1fr` | Icon + label · brand text · footer note |

CSS class: `.shell-grid` — `height: 100dvh`.

### 3.3 Chiều cao & overflow

| Vùng | Behavior |
|------|----------|
| `body` | `overflow: hidden` — app full viewport |
| Rail nav | `overflow-y-auto` nếu nhiều item |
| Main | `flex-1 min-h-0 overflow-y-auto overflow-x-hidden` |
| Chat pane | `h-[calc(100dvh-180px)] min-h-[420px]` |

### 3.4 Loading gate

Trước hydrate client:

- Full-screen `bg`, text muted: **“Loading Agentwork Console…”**
- Tránh flash SSR / mismatch store.

---

## 4. Left Rail (navigation)

### 4.1 Cấu trúc dọc

```
┌─────────────────────┐
│ [logo] Agentwork    │  brand header (border-b)
│        Console v3   │  label ẩn < lg
├─────────────────────┤
│ ● Home              │
│ ● Design            │
│ ● Flow              │
│ ● Agents            │
│ ● Chat              │  nav (flex-1, scroll)
│ ● Projects          │
│ ● Library           │
│ ● Timeline  [•HITL] │  chấm warn nếu hitlQueue > 0
│ ● Graph             │
│ ● Tokens            │
│ ● Obs               │
│ ● Workspace         │
│ ● Stack             │
│ ● Settings          │
├─────────────────────┤
│ MAF + TrustLayer x16│  footer (lg only)
│ local-first · …     │
└─────────────────────┘
```

### 4.2 Nav items (thứ tự cố định)

| # | TabId | Label | Icon (Lucide) | Title TopBar |
|---|-------|-------|---------------|--------------|
| 1 | `home` | Home | Home | Ops Home |
| 2 | `design` | Design | Palette | Open Design |
| 3 | `flow` | Flow | GitBranch | Flow Playground |
| 4 | `agents` | Agents | Cpu | Agents & Host Processes |
| 5 | `chat` | Chat | MessageSquare | Chat / Room Ops |
| 6 | `projects` | Projects | FolderKanban | Project Rooms |
| 7 | `library` | Library | Library | Library |
| 8 | `timeline` | Timeline | Activity | Timeline |
| 9 | `graph` | Graph | Network | Knowledge Graph |
| 10 | `tokens` | Tokens | Coins | Token Ledger |
| 11 | `obs` | Obs | Eye | Observability |
| 12 | `workspace` | Workspace | Terminal | Workspace |
| 13 | `stack` | Stack | Layers | Stack Map |
| 14 | `settings` | Settings | Settings | Settings |

### 4.3 State styles (nav button)

| State | Style |
|-------|--------|
| Default | `text-muted` |
| Hover | `bg-elevated/60` · `text-fg` |
| Active | `bg-elevated` · `text-fg` |
| HITL dot (Timeline) | `h-1.5 w-1.5` circle `warn` · absolute mobile · `ml-auto` desktop |

### 4.4 Brand block

- Logo box: `36×36`, radius-sm, border-strong, elevated bg, icon Boxes 16px.
- Title: 14px semibold “Agentwork”.
- Subtitle: 11px muted “Console v3”.

---

## 5. Top Bar

### 5.1 Hàng 1 — Context

| Trái | Phải |
|------|------|
| H1: title theo tab (16–18px semibold) | Badge **conn** (`online` success / else danger) + Wifi icon |
| Sub: `Hub` + path mono truncated | Badge **HITL n** (warn) nếu queue > 0 |
| | Button secondary **Poll** + icon RefreshCw |

### 5.2 Hàng 2 — KPI strip

Grid: `2 cols` → `3 sm` → `6 lg`. Cells ngăn bằng 1px border (gap-px technique).

| KPI key | Nguồn | Format |
|---------|-------|--------|
| Crew | active crew / 16 | `12/16` |
| Live | processes running | number |
| Sessions | chat sessions count | number |
| Events | timeline events count | number |
| Tokens | sum input+output ledger | locale string |
| Free | static | `local` |

Mỗi cell:

- Label: 10px uppercase tracking-wider subtle  
- Value: 14px medium tabular-nums

---

## 6. Components dùng chung

### 6.1 Button

| Variant | Visual | Use |
|---------|--------|-----|
| `default` | bg primary light, text dark | CTA chính |
| `secondary` | elevated + border | Secondary action |
| `ghost` | text muted, hover elevated | Tertiary |
| `danger` | red tint + border | Reject |
| `success` | green tint + border | Approve |

| Size | Height | Notes |
|------|--------|-------|
| `sm` | 32px | filter chips, compact |
| `default` | 36px | chuẩn |
| `lg` | 40px | hiếm |
| `icon` | 36×36 | + session, icon only |

Focus: ring accent 40% opacity.

### 6.2 Badge

Pill, border, 11px medium.

| Tone | Ý nghĩa |
|------|---------|
| neutral | default / offline |
| success | online, ok, FULL HUB |
| warn | pending HITL |
| danger | error / blocked |
| accent | version, FULL chip |
| red / blue / purple / recon | team crew |

### 6.3 Card (pattern, không component riêng)

```
rounded-lg border border-border bg-surface p-4|p-5
```

Nested row:

```
rounded-sm border bg-panel px-3 py-2
```

### 6.4 Form controls

- Input height 40px, radius-sm, border, bg-bg, text-sm / mono cho path.
- Checkbox + label muted 14px.
- Range slider full width cho team weights.

### 6.5 Toast

- Sonner dark, bottom-right.
- Style: elevated bg, border, fg text.
- Dùng cho “Settings saved…”.

### 6.6 Error boundary (per tab)

Card danger-bordered:

- Title: “{Tab} failed to render”
- Mono error message
- Button **Retry** (secondary)

---

## 7. Wireframe từng màn hình

### 7.1 Home — Ops Home

**Mục đích:** landing điều khiển — CTA, hard stops, fleet, recent events, crew summary.

```
┌────────────────────────────────┬──────────────────┐
│ HERO (2/3)                     │ HARD STOPS (1/3) │
│ eyebrow · H2 · mô tả           │ bullet list      │
│ [Activate full hub] [Plan]     │ [Review HITL n]  │
│ [Open Flow] [Chat]             │                  │
└────────────────────────────────┴──────────────────┘
┌──────────────┬──────────────────┬─────────────────┐
│ Fleet snap   │ Recent events    │ Crew by team    │
│ process rows │ 6 event lines    │ counts / team   │
└──────────────┴──────────────────┴─────────────────┘
┌───────────────────────────────────────────────────┐
│ Project rooms summary (cards)                     │
└───────────────────────────────────────────────────┘
```

**Layout grid:**

1. Section: `md:grid-cols-3` — hero `col-span-2` + hard stops.
2. Section: `lg:grid-cols-3` — fleet · events · crew.
3. Projects row optional.

**CTA chính:**

| Button | Action |
|--------|--------|
| Activate full hub | `activateFullHub` + go Chat |
| Build workflow plan | `buildPlan(...)` + go Timeline |
| Open Flow | setTab flow |
| Chat | setTab chat |
| Review HITL | setTab timeline (conditional) |

---

### 7.2 Design — Open Design

**Mục đích:** showcase visual system (roles, tokens, component notes) cho design crew.

- Cards mô tả 14-role UI crew concepts, color swatches, spacing notes.
- Layout: stack / grid cards surface, text hierarchy demo.

---

### 7.3 Flow — Flow Playground

```
┌─────────────┬────────────────────────────────────┐
│ TEMPLATES   │  CANVAS / NODE LIST                │
│ list flows  │  nodes của flow active             │
│ active ·    │  [Dry-run] → output panel          │
└─────────────┴────────────────────────────────────┘
```

- Left: template cards (`Simple agent loop`, `x16 audit pipeline`…).
- Right: sequential/concurrent node steps + dry-run result (mono pre).
- CTA: Dry-run emits timeline event.

---

### 7.4 Agents — Agents & Host Processes

```
┌────────────────────────────────────┬──────────────┐
│ [all][gov][recon][red][blue]…      │ DETAIL PANEL │
│ ┌──────┐ ┌──────┐ ┌──────┐         │ 320px        │
│ │ card │ │ card │ │ card │  grid   │ name, role,  │
│ └──────┘ └──────┘ └──────┘  2–3col │ authority,   │
│ Host processes table/list          │ status, slot │
└────────────────────────────────────┴──────────────┘
```

**Agent card content:**

- Name + mono id  
- Team badge (colored)  
- Role line-clamp-2  
- Status badge + slot number  

**Filters:** all | governance | recon | red | blue | purple | host.

**Detail panel (right, 320px):** selected character full fields + process linkage.

---

### 7.5 Chat — Chat / Room Ops  ⭐ core ops surface

```
┌──────────────┬────────────────────────────────────┐
│ SESSIONS     │  SESSION HEADER                    │
│ [+]          │  title · folder mono · [Full hub]  │
│ · Full hub…  │────────────────────────────────────│
│ · Recon…     │  MESSAGES (scroll)                 │
│              │  user bubble right elevated        │
│              │  assistant bubble panel left       │
│              │  system dashed border              │
│              │────────────────────────────────────│
│              │  [input ……………………] [Send]         │
│              │  placeholder: Message or slash…    │
└──────────────┴────────────────────────────────────┘
```

| Region | Spec |
|--------|------|
| Outer grid | `lg:grid-cols-[240px_1fr]` · height `calc(100dvh - 180px)` |
| Session row | title + FULL badge + character id |
| Message user | `ml-auto`, elevated + border, max-w 920 |
| Message assistant | panel bg, role · agent label 10px uppercase |
| Message system | dashed border, muted |
| Composer | form border-t, input + Send primary |

**Slash commands (UX copy):** `/help` `/status` `/bootstrap` `/plan` `/crew` `/room` `/lib` `/flow` `/sync-cli` `/activate`.

---

### 7.6 Projects — Project Rooms

- Card list: name, status badge, tasks count, knowledge excerpt.
- Status: active / idle / blocked tones.
- Single column → multi card grid trên desktop.

---

### 7.7 Library

- Filter/list artifacts by system (ai-agent-book-en, maf-standards, trustlayer-x16).
- Row: kind badge · name · size meta.
- Compact list UI, surface cards.

---

### 7.8 Timeline

```
        ┌─────────────────────────────────────┐
  ●──── │ Event title              [status]   │
  │     │ agent · kind · timestamp            │
  │     │ detail…                             │
  │     │ [Approve] [Reject]   ← if hitl+pend │
  ●──── │ next event…                         │
        └─────────────────────────────────────┘
```

- Max width `max-w-3xl` centered.
- Vertical connector line giữa dots.
- Dot color = status (ok/pending/error/running).
- HITL actions: success Approve · danger Reject.

---

### 7.9 Graph — Knowledge Graph

```
┌─────────────────────────────────────────────┐
│ Header: title + team legend (color dots)    │
├─────────────────────────────────────────────┤
│ SVG 720×480 (min-w 640, h min 60vh/480)     │
│   HUB center circle                         │
│   crew nodes ring + dashed session links    │
│   event nodes bottom                        │
├─────────────────────────────────────────────┤
│ Stats: Crew nodes | Sessions | Events       │
└─────────────────────────────────────────────┘
```

- Team fills: governance blue, recon green, red/blue/purple, host gray.
- Overflow-x auto cho SVG trên mobile.

---

### 7.10 Tokens — Token Ledger

- Summary chips: total in/out/cost.
- Table or stacked rows: agent, model, input, output, cost, ts.
- CTA **Add entry** → append demo token row.
- Optional chart (recharts) nếu có series — giữ minimal table-first.

---

### 7.11 Obs — Observability

- Trace list cards: id, agent, duration, status.
- Toggle/local ledger note theo `obsLocalDefault`.
- Dense mono meta allowed.

---

### 7.12 Workspace

```
┌──────────────────────────┬──────────────────────────┐
│ Files under hub          │ Allowlisted terminal     │
│ · dir/file tree rows     │ log lines mono           │
│ · size meta              │ $ command → stdout       │
│ Preview pre max-h-64     │ [cmd input] [Run]        │
└──────────────────────────┴──────────────────────────┘
```

- Grid `lg:grid-cols-2`.
- File select → preview content (known paths).
- Terminal: allowlist only (`status`, `crew`, `health`, `ls`…); reject hiện message đỏ/muted.

---

### 7.13 Stack — Stack Map

- Layered architecture diagram (cards vertical): UI · store · hub FS · host agents.
- Text + mono paths, không cần canvas.

---

### 7.14 Settings

```
┌────────────────────────────────────┐
│ PathConfig — Hub root input        │
├────────────────────────────────────┤
│ Connection — pollMs, default agent │
│ checkboxes: flow dry · obs local   │
├────────────────────────────────────┤
│ Team weights — 4× range sliders    │
├────────────────────────────────────┤
│ [Save settings] → toast            │
└────────────────────────────────────┘
```

- `max-w-2xl` centered form.
- Persist localStorage (settings + last tab).

---

## 8. Responsive behavior

| Breakpoint | Hành vi |
|------------|---------|
| **< 640px** | KPI 2 cột; hero stack 1 cột; chat sessions full-width trên messages; rail icon-only 72px; main `p-3` |
| **640–1023** | KPI 3 cột; partial 2-col grids; rail vẫn icon-only |
| **≥ 1024** | Rail 220px + labels; KPI 6 cột; chat sidebar 240px; agents detail 320px |

**Mobile rules:**

- Không horizontal page scroll (`overflow-x-hidden` main).
- Touch targets nav/button ≥ 36px height.
- Graph SVG scroll ngang trong container, không phá layout page.
- Chat height clamp `min-h-[420px]` khi viewport thấp.

---

## 9. Interaction & feedback

| Hành động | Feedback |
|-----------|----------|
| Đổi tab | Main swap + ErrorBoundary remount `key=tab` · TopBar title/KPI update |
| Poll | `tick()` refresh `lastPoll` · conn online |
| Chat send | user bubble + assistant reply sync · scroll to end |
| HITL approve/reject | event status change · badge queue giảm |
| Terminal deny | stdout explain allowlist · exit 400 |
| Settings save | toast success |
| Activate full hub | system message + FULL badge + timeline event |

**Empty / edge:**

- No session: Chat vẫn render “—” header; create session bằng +.
- No HITL: ẩn badge & Review button.
- Tab crash: ErrorBoundary card + Retry.

---

## 10. Content & microcopy guidelines

| Loại | Quy tắc |
|------|---------|
| Titles | Short ops nouns: “Ops Home”, “Token Ledger” |
| Paths | Always mono, truncate với title tooltip nếu cần |
| Status | lowercase badge: `ok`, `pending`, `running`, `error` |
| Hard stops | bullet danger/warn; wording cố định governance |
| Slash help | monospace-friendly list, verbs ngắn |
| Voice agent | Lead-orchestrator: điều phối, không “chatbot cute” |

---

## 11. Accessibility (mức hiện tại + mục tiêu)

**Đã có:**

- Semantic `aside` / `nav` / `main` / `header`
- Button `type="button"` / form submit
- Focus ring accent
- Title tooltips trên rail icon mode

**Nên bổ sung (roadmap UI):**

- `aria-current="page"` cho nav active
- `aria-live` cho KPI / HITL badge
- Keyboard: `Cmd/Ctrl+1…` jump tabs (optional)
- Contrast re-check muted on bg (WCAG AA cho body text)

---

## 12. ASCII full-page mock (Desktop ≥1280)

```
┌──────┬────────────────────────────────────────────────────────────┐
│ ▣ AW │ Ops Home                              [online] [HITL 1] [Poll]
│ v3   │ Hub ~/agentwork-hub                                        │
│      │────────────────────────────────────────────────────────────│
│ Home │ Crew 12/16 │ Live 3 │ Sessions 2 │ Events 8 │ Tokens 42k │ Free
│ Des. │────────────────────────────────────────────────────────────│
│ Flow │ ┌───────────────────────────────┐ ┌──────────────────────┐ │
│ Agen │ │ Multi-agent ops workspace     │ │ Hard stops           │ │
│ Chat │ │ Local control plane…          │ │ • no auto-merge      │ │
│ Proj │ │ [Activate] [Plan] [Flow][Chat]│ │ • no prod destr.     │ │
│ Lib  │ └───────────────────────────────┘ │ [Review 1 HITL]      │ │
│ Time │ ┌──────────┐ ┌──────────┐ ┌──────┴───────────────────────┤ │
│ Graph│ │ Fleet    │ │ Events   │ │ Crew teams                   │ │
│ Tok  │ └──────────┘ └──────────┘ └──────────────────────────────┘ │
│ Obs  │                                                            │
│ Work │                                                            │
│ Stk  │                                                            │
│ Set  │                                                            │
│──────│                                                            │
│ MAF  │                                                            │
└──────┴────────────────────────────────────────────────────────────┘
```

---

## 13. File map (implementation ↔ UI)

| UI region | Source file |
|-----------|-------------|
| Tokens / shell grid | `src/styles.css` |
| Shell / view switch | `src/components/layout/Shell.tsx` |
| Rail | `src/components/layout/Rail.tsx` |
| TopBar + KPI | `src/components/layout/TopBar.tsx` |
| Button / Badge | `src/components/ui/button.tsx`, `badge.tsx` |
| Home…Settings | `src/components/views/*View.tsx` |
| State | `src/lib/console/store.ts` |
| Seed demo data | `src/lib/console/seed.ts` |

---

## 14. Checklist review UX/UI

- [x] Dark ops cohesive (no rainbow gradients)
- [x] Rail collapse icon mode < lg
- [x] KPI strip global
- [x] HITL visible ở ≥2 chỗ (TopBar + Timeline rail)
- [x] Chat split sessions / thread / composer
- [x] Team color system cho Agents + Graph
- [x] Terminal allowlist messaging
- [x] Settings PathConfig không hardcode drive letter
- [x] Error boundary per tab
- [ ] i18n VI labels (chưa)
- [ ] aria-current / live regions (chưa đủ)
- [ ] Empty-state illustrations (chưa — text only)

---

## 15. Gợi ý mở rộng layout (v4 — không có trong build hiện tại)

Khi làm Conversation Bridge / Work Cards (kế hoạch nâng cấp):

1. **Home:** thêm hàng *Live Work Cards* (session CLI đang chạy).
2. **Chat:** tab phụ “Live CLI” cạnh Sessions — transcript ingest.
3. **Timeline:** event có field `content_human` (tiếng Việt) hiển thị primary, raw collapsible.
4. **TopBar:** badge “Bridge live” khi watcher connected.
5. **Rail:** optional group separators (Ops / Knowledge / System) nếu nav > 14.

---

*Hết đặc tả. Tài liệu phản ánh UI Agentwork Console v3 đã ship trong preview.*