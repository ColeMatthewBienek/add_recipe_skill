#!/usr/bin/env python3
"""
extract_image.py — Hero image extractor for the add-recipe skill.

Implements the full priority chain from references/image-extraction.md:
  1. JSON-LD Recipe schema  (web)
  2. og:image                (web)
  3. twitter:image           (web)
  4. YouTube thumbnail       (video)
  5. First large <img>       (web, last resort)
  6. (caller handles user-prompt fallback)

Applies the quality filter (size, dimensions, aspect ratio, MIME), resizes to
1200px long-edge if larger, re-encodes JPEG at q80, and saves under
attachments/{slug}.{ext} with collision handling.

Usage:
  python extract_image.py --url <URL> --slug <kebab-slug> [--attach-dir <dir>]
  python extract_image.py --user-image <path> --slug <kebab-slug> [--attach-dir <dir>]

Outputs a single JSON line to stdout:
  {"ok": true,  "path": "attachments/foo.jpg", "method": "jsonld" | "og:image" | ...}
  {"ok": false, "reason": "<short reason>", "tried": ["jsonld", "og:image", ...]}

Exit code is always 0 — caller reads JSON to decide.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from PIL import Image

# UTF-8 stdout — JSON-LD and og:image URLs can contain non-ASCII; Windows
# default cp1252 will crash on emoji and accented characters in error reasons.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_OK = True
except ImportError:
    HEIF_OK = False

import os

_env_root = os.environ.get("RECIPE_VAULT_ROOT")
DEFAULT_ATTACH = (Path(_env_root) / "attachments") if _env_root else Path("./attachments")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA,
           "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}

MIN_BYTES = 15 * 1024
MIN_DIM = 300
MIN_ASPECT = 0.5
MAX_ASPECT = 2.5
LONG_EDGE = 1200
MAX_DL_BYTES = 10 * 1024 * 1024
TIMEOUT = 20

JUNK_PATTERNS = re.compile(
    r"\b(logo|icon|avatar|banner|header|footer|ad-|advertisement|"
    r"sponsor|placeholder|default|loading|pixel|1x1|tracking)\b", re.I)

YOUTUBE_RE = re.compile(r"(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([A-Za-z0-9_-]{6,})")


def youtube_id(url: str) -> str | None:
    m = YOUTUBE_RE.search(url)
    return m.group(1) if m else None


def fetch(url: str, session: requests.Session) -> requests.Response | None:
    try:
        return session.get(url, headers=HEADERS, timeout=TIMEOUT,
                           allow_redirects=True, stream=True)
    except requests.RequestException:
        return None


def download_image(url: str, session: requests.Session) -> tuple[bytes, str] | None:
    """Return (bytes, content_type) or None."""
    r = fetch(url, session)
    if r is None or r.status_code != 200:
        return None
    cl = r.headers.get("Content-Length")
    if cl and int(cl) > MAX_DL_BYTES:
        return None
    chunks, total = [], 0
    for c in r.iter_content(chunk_size=64 * 1024):
        chunks.append(c)
        total += len(c)
        if total > MAX_DL_BYTES:
            return None
    return b"".join(chunks), r.headers.get("Content-Type", "")


def passes_quality(data: bytes, content_type: str) -> tuple[bool, str]:
    if len(data) < MIN_BYTES:
        return False, f"too-small ({len(data)} bytes)"
    if not content_type.lower().startswith("image/"):
        # Pillow can sniff anyway, but reject obvious HTML
        if data[:64].lstrip().lower().startswith(b"<!doctype") or \
           data[:6].lower() == b"<html ":
            return False, f"non-image content-type ({content_type})"
    try:
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
    except Exception as e:
        return False, f"pillow-open-failed: {type(e).__name__}"
    if w < MIN_DIM or h < MIN_DIM:
        return False, f"dims-too-small ({w}x{h})"
    aspect = w / h
    if aspect < MIN_ASPECT or aspect > MAX_ASPECT:
        return False, f"aspect-out-of-range ({aspect:.2f})"
    return True, "ok"


def normalize_jsonld_image(img) -> str | None:
    if isinstance(img, str):
        return img
    if isinstance(img, list) and img:
        # Pick highest resolution (last in array typically, or largest if dims present)
        best = None
        best_area = -1
        for entry in img:
            url, area = None, 0
            if isinstance(entry, str):
                url = entry
            elif isinstance(entry, dict):
                url = entry.get("url") or entry.get("@id")
                w, h = entry.get("width") or 0, entry.get("height") or 0
                try:
                    area = int(w) * int(h)
                except (TypeError, ValueError):
                    area = 0
            if url and area >= best_area:
                best, best_area = url, area
        # If no dimensions anywhere, fall back to the last item per spec hint
        if best is None and isinstance(img[-1], (str, dict)):
            return normalize_jsonld_image(img[-1])
        return best
    if isinstance(img, dict):
        return img.get("url") or img.get("@id")
    return None


def find_jsonld_image(soup: BeautifulSoup) -> str | None:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        candidates = data if isinstance(data, list) else [data]
        expanded = []
        for c in candidates:
            if isinstance(c, dict):
                if isinstance(c.get("@graph"), list):
                    expanded.extend(c["@graph"])
                else:
                    expanded.append(c)
        for item in expanded:
            if not isinstance(item, dict):
                continue
            t = item.get("@type")
            types = t if isinstance(t, list) else [t]
            if "Recipe" in types:
                url = normalize_jsonld_image(item.get("image"))
                if url:
                    return url
    return None


def find_meta(soup: BeautifulSoup, *queries) -> str | None:
    for q in queries:
        attr, val = q
        tag = soup.find("meta", attrs={attr: val})
        if tag and tag.get("content"):
            return tag["content"]
    return None


def find_article_image(soup: BeautifulSoup, base_url: str) -> str | None:
    containers = []
    for sel in ["article", "main"]:
        containers.extend(soup.find_all(sel))
    for cls in ["recipe", "post-content", "entry-content", "post", "content"]:
        containers.extend(soup.find_all(attrs={"class": re.compile(rf"\b{cls}\b", re.I)}))
    for container in containers:
        for img in container.find_all("img"):
            src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
            if not src:
                continue
            haystack = " ".join(filter(None, [
                src, img.get("alt", ""), " ".join(img.get("class", [])),
                (img.parent.get("class") and " ".join(img.parent.get("class"))) or "",
            ]))
            if JUNK_PATTERNS.search(haystack):
                continue
            ext = Path(urlparse(src).path).suffix.lower()
            if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
                continue
            try:
                w = int(img.get("width") or 0)
                h = int(img.get("height") or 0)
            except ValueError:
                w = h = 0
            if w and h and (w < 400 or h < 400):
                continue
            return urljoin(base_url, src)
    return None


def slug_to_path(slug: str, ext: str, attach_dir: Path) -> Path:
    base = attach_dir / f"{slug}{ext}"
    if not base.exists():
        return base
    i = 2
    while True:
        cand = attach_dir / f"{slug}-{i}{ext}"
        if not cand.exists():
            return cand
        i += 1


def ext_from(url_or_path: str, content_type: str = "") -> str:
    p = urlparse(url_or_path).path.lower() if url_or_path.startswith("http") else url_or_path.lower()
    for e in (".jpeg", ".jpg", ".png", ".webp", ".gif", ".avif", ".heic", ".heif"):
        if p.endswith(e):
            return ".jpg" if e == ".jpeg" else e
    ct = content_type.lower()
    if "jpeg" in ct or "jpg" in ct: return ".jpg"
    if "png"  in ct: return ".png"
    if "webp" in ct: return ".webp"
    if "gif"  in ct: return ".gif"
    if "avif" in ct: return ".avif"
    if "heic" in ct or "heif" in ct: return ".heic"
    return ".jpg"


def save_image(data: bytes, slug: str, ext: str, attach_dir: Path) -> Path:
    """Resize >1200px long edge, re-encode JPEG q80, save (with collision suffix).
    HEIC sources are converted to JPEG.
    """
    attach_dir.mkdir(parents=True, exist_ok=True)
    im = Image.open(io.BytesIO(data))

    # Force HEIC → JPEG
    src_format = (im.format or "").lower()
    if ext in (".heic", ".heif") or src_format in ("heif", "heic"):
        ext = ".jpg"

    # Resize if needed
    w, h = im.size
    long_edge = max(w, h)
    if long_edge > LONG_EDGE:
        scale = LONG_EDGE / long_edge
        im = im.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    target = slug_to_path(slug, ext, attach_dir)
    save_kwargs = {}
    if ext == ".jpg":
        # JPEG needs RGB
        if im.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1] if im.mode in ("RGBA", "LA") else None)
            im = bg
        elif im.mode != "RGB":
            im = im.convert("RGB")
        save_kwargs.update(format="JPEG", quality=80, optimize=True)
    elif ext == ".png":
        save_kwargs.update(format="PNG", optimize=True)
    elif ext == ".webp":
        save_kwargs.update(format="WEBP", quality=85, method=4)
    elif ext == ".gif":
        save_kwargs.update(format="GIF")
    else:
        save_kwargs.update(format=im.format or "JPEG")

    im.save(target, **save_kwargs)
    return target


def extract_from_web(url: str, slug: str, session: requests.Session,
                     attach_dir: Path, allow_article_img: bool = True) -> dict:
    """Returns the result dict (ok/path/method or fail/tried)."""
    tried = []
    r = fetch(url, session)
    if r is None or r.status_code != 200:
        return {"ok": False, "reason": f"page-fetch-failed (status={r.status_code if r else 'no-response'})",
                "tried": []}
    # We need text, not stream — drain.
    page_html = r.text if hasattr(r, "text") else r.content.decode("utf-8", errors="replace")
    soup = BeautifulSoup(page_html, "html.parser")

    chain: list[tuple[str, str | None]] = [
        ("jsonld",         find_jsonld_image(soup)),
        ("og:image",       find_meta(soup, ("property", "og:image"),
                                            ("property", "og:image:url"),
                                            ("property", "og:image:secure_url"))),
        ("twitter:image",  find_meta(soup, ("name", "twitter:image"),
                                            ("name", "twitter:image:src"))),
    ]
    if allow_article_img:
        chain.append(("article-img", find_article_image(soup, url)))

    for method, candidate in chain:
        tried.append(method)
        if not candidate:
            continue
        candidate_url = urljoin(url, candidate)
        dl = download_image(candidate_url, session)
        if not dl:
            continue
        data, ct = dl
        ok, reason = passes_quality(data, ct)
        if not ok:
            tried[-1] = f"{method}({reason})"
            continue
        ext = ext_from(candidate_url, ct)
        try:
            saved = save_image(data, slug, ext, attach_dir)
        except Exception as e:
            return {"ok": False, "reason": f"save-failed: {type(e).__name__}: {e}", "tried": tried}
        return {"ok": True, "path": f"attachments/{saved.name}", "method": method,
                "source_url": candidate_url, "tried": tried}

    return {"ok": False, "reason": "no-candidate-passed-chain", "tried": tried}


def extract_youtube(video_id: str, slug: str, session: requests.Session,
                    attach_dir: Path) -> dict:
    tried = []
    for tier in ("maxresdefault", "hqdefault", "mqdefault"):
        url = f"https://img.youtube.com/vi/{video_id}/{tier}.jpg"
        tried.append(f"yt:{tier}")
        dl = download_image(url, session)
        if not dl:
            continue
        data, ct = dl
        ok, reason = passes_quality(data, ct)
        if not ok:
            tried[-1] = f"yt:{tier}({reason})"
            continue
        try:
            saved = save_image(data, slug, ".jpg", attach_dir)
        except Exception as e:
            return {"ok": False, "reason": f"save-failed: {type(e).__name__}: {e}", "tried": tried}
        return {"ok": True, "path": f"attachments/{saved.name}", "method": f"youtube-{tier}",
                "source_url": url, "tried": tried}
    return {"ok": False, "reason": "youtube-chain-exhausted", "tried": tried}


def handle_user_image(path: Path, slug: str, attach_dir: Path) -> dict:
    if not path.exists():
        return {"ok": False, "reason": f"user-image-not-found: {path}", "tried": []}
    data = path.read_bytes()
    if len(data) > MAX_DL_BYTES:
        return {"ok": False, "reason": f"user-image-too-large ({len(data)} bytes)", "tried": []}
    ext = ext_from(str(path))
    try:
        saved = save_image(data, slug, ext, attach_dir)
    except Exception as e:
        return {"ok": False, "reason": f"save-failed: {type(e).__name__}: {e}", "tried": []}
    return {"ok": True, "path": f"attachments/{saved.name}", "method": "user-provided",
            "source_path": str(path), "tried": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="Recipe source URL (web or YouTube)")
    ap.add_argument("--user-image", help="Local path to a user-pasted image")
    ap.add_argument("--slug", required=True, help="kebab-case slug of the recipe title")
    ap.add_argument("--attach-dir", default=str(DEFAULT_ATTACH),
                    help="Where to save (default: vault attachments/)")
    args = ap.parse_args()

    attach_dir = Path(args.attach_dir)
    session = requests.Session()

    if args.user_image:
        result = handle_user_image(Path(args.user_image), args.slug, attach_dir)
    elif args.url:
        yt = youtube_id(args.url)
        if yt:
            result = extract_youtube(yt, args.slug, session, attach_dir)
        else:
            result = extract_from_web(args.url, args.slug, session, attach_dir)
    else:
        result = {"ok": False, "reason": "no --url or --user-image given", "tried": []}

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
