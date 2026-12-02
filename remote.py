"""The BigQuery remote function protocol, answered with SpecStream.

BigQuery POSTs {"calls": [[arg, ...], ...], "userDefinedContext": {"mode": ...}} and wants
{"replies": [...]} with one JSON value per call, in order. The mode comes from the function's
user_defined_context, so one deployed handler serves all three SQL functions:

    search    (q [, num])       {"sources": [{rank, url, title, site, snippet, published}], "price_usd"}
    answer    (q)               {"value", "page", "sources", "price_usd"}, value null when no page states one
    extract   (url [, query])   {"url", "status", "title", "published", "text"}

A NULL or empty argument gets a NULL reply and no call. The same arguments twice in a batch are one
call. When SpecStream stays busy after its own Retry-After waits, the batch answers 503, which
BigQuery retries; a refused key answers 400, which it does not.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

import specstream_client as ss

MODES = ("search", "answer", "extract")


def _one(mode: str, args: tuple):
    first = args[0] if args else None
    if first is None or not str(first).strip():
        return None
    if mode == "search":
        num = int(args[1]) if len(args) > 1 and args[1] is not None else 10
        data = ss.web_search(str(first)[:2000], speed="fast", num=max(1, min(num, 100)))
        return {"sources": ss.sources(data), "price_usd": data.get("price_usd")}
    if mode == "answer":
        data = ss.web_search(str(first)[:2000], speed="default")
        value, page = ss.answer(data)
        return {"value": value, "page": page, "sources": [s["url"] for s in ss.sources(data)], "price_usd": data.get("price_usd")}
    query = args[1] if len(args) > 1 and args[1] else None
    data = ss.extract([str(first).strip()], query=query, max_chars=4000 if query else None)
    page = next(iter(ss.pages(data)), {"url": str(first), "status": "error", "title": "", "published": None, "text": ""})
    page["text"] = page["text"] or None
    page["title"] = page["title"] or None
    return page


def handle(payload) -> tuple[int, dict]:
    """(HTTP status, body) for one BigQuery batch."""
    if not isinstance(payload, dict) or not isinstance(payload.get("calls"), list):
        return 400, {"errorMessage": "Expected a BigQuery remote function request with calls."}
    mode = str((payload.get("userDefinedContext") or {}).get("mode") or "search")
    if mode not in MODES:
        return 400, {"errorMessage": f"user_defined_context mode must be one of {', '.join(MODES)}."}
    calls = [tuple(c) if isinstance(c, list) else (c,) for c in payload["calls"]]
    unique = list(dict.fromkeys(calls))
    workers = max(1, min(int(os.environ.get("SPECSTREAM_CONCURRENCY", "4")), 16))
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            answers = dict(zip(unique, pool.map(lambda args: _one(mode, args), unique)))
    except ss.SpecStreamError as error:
        retry = error.status in (429, 503) or error.status >= 500
        return (503 if retry else 400), {"errorMessage": f"SpecStream {error.status} {error.code}: {error.message}"}
    return 200, {"replies": [answers[c] for c in calls]}
