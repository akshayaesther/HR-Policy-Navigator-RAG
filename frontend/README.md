# Navigator: the HR Policy frontend

A React website (Vite, Tailwind CSS 4, Framer Motion, Recharts) for the backend in the folder above. The interface is called
**Navigator** and uses a compass theme called "Midnight Compass": a plum and copper palette, glass-style cards, a small
animated compass logo and a dark theme by default with a light theme you can switch to.

It has four pages: **Assistant**, **Documents**, **Quality** and **Status**.

## Start everything

Three programs must run. Use separate PowerShell windows.

1. **Ollama** (answers questions). Start the Ollama app, or run `ollama serve`. Models needed: `qwen2.5:7b-instruct` (Accurate)
   and `qwen2.5:3b-instruct` (Fast).
2. **Backend** (from the project root):
   ```powershell
   .\.venv\Scripts\Activate.ps1
   uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```
3. **Frontend** (first time only: `copy .env.example .env` and `npm install`):
   ```powershell
   cd frontend
   npm run dev
   ```
   Open **http://localhost:5173**. Use `localhost`: the dev server listens on `localhost`, so `127.0.0.1:5173` may not connect on this machine.
   Port 5173 is fixed on purpose: the backend only accepts requests from that address (`CORS_ALLOW_ORIGINS` in the project `.env`).

Other commands in `frontend/`: `npm test` (frontend tests), `npm run build` (production build into `dist/`).

## The interface

- **Top bar:** the Navigator compass logo (its needle sways slowly), the four page links and a theme toggle. On a phone the links scroll sideways under the logo.
- **Theme toggle** (sun/moon button, top right): switches between the dark theme (default) and the light theme. The choice is saved in the
  browser (`localStorage`, key `navigator-theme`) and applied before the page paints, so there is no flash.
- **Motion:** pages fade and rise in, cards rise in, buttons and chips respond to hover and focus. Everything that moves stops for people who set
  "reduce motion" in their system.
- **Compass motifs:** the logo, a faint compass-rose watermark in the Assistant's empty state, and a needle that spins while the assistant reads documents.

## How to test each page

**Assistant** (`/assistant`)
1. The empty state shows three example questions. Clicking one fills the question box (it does not send anything).
2. Ask "What is the company policy on cryptocurrency mining?". About 1 second later you get a calm dashed "No answer from the documents" card.
3. Ask "How many paid annual leave days do full-time employees get?" with **Accurate**. You see "Reading policy documents…" with the spinning compass needle,
   an elapsed-time counter and a Cancel button (1 to 2 minutes; there is no progress bar). Then an answer card with a **source trail**
   (the answer connected to each cited document, its version and pages), citation chips, a "Policy version(s) used" footer and the time taken.
4. Ask it again with **Fast** (shorter wait, model shown in the result line).
5. Sources are grouped: **Cited in the answer** and **Also retrieved**. Each document has its own colour. Click, tap, or Tab to a chip and press Enter:
   its passage opens in a panel below the chips (Esc or Close hides it). Expand **Retrieved chunks** (scores) and, when present, **Linked policies**.
6. Ask "Do work-from-home days reduce annual leave balance?": a known failure, so you may see a refusal whose sources are labelled
   "Related sources retrieved" (shown without document colours and never presented as support).
7. Pick a search mode and an "as of date" (for example 2024-06-01 uses the older leave policy) and compare.
8. Press Cancel during a wait: the page stops waiting (the server may still finish in the background).

**Documents** (`/documents`)
1. A table on desktop (cards on a phone) lists each file with policy family, version, an Active (green) or Superseded (grey) badge, effective date and pages.
2. Click **View changes** on a `leave_policy` row: sections added, removed or changed between the two latest versions.
3. Drag a `.md` or `.pdf` onto the drop zone (try a throwaway file; it is indexed for real). A `.txt` file is refused. The same file twice says "already uploaded".
4. **Delete** asks for confirmation (Esc or Cancel keeps the file). Deleting removes the file and its search entries.

**Quality** (`/quality`)
1. Bar charts of Hit@5 and MRR for the four retrieval modes, then refusal accuracy and answer correctness, for the original 30 and the held-out 10 questions.
2. The copper-edged note says the test sets are small. The tables under the charts show the exact saved numbers.
3. These come from `results/*.json` through the read-only `GET /quality`. The page never recomputes anything.

**Status** (`/status`)
1. Shows "Backend healthy", questions asked, median answer time and refusal rate since the backend started, as three cards.
2. Ask a question on the Assistant page, then press **Refresh**. The counters go up (and reset when the backend restarts).

**Backend off?** Stop the backend and reload any page: you get "The backend is not running" with the commands to start it.

## Design system

- **Tokens** live in `src/index.css`. Colours are CSS variables that change with `data-theme="dark"` or `"light"` on `<html>`; a `@theme inline` block turns them into
  Tailwind classes (`bg-surface`, `text-ink`, `text-muted`, `border-line`, `bg-primary-fill`, `text-accent-text` and so on). Radii, shadows, the type scale and spacing are defined once in `@theme`.
  Components do not contain colour values. Tailwind 4 has no config file, so the theme lives in this CSS file.
- **Palette** ("plum and copper"): dark background `#1D1524`, surface `#2C2036`, text `#F1E9F4`, orchid primary `#B07CC6`, copper accent `#E0A37E`, sage success `#8FB59A`;
  light background `#FAF6F2`, surface `#FFFFFF`, text `#2A1E33`, primary `#7B4A94`, copper `#B5683F`. In the light theme text and button copper use a darker shade (`--accent-text`, `--accent-fill`)
  and success uses `#3D6A4F`, because the original shades were below WCAG AA for text.
- **Document colours** (`--doc-1` to `--doc-6`) colour source chips and the source trail by document, in order of first appearance.
- **Fonts** come from npm (`@fontsource-variable/fraunces` for headings, `@fontsource-variable/manrope` for body text), so the page makes no external font requests.
- **Glass cards:** the `glass` utility (translucent surface, thin border, soft shadow, blur).
- **Accessibility:** visible focus ring (copper in dark, orchid in light), keyboard use throughout, a skip link, text and key UI colours checked against WCAG AA in both themes, and a layout that works down to phone width.

## Folder structure (in beginner words)

```
frontend/
  index.html          the one HTML page; a tiny script sets the saved theme before first paint
  vite.config.js      settings for Vite (dev server on port 5173) and tests
  .env.example        copy to .env; VITE_API_URL says where the backend is
  src/
    main.jsx          starts the app (and turns on reduced-motion support for Framer Motion)
    App.jsx           the top bar with logo, links and theme toggle, page transitions, and which page shows for which address
    index.css         design tokens for both themes, the glass utility, base styles and animations
    pages/            one file per screen: Assistant, Documents, Quality, Status
    components/       small building blocks used by the pages
      brand/          compass logo, compass-rose watermark, theme toggle
      ui/             buttons, badges, spinner, error box, confirm dialog
      assistant/      empty state, question form, waiting card, answer card, source trail, source chips, refusal card, chunk and link panels
      documents/      drop zone, table (cards on a phone), changes panel
      quality/        the charts and the numbers table
      status/         one statistic card
    services/api.js   the ONLY place that talks to the backend
    hooks/            small reusable logic (the elapsed-time counter)
    lib/              plain helper functions (formatting, splitting the answer footer, grouping sources, theme storage)
    test/setup.js     test helper setup; *.test.jsx files sit next to what they test
```
