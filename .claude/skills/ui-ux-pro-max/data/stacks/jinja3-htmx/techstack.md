# Tech Stack: Jinja3 + HTMX + Python (Zero-JS)

## ALLOWED
- Python 3.11+ (Flask or FastAPI)
- Jinja3 templating (`https://jinja.palletsprojects.com/en/3.1.x/`)
- HTMX 2.x via a single `<script>` CDN tag in `templates/base.html` (`https://htmx.org/docs/`)
- Semantic HTML5 elements and standard CSS custom properties / transitions
- Tailwind CSS standalone CLI binary or static CSS only when explicitly requested (do not add Node/npm toolchains)

## FORBIDDEN
- No custom JavaScript files (`.js`, `.mjs`, `.cjs`) and no inline `<script>` blocks beyond the single HTMX CDN load in `base.html`.
- No React, Vue, Svelte, Angular, Astro, Next.js, or Nuxt.
- No Node.js, npm, yarn, pnpm, or bun (`package.json`, lockfiles, `node_modules/`).
- No TypeScript, JSX, or TSX files.
- No JSON API responses for HTMX endpoints — all HTMX responses must return HTML fragments.
- No build tools (Vite, Webpack, esbuild, Turbo).
- No client-side state stores (Redux, Zustand, Pinia).
- No WebSocket client libraries (Socket.io) — use HTMX SSE/WS extensions only if explicitly requested.

## FILE STRUCTURE (mandatory)
```text
project-root/
├── app.py                   # Entry point (Flask/FastAPI routes returning HTML/fragments)
├── requirements.txt         # Python dependencies only
├── techstack.md             # Hard constraint lock file
└── templates/
    ├── base.html            # Layout shell (single HTMX CDN <script> tag)
    ├── index.html           # Extends base.html
    └── partials/
        ├── form.html        # Form fragment with inline validation
        └── list.html        # List fragment returned by HTMX endpoints
```

## CONVENTIONS
- All interactivity uses HTMX attributes (`hx-get`, `hx-post`, `hx-target`, `hx-swap`, `hx-trigger`).
- HTMX endpoints return `render_template("partials/<name>.html")` (never JSON).
- Full page requests without `HX-Request: true` return a page template extending `base.html`.
- Forms keep standard `method` and `action` attributes for progressive enhancement.
- Validation errors re-render `partials/form.html` with submitted values preserved and an inline `role="alert"` message (configured via `htmx-config` `responseHandling` for `422` swaps).
- Full-page navigation uses standard `<a href="...">` links.

## VIOLATION RESPONSE
If asked to use any forbidden technology, respond:

> "This project uses Jinja3 + HTMX (zero-JS). [Requested tech] is not part of this stack. Here's how to achieve the same result with HTMX:"

Then provide the HTMX equivalent.
