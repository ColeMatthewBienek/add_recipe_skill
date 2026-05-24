#!/usr/bin/env python3
"""
yt_fetch.py — Python-direct fast path for YouTube metadata + description.

Bypasses the Chrome MCP entirely for the common case where a cooking channel
puts the full recipe card in the video description. Use this BEFORE invoking
the Claude in Chrome workflow — if it returns a description that already
contains the recipe, you don't need the browser at all.

Usage:
  python yt_fetch.py <youtube-url>

Output: JSON to stdout
  {"ok": true,
   "title": "...", "channel": "...", "upload_date": "...",
   "duration_seconds": 350, "description": "<full text>"}
  {"ok": false, "reason": "<short reason>"}

Why this isn't done from get_page_text in Chrome:
  - YouTube is a SPA — first get_page_text call often returns empty
  - The JSON-LD VideoObject's `description` field is often empty on YouTube;
    the real description is in window.ytInitialPlayerResponse.videoDetails.shortDescription
  - javascript_tool may block long responses with the cookie/query-string filter

This helper does one HTTP GET (no JS execution, no SPA wait) and pulls
the description out of the ytInitialPlayerResponse blob embedded in the HTML.
"""
from __future__ import annotations

import io
import json
import re
import sys

import requests

# UTF-8 stdout for emoji-laden descriptions on Windows
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def fetch_video_meta(url: str) -> dict:
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"},
                         timeout=20)
    except requests.RequestException as e:
        return {"ok": False, "reason": f"http-failed: {type(e).__name__}: {e}"}
    if r.status_code != 200:
        return {"ok": False, "reason": f"http-status: {r.status_code}"}

    html = r.text
    # Try ytInitialPlayerResponse — most reliable
    m = (re.search(r'var ytInitialPlayerResponse\s*=\s*(\{.+?\});</script>', html)
         or re.search(r'ytInitialPlayerResponse\s*=\s*(\{.+?\});', html))
    if not m:
        return {"ok": False, "reason": "no-ytInitialPlayerResponse-found"}
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        return {"ok": False, "reason": f"json-parse-failed: {e}"}

    vd = data.get("videoDetails") or {}
    micro = (data.get("microformat") or {}).get("playerMicroformatRenderer") or {}

    return {
        "ok": True,
        "title": vd.get("title"),
        "channel": vd.get("author"),
        "upload_date": micro.get("publishDate") or micro.get("uploadDate"),
        "duration_seconds": int(vd.get("lengthSeconds") or 0) or None,
        "description": vd.get("shortDescription", ""),
    }


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"ok": False, "reason": "usage: yt_fetch.py <url>"}))
        return 0
    result = fetch_video_meta(sys.argv[1])
    # ensure_ascii=False so the emoji/unicode in descriptions round-trips
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
