# HR Policy Navigator: frontend

A React website (Vite + Tailwind CSS + Recharts) for the backend in the folder above. It has four pages:
**Assistant**, **Documents**, **Quality** and **Status**.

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
   Open http://127.0.0.1:5173 (or http://localhost:5173). Both addresses are allowed by the backend. Port 5173 is fixed on purpose:
   the backend only accepts requests from that address (`CORS_ALLOW_ORIGINS` in the project `.env`).

Other commands in `frontend/`: `npm test` (frontend tests), `npm run build` (production build into `dist/`).

## How to test each page

**Assistant** (`/assistant`)
1. Ask "What is the company policy on cryptocurrency mining?". About 1 second later you get a grey "No answer from the documents" card.
2. Ask "How many paid annual leave days do full-time employees get?" with **Accurate**. You see "Reading policy documents…" with a timer and a
   Cancel button (1 to 2 minutes). Then an answer with citation chips (document, page, version), a "Policy version(s) used" footer and the time taken.
3. Ask it again with **Fast** (shorter wait, model shown in the result line).
4. Expand **Retrieved chunks** (scores) and, when present, **Linked policies**.
5. Ask "Do work-from-home days reduce annual leave balance?": a known failure, so you may see a refusal whose sources are labelled
   "Related sources retrieved" (never presented as support).
6. Pick a search mode and an "as of date" (for example 2024-06-01 uses the older leave policy) and compare.
7. Press Cancel during a wait: the page stops waiting (the server may still finish in the background).

**Documents** (`/documents`)
1. The table lists each file with policy family, version, active/superseded badge, effective date and pages.
2. Click **View changes** on a `leave_policy` row: sections added, removed or changed between the two latest versions.
3. Drag a `.md` or `.pdf` onto the box (try a throwaway file; it is indexed for real). A `.txt` file is refused. The same file twice says "already uploaded".
4. **Delete** asks for confirmation (Esc or Cancel keeps the file). Deleting removes the file and its search entries.

**Quality** (`/quality`)
1. Bar charts of Hit@5 and MRR for the four retrieval modes, then refusal accuracy and answer correctness, for the original 30 and the held-out 10 questions.
2. The yellow note says the test sets are small. The tables under the charts show the exact saved numbers.
3. These come from `results/*.json` through the read-only `GET /quality`. The page never recomputes anything.

**Status** (`/status`)
1. Shows "Backend healthy", questions asked, median answer time and refusal rate since the backend started.
2. Ask a question on the Assistant page, then press **Refresh**. The counters go up (and reset when the backend restarts).

**Backend off?** Stop the backend and reload any page: you get "The backend is not running" with the commands to start it.

## Folder structure (in beginner words)

```
frontend/
  index.html          the one HTML page; React fills it in
  vite.config.js      settings for Vite (dev server on port 5173) and tests
  .env.example        copy to .env; VITE_API_URL says where the backend is
  src/
    main.jsx          starts the app
    App.jsx           the top bar with links, and which page shows for which address
    index.css         colours (one palette) and the keyboard focus ring
    pages/            one file per screen: Assistant, Documents, Quality, Status
    components/       small building blocks used by the pages
      ui/             buttons, badges, spinner, error box, confirm dialog
      assistant/      question form, waiting card, answer card, refusal card, chunk and link panels
      documents/      upload box, table, changes panel
      quality/        the charts and the numbers table
      status/         one statistic card
    services/api.js   the ONLY place that talks to the backend
    hooks/            small reusable logic (the elapsed-time counter)
    lib/              plain helper functions (formatting, splitting the answer footer)
    test/setup.js     test helper setup; *.test.jsx files sit next to what they test
```
