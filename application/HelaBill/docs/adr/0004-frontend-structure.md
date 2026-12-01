# ADR 0004 — Frontend structure and implementation choices

Date: 2026-11-29 · Status: accepted (initial build)

## Context

Blueprint §8 and §10 define the frontend stack (React 19, TypeScript, Vite, Tailwind v4 tokens,
TanStack Query, React Hook Form + Zod, Recharts, react-i18next, supabase-js for auth only) and
the screen list. Several details were left to implementation.

## Decisions

1. **npm instead of pnpm.** pnpm is not installed on the development machine; npm ships with Node.
   The scripts are `npm run dev | build | test | lint | typecheck | format | gen:api`.
2. **Auth adapter.** `features/auth/adapter.ts` picks Supabase Auth when `VITE_SUPABASE_URL` and
   `VITE_SUPABASE_PUBLISHABLE_KEY` are set. Otherwise it uses the backend's development-only
   `/api/v1/dev-auth/*` endpoints, and the UI shows a "Development mode — local auth" badge.
   supabase-js is imported dynamically, so local builds never download it.
3. **Money stays a string.** Every API decimal is formatted with string/BigInt arithmetic
   (`lib/format.ts`). ESLint bans `.toFixed()`. Charts convert units to numbers only for bar
   geometry (`lib/chartData.ts`), and every chart has a text/table alternative. One display-only
   exception: the bill-detail "difference" (printed − calculated) is an exact BigInt-cents
   subtraction, because `GET /bills/{id}` does not return it. The UI prefers a server-provided
   `difference` if the backend adds one.
4. **Hand-written API types** (`src/api/types.ts`) mirror docs/api-contract.md. `npm run gen:api`
   can generate types from the live OpenAPI spec once the backend is running.
5. **i18n.** English is bundled. Sinhala and Tamil load on demand (`setLanguage()`), which keeps the
   first-load bundle smaller. The si/ta files are machine-drafted and marked `_meta.status:
   "TODO-review"`. A test enforces key and placeholder parity across all three files.
6. **Components.** Instead of copying in the whole shadcn/ui kit, the design system owns a small
   set of primitives restyled to §8 tokens: Card, KpiValue, PillTabs, IconButton, Button, Field,
   Badge/ProvenanceLabel, Skeleton, States, and a Dialog/Sheet built on Radix Dialog.
7. **Code splitting.** Every screen is a lazy route chunk. Recharts, supabase-js and the markdown
   sanitiser are separate chunks. Measured at build: entry chunk ≈ 147 KB gzipped; the landing
   page's first load is ≈ 195 KB gzipped, under the §9 target of 250 KB.
8. **Assistant streaming** reads `text/event-stream` from `fetch()` (EventSource cannot POST or
   send a token) with a small tested SSE parser. Assistant markdown is the only HTML rendered from
   strings, and it is sanitised with DOMPurify.

## Not done yet

Playwright e2e and axe checks (§9) are not set up. There is no desktop assistant drawer: the
assistant is a full page on every viewport. The native-speaker translation review is pending.
