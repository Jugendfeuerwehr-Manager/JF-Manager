# Frontend Architecture

## Directory Structure

```mermaid
flowchart TD
  root[frontend/src]
  root --> api[api<br/>HTTP client functions axios-based]
  root --> types[types<br/>TypeScript interfaces domain-specific files]
  root --> stores[stores<br/>Pinia state management Composition API]
  root --> components[components]
  components --> domain[domain folder]
  domain --> atoms[atoms<br/>Single-purpose stateless presentational components]
  domain --> molecules[molecules<br/>Composed multi-atom components]
  domain --> organisms[organisms<br/>Complex state-aware components using stores]
```

## Data Flow

```mermaid
flowchart LR
    API[api/*.ts\naxios client] -->|typed response| Store[stores/*.ts\nPinia]
    Store -->|reactive state| Organism[organisms/*.vue]
    Organism --> Molecule[molecules/*.vue]
    Molecule --> Atom[atoms/*.vue]
    Types[types/*.ts\ninterfaces] -.->|imports| API
    Types -.->|imports| Store
    Types -.->|imports| Organism
```

## Layers

### `api/` — HTTP Client

One file per domain (e.g. `api/orders.ts`). All functions use the shared `apiClient` instance from `api/index.ts`, which handles JWT auth and token refresh automatically.

```typescript
// api/orders.ts
import apiClient from './index'
import type { Order, PaginatedResponse } from '@/types/orders'

export const ordersApi = {
  list(params?: OrderListParams) {
    return apiClient.get<PaginatedResponse<Order>>('/orders/', { params })
  },
  get(id: number) {
    return apiClient.get<Order>(`/orders/${id}/`)
  }
}
```

**Never** use raw `fetch()` or `axios` directly in components or stores — always go through an `api/` function.

### `types/` — TypeScript Interfaces

Domain-specific files. Add new types to the relevant domain file:

| File | Contents |
|---|---|
| `types/orders.ts` | Order, OrderItem, OrderStatus, OrderCreate … |
| `types/members.ts` | Member, MemberCreate, Status, Group |
| `types/parents.ts` | Parent, ParentCreate |
| `types/events.ts` | Event, EventCreate, EventType |
| `types/common.ts` | PaginatedResponse, UserInfo, AppSettings, auth types |
| `types/api.ts` | ⚠️ Deprecated re-export shim — import from domain files instead |

### `stores/` — Pinia State (Composition API)

All business logic lives here. Components must **never** mutate store state directly — call store actions.

```typescript
// Pattern for every store
export const useOrdersStore = defineStore('orders', () => {
  const items = ref<Order[]>([])
  const loading = ref(false)

  async function fetchOrders(params?: OrderListParams) {
    loading.value = true
    try {
      const response = await ordersApi.list(params)
      items.value = response.data.results  // ← always extract .results
    } finally {
      loading.value = false
    }
  }

  return { items, loading, fetchOrders }
})
```

Key stores:

```mermaid
graph TD
    OrdersStore[orders.ts] --> OrderStatusStore[orderStatus.ts]
    MembersStore[members.ts]
    ParentsStore[parents.ts]
    InventoryStore[inventory.ts]
    AuthStore[auth.ts]
```

### `components/` — Atomic Design

```mermaid
graph TD
    Organism[Organism\nstate-aware, uses stores] --> Molecule
    Molecule[Molecule\ncomposed, receives props] --> Atom
    Atom[Atom\nsingle-purpose, no store access]
```

| Level | Examples | Store access? |
|---|---|---|
| Atom | `OrderStatusBadge`, `MemberAvatar` | ❌ Never |
| Molecule | `OrderCard`, `MemberListItem` | ❌ Never |
| Organism | `OrdersList`, `OrderDetailView` | ✅ Yes |

## Speed: Kept Answers, Preloading, Page Transitions

| What | Where | Rule |
|---|---|---|
| Kept list answers | `utils/responseCache.ts` (`cachedLoader`) | A list that was already open appears at once; the server is asked again in the background and only a different answer changes the page. |
| Asking ahead | `composables/useWarmup.ts` | Once the browser is idle: first page of members, parents and servicebook, then one after the other all members of the department, the exercises of the month, lists and orders. The parameters must match the first request of the page. Not with data saver on. |
| What probably follows | `next` of `cachedLoader` (`nextPage` for offset and limit) | After a page of a list is shown, the next one is asked for; the training calendar does the same with the neighbouring months. |
| Known data first | `knownMember` in `stores/members.ts`, `head` in `ServiceAttendanceView` | A detail page opens with what a list already knows. Missing fields show "…", never "–" or "no": unknown is not empty. |
| Only what is seen | `components/common/WhenVisible.vue`, lazy tabs | Parts further down and tabs ask for their data when they come into view. |
| Program files | `router/preload.ts` | Files of the modules in the navigation are loaded shortly after the start (not with data saver on). |
| Page transitions | `router/pageTransitions.ts`, `assets/transitions.css` | View Transitions API; no animation without browser support or with reduced motion. |
| Scroll position | `router/scroll.ts`, `router/returnPlace.ts` | New pages start at the top. "Back" returns to the earlier position, filters and page of the list, with the button of the browser as well as with back links of the app and after saving. Filters and tabs do not scroll. |

