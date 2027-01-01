# Generation Rules for Jinja3 + HTMX (Zero-JS)

## On project init
- Copy `templates/minimal-flask/` into the user's project directory.
- Keep `techstack.md` at the project root so constraints persist across sessions.
- Ensure `templates/base.html` contains exactly **one** `<script>` tag: the HTMX CDN load.
- Ensure `requirements.txt` contains Python packages only (`flask`, `jinja2` or `fastapi`, `uvicorn`, `jinja2`).
- Run command: `pip install -r requirements.txt && flask --app app run`.

## During generation
- Every full-page template MUST extend `base.html`.
- Every HTMX fragment MUST live under `templates/partials/` and MUST NOT extend `base.html`.
- Never generate `.js`, `.jsx`, `.ts`, `.tsx`, or `package.json`.
- Modals: load a partial via `hx-get` into a dedicated `#modal-root` container.
- Animations/transitions: use CSS transitions and respect `prefers-reduced-motion`.
- Data loading: use `hx-get` with `hx-trigger="load"` (or server-render directly on initial `GET`).
- Endpoints: return HTML fragments (`text/html`), never JSON payloads.

## File generation order
1. `app.py` (routes define required templates)
2. `templates/base.html` (layout shell)
3. `templates/partials/*.html` (fragments)
4. `templates/*.html` (full pages extending `base.html`)
5. `requirements.txt`
6. `techstack.md` (constraint lock file)

## Self-check before responding
- [ ] No `.js`, `.jsx`, `.ts`, or `.tsx` files generated?
- [ ] No `package.json` or Node build tool config generated?
- [ ] Exactly one `<script>` tag in `templates/base.html` (HTMX CDN)?
- [ ] All HTMX endpoints return HTML fragments (`text/html`, no `<html>` wrapper)?
- [ ] `techstack.md` present at project root?
- [ ] All full pages extend `base.html` and all fragments live in `templates/partials/`?
