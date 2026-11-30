# EduPredict Design System

## Visual Identity
- **Theme Support:** Dark (default `:root`) and Light (`[data-theme="light"]`), persisted in SQLite `app_settings` and `localStorage`.
- **Color Tokens (`desktop/src/styles/tokens.css`):**
  - `--background`: `#0B1120` (dark) / `#F5F7FB` (light)
  - `--sidebar`: `#101A2D` (dark) / `#FFFFFF` (light)
  - `--surface`: `#17243A` (dark) / `#FFFFFF` (light)
  - `--surface-elevated`: `#1E2D45` (dark) / `#F1F5F9` (light)
  - `--primary`: `#3B82F6` (dark) / `#2563EB` (light)
  - `--accent`: `#14B8A6` (dark) / `#0F766E` (light)
  - `--success`: `#22C55E` / `#16A34A`
  - `--warning`: `#F59E0B` / `#D97706`
  - `--danger`: `#EF4444` / `#DC2626`
  - `--text-primary`: `#F8FAFC` / `#0F172A`
  - `--text-secondary`: `#94A3B8` / `#64748B`
  - `--border`: `#263449` / `#E2E8F0`
- **Typography:** Local system-safe Inter / `"Segoe UI"`, `14px` base body, crisp tabular numerals (`tabular-nums`) for metrics and tables.
- **Icons:** Local bundled `lucide-react` SVG icons (no external icon CDNs).

## Layout & Spacing
- Sidebar width: `250px` (`var(--sidebar-width)`), collapsible on narrow viewports.
- Topbar height: `68px` (`var(--topbar-height)`), containing active page breadcrumb/title, quick search/status indicator, theme switcher, and notification bell with live unread badge.
- Consistent card radius (`12px–16px`), `1px solid var(--border)` borders, generous `20px–24px` card padding, restrained transitions (`150ms–200ms`).

## Reusable Component Inventory (`desktop/src/components/ui/`)
- `Card`, `StatCard`, `ChartCard`
- `Button` (`primary`, `secondary`, `ghost`, `danger`)
- `Badge` (`low`, `medium`, `high`, `info`, `neutral`)
- `Input`, `Select`, `Textarea`, `FormField`
- `Modal` (accessible dialog with Escape/close button and confirmation support)
- `DataTable` (sortable headers, search, pagination, empty state)
- `Skeleton` (loading placeholders)
- `Alert` / `EmptyState` / `Toast`

## Risk & Decision-Support Disclaimers
Every prediction and recommendation view must present clear text labels (`Low`, `Medium`, `High` — never color alone) and a visible notice that EduPredict outputs are statistical estimates for educator decision support, not automated academic verdicts.