Use `cachedLoader` for lists and overviews in stores:

```typescript
const loadOrders = cachedLoader({
  name: 'orders',                                   // part of the key, with parameters and department
  request: (params?: OrderListParams) => ordersApi.list(params),
  apply: (data) => { orders.value = data.results },
  loading,                                          // true only while there is nothing to show
  error,
  message: 'Bestellungen konnten nicht geladen werden',
})
```

- **Not for forms**, and not for pages that several people edit at once (attendance, checklists). A late background answer would replace what somebody is typing.
- Every write request through `api/index.ts` empties the cache, so an own change never shows older data.
- Answers live in memory only, for at most 15 minutes. Never write them to `localStorage`, IndexedDB or the service worker: they contain data of minors.
- Asking ahead for all members leaves out notes, health data and the card number on purpose. They only travel with the member somebody opens.
- The router guard must not wait for a request on every page change; each one delays every click by a full round trip.

## Navigation: Areas and Pages

One list describes the navigation for the desktop bar, the phone menu, the bottom bar and the page hits of the search: `ALL_AREAS` in `composables/useModuleNavigation.ts`.

- A **new module** is a page (`NavItem`) in an existing area. A new area is only worth it for several pages of a topic of its own; keep areas at seven pages or fewer.
- Pages with closely related content share one entry through `tabs`; each of them shows `AreaTabs` below its header (Vorlagen, Stammdaten). No other tabs between pages: they hide what the navigation should show.
- `permission` hides entries the account may not open. It is no protection; route guard and backend check on their own.
- The longest matching address decides which entry is marked. Pages at an unrelated address are named in `also`.
- Numbers behind entries come from `useNavigationCounts`.
- **Desktop** (`ModuleNavigation`): one line per area, pages below the open one. The menu beside the bar (`useHoverFlyout`) is a shortcut for the mouse only; everything in it is also reachable by clicking.
- **Phones** (`MobileMenu`, `MobileBottomBar`): one level, no second step. `AreaLine` above the title names the area and opens the menu there.
- The module in the middle of the bottom bar is stored on the account (`quick_module`). Without a choice `useQuickModule` suggests one from the rights. Once the equipment module exists, it belongs there for the Gerätewart instead of the inventory.

## Page Frame

Every page inside the app shell uses the same frame, so lists, detail pages, forms and the settings line up and nothing jumps when navigating between them.

- **Width and outer padding** come only from `AppLayout` (`.layout-content`, token `--jf-page-max-width`). Pages never set their own `max-width`, `margin: 0 auto` or outer `padding`. Route meta `wide: true` lifts the width cap for boards and calendars (training calendar, groups, library); `fullWidth: true` is reserved for workspaces with their own chrome (planner, e-mail editors, stocktaking count screens).
- **`AppPage`** (`components/layout/AppPage.vue`) is the root element of a page and sets the vertical rhythm between header, toolbars and content blocks.
- **`OverviewHeader`** is the only page header: title, optional `subtitle`/`eyebrow`, slots `badge`, `meta`, `actions` and `leading` (avatar). Detail and form pages pass `back-to`/`back-label` instead of breadcrumbs or "Zurück" buttons. Show the header in loading and error states, too.
- **`PageBackLink`** is the same back link for pages with their own hero card (member profile).
- **`PageSection`** is the standard content card (title, description, actions, footer); `SettingsCategoryCard` builds on it.

```vue
<AppPage>
  <OverviewHeader :title="service.topic" :eyebrow="dateLine" :back-to="{ name: 'servicebook' }" back-label="Dienstbuch">
    <template #actions><Button label="Bearbeiten" /></template>
  </OverviewHeader>
  <PageSection title="Termin">…</PageSection>
</AppPage>
```

Settings sections render no header of their own: `SettingsLayout` shows the page header for the active section and the section navigation next to the content.

## Windows and Questions

There is one component for windows and one for questions. Both look like a normal window on a computer and adapt to the phone by themselves, so callers never check the screen width.

