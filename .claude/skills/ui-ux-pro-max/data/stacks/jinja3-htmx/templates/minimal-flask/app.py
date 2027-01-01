"""Minimal zero-JS Flask + Jinja3 + HTMX quickstart application."""

from __future__ import annotations

from dataclasses import dataclass

from flask import Flask, make_response, render_template, request

app = Flask(__name__)


@dataclass(frozen=True)
class Item:
    id: int
    title: str


_ITEMS: list[Item] = [
    Item(id=1, title="Server-rendered HTML fragment"),
    Item(id=2, title="Progressive enhancement with HTMX"),
]


def _is_htmx_request() -> bool:
    return request.headers.get("HX-Request", "").lower() == "true"


def _form_error_response(error: str, title: str):
    if _is_htmx_request():
        response = make_response(
            render_template("partials/form.html", error=error, title_input=title),
            422,
        )
        response.headers["HX-Retarget"] = "#item-form"
        response.headers["HX-Reswap"] = "outerHTML"
        return response
    return render_template("index.html", items=_ITEMS, error=error, title_input=title), 422


@app.get("/")
def index():
    return render_template("index.html", items=_ITEMS, error=None, title_input="")


@app.get("/items")
def list_items():
    if _is_htmx_request():
        return render_template("partials/list.html", items=_ITEMS)
    return render_template("index.html", items=_ITEMS, error=None, title_input="")


@app.post("/items")
def create_item():
    title = request.form.get("title", "").strip()
    if not title:
        return _form_error_response("Title is required.", title)

    if len(title) > 120:
        return _form_error_response("Title must be 120 characters or fewer.", title)

    next_id = max((item.id for item in _ITEMS), default=0) + 1
    _ITEMS.append(Item(id=next_id, title=title))

    if _is_htmx_request():
        return render_template("partials/list.html", items=_ITEMS)
    return render_template("index.html", items=_ITEMS, error=None, title_input="")


if __name__ == "__main__":
    app.run(debug=False, port=5000)
