# Sales Insights AI — UI (Angular)

ChatGPT-style browser UI for the Personal-Agent backend.
**Current step: static page only.** No agent, streaming, upload, or API connection yet — by design.

> Project goals, roadmap, decisions, and completion log: [`../UI_PROJECT.md`](../UI_PROJECT.md)

## Run it

```bash
cd ui
npm install   # first time only (dependencies are already installed in this repo setup)
npm start     # ng serve -> http://localhost:4200/
```

## Build it

```bash
npm run build
```

## Folder map (what each piece is for)

```text
src/
  main.ts                  Bootstrap: starts the Angular app
  index.html               Page shell + <title>
  styles.css               Global styles + design tokens (CSS variables)
  app/
    app.ts                 Root component. Local UI state only (signals)
    app.html               Page layout: sidebar, header, messages, composer
    app.css                Layout/styles for the page above
    app.config.ts          App providers (backend wiring goes here later)
    models/chat.models.ts  TypeScript contracts: ChatSession, ChatMessage, citations
    data/mock-data.ts      TEMPORARY mock chats/prompts (replaced by API later)
```

## Mentor notes — enterprise habits being practiced here

1. **Contract first:** types in `models/` describe the data before any API exists.
2. **Mock, then integrate:** `data/mock-data.ts` lets us review the design early.
   Later, FastAPI responses replace this file; templates stay almost unchanged.
3. **Local state vs server state:** signals here hold only UI state (selected chat,
   sidebar open, typed-but-unsent text). Real conversation state will come from the backend.
4. **One small step at a time:** this step stops at "the page builds and looks right."

## Intentionally NOT done yet

- No HTTP calls to FastAPI / the LangGraph agent
- No token streaming, stop/regenerate, or real send behavior (Ask button is disabled)
- No file upload/indexing
- No real session creation/persistence

## Next steps (in order, after review)

1. Split `App` into small components: sidebar, message list, composer.
2. Add FastAPI endpoints (chat, sessions, upload) reusing `app/agent.py`.
3. Replace mock data with a typed API service; wire the composer.
4. Add streaming responses, citations from real tool output, and error states.