| Need | Use | On a phone |
|---|---|---|
| Yes/no question | `askConfirmation({ header, message, acceptLabel, danger })` from `utils/confirmation.ts` | Sheet at the bottom edge with large buttons |
| One or two inputs, a small choice | `<AppDialog kind="short">` | Sheet at the bottom edge |
| Form or longer content | `<AppDialog>` (`kind="form"`) | Fills the screen like a page, with a back arrow |

```typescript
const confirmed = await askConfirmation({
  header: 'Vorlage löschen?',
  message: 'Bereits erstellte Übungen bleiben unverändert.',
  acceptLabel: 'Löschen', // names the action, never just "OK"
  danger: true,           // red button, Enter does not trigger it
})
if (!confirmed) return
```

- `askConfirmation` also works in route guards: `onBeforeRouteLeave(() => !isDirty.value || askConfirmation(…))`. Existing `confirm.require` calls end up in the same dialog.
- `AppDialog` accepts every prop, event and slot of PrimeVue's `Dialog`. Set the width for the computer with `:style`; the phone ignores it.
- Side panels use `AppDrawer`, a `Drawer` that closes with "back" on a phone.
- On a phone "back" closes the topmost window instead of leaving the page (`composables/useBackToClose.ts`, `router/backToClose.ts`). A page opened directly as the first one of a tab has no earlier entry to intercept; there "back" leaves the app.
- The phone's keyboard covers the page without shrinking it. `utils/keyboardViewport.ts` therefore fits every window into the part that stays visible, so the field and the buttons sit above the keyboard. Windows made of `AppDialog`, `AppDrawer` or `PortalSheet` get this for free; an overlay with a frame of its own must be added to `WINDOWS` there and to the rules in `assets/styles.css`.
- A new kind of window with an input gets a test in `e2e/keyboard.phone.spec.ts`. The keyboard is simulated there (`e2e/keyboard.ts`), because the test browser has none.
- Buttons belong in the `#footer` slot, where a phone keeps them in reach. A form above them gets an `id`, the submit button `type="submit" form="…"`.
- A result that is shown only once, e.g. a new code, sets `:closable="false"`: then neither "back" nor Escape closes it.
- `theme/__tests__/singletons.spec.ts` fails for `window.confirm`, for a separate `ConfirmDialog` and for direct uses of `primevue/dialog`, `primevue/drawer` or `<dialog>`. The only exception is the global search, which has a frame of its own.
- Content that people work in for a longer time, e.g. a list with answers, is a page with its own route, not a window.
- A list of further actions on a phone is an `ActionSheet` (`components/common/`); on a computer use PrimeVue's `Menu` with the same entries.

### Example: plan and participants of an exercise

The plan (`training-planner`, on touch devices `training-mobile`) and the participants (`training-participation`) are two pages of the same exercise. `TrainingViewSwitch` sits in both headers and replaces the history entry, so "back" leaves the exercise instead of repeating every switch.

- `components/participation/answerRows.ts` turns members and staff into the same rows; `AnswerList` shows both. New kinds of answers belong there, not in a second list.
- `composables/useAnswerRecording.ts` records an answer and offers the correction. It says "Rückgängig" only where the server can restore the earlier state exactly.
- `stores/assignment.ts` saves the draft by itself, one request after the other, because each needs the revision of the one before. After a conflict it stops until the person has chosen a version.
- Each topic of the settings is a `SettingsSection`: an open card on a computer, a row with its current value on a phone.

## Pagination Pattern

All `api/*.ts` list methods return `PaginatedResponse<T>`. Always extract `.results`:

```typescript
// ✅ Correct
items.value = response.data.results

// ❌ Wrong — sets items to { count, next, previous, results }
items.value = response.data
```

## Component Props/Emits Template

```vue
<script setup lang="ts">
interface Props {
  itemId?: number
}
const props = defineProps<Props>()

const emit = defineEmits<{
  success: [id: number]
  error: [error: unknown]
}>()
</script>
```

## How to Add a New Feature

```mermaid
flowchart TD
    A[Define interfaces in types/domain.ts] --> B[Add API functions in api/domain.ts]
    B --> C[Create store in stores/domain.ts]
    C --> D[Create atoms for display primitives]
    D --> E[Compose molecules from atoms]
    E --> F[Build organism that connects to store]
```

## Related Docs

- [Backend Structure](backend-structure.md)
- [Vue.js Integration](vue-integration.md)
- [API Reference](../api/reference.md)
- [Members, Lists, Group Editor, Excel Export](../domains/members-lists-groups-exports.md)
- [Settings, LDAP, SSO](../domains/settings-ldap-sso.md)
