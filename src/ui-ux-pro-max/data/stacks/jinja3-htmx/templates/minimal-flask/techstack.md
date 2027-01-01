# Tech Stack: Jinja3 + HTMX + Python (Zero-JS)

- Allowed: Python 3.11+, Flask, Jinja3, HTMX 2.x (single CDN `<script>` tag in `templates/base.html`), semantic HTML5, CSS.
- Forbidden: custom `.js`/`.ts`/`.jsx`/`.tsx` files, `package.json`, Node/npm/Vite/Webpack, SPA frameworks, JSON API responses for HTMX endpoints.
- All HTMX routes return HTML fragments from `templates/partials/`; full-page requests extend `templates/base.html`.
- If asked to use a forbidden technology, explain that this project uses Jinja3 + HTMX (zero-JS) and provide the HTMX equivalent.
