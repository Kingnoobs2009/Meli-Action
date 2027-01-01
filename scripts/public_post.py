"""Download media explicitly present in a public Telegram post widget."""
from pathlib import Path
from urllib.parse import urlsplit
import os
import re
import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class PublicPostError(ValueError):
    """Fixed diagnostic messages that do not contain temporary media URLs."""


def public_post(link):
    parsed = urlsplit(link)
    match = re.fullmatch(r"/(?:s/)?([A-Za-z0-9_]{3,32})/([1-9][0-9]*)/?", parsed.path)
    if parsed.scheme != "https" or parsed.netloc.lower() not in ("t.me", "telegram.me") or not match:
        raise ValueError("Expected https://t.me/public_channel/123")
    return "/".join(match.groups())


def media_urls(html, post):
    page = BeautifulSoup(html, "html.parser")
    node = next((e for e in page.select("[data-post]") if e.get("data-post", "").lower() == post.lower()), None)
    if not node:
        raise PublicPostError("Requested public post unavailable")
    links = [e[a] for selector, a in (("video[src], video source[src]", "src"),
                                      ("a.tgme_widget_message_document_wrap[href]", "href"))
             for e in node.select(selector)]
    for element in node.select(".tgme_widget_message_photo_wrap[style]"):
        match = re.search(r"""url\(\s*['"]?(https://[^'"\s)]+)""", element["style"])
        if match:
            links.append(match.group(1))
    result = []
    for link in links:
        url = urlsplit(link)
        host = url.hostname or ""
        if (url.scheme == "https" and not url.username and not url.password and not url.port
                and host.endswith((".telesco.pe", ".telegram-cdn.org", ".telegram.org"))
                and link not in result):
            result.append(link)
    if not result:
        raise PublicPostError("No public attachment in this post. Choose a post with a photo, video or document instead of a link preview.")
    return result


def save(session, url, prefix):
    with session.get(url, stream=True, allow_redirects=False, timeout=(10, 45)) as response:
        mime = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if response.status_code != 200 or mime in ("text/html", "application/json", "application/xhtml+xml"):
            raise PublicPostError("Telegram returned no complete file")
        ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
               "video/mp4": ".mp4", "application/pdf": ".pdf"}.get(mime, ".bin")
        dest = prefix.with_suffix(ext)
        tmp = dest.with_suffix(".part")
        try:
            with tmp.open("xb") as out:
                for block in response.iter_content(256 * 1024):
                    if out.tell() + len(block) > 1024**3:
                        raise PublicPostError("File exceeds the 1 GiB limit")
                    out.write(block)
            if not tmp.stat().st_size:
                raise PublicPostError("Empty response")
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)


def main():
    output = Path("public-files")
    output.mkdir(exist_ok=True)
    posts = list(dict.fromkeys(public_post(s) for s in re.split(r"[,\s]+", os.environ["POSTS"]) if s))
    if not 1 <= len(posts) <= 25:
        raise SystemExit("Select 1 to 25 public posts")
    failures = 0
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(total=2, backoff_factor=1,
                      status_forcelist=[429, 502, 503, 504], allowed_methods=["GET"])))
        for post in posts:
            try:
                page = session.get(f"https://t.me/{post}?embed=1", timeout=(10, 25), allow_redirects=False)
                if page.status_code != 200:
                    raise PublicPostError("Public post is unavailable")
                for index, url in enumerate(media_urls(page.content, post), 1):
                    save(session, url, output / f"{post.replace('/', '_')}_{index}")
            except (ValueError, requests.RequestException, OSError) as exc:
                failures += 1
                reason = str(exc) if isinstance(exc, PublicPostError) else type(exc).__name__
                print(f"::warning::{post}: {reason}")
    if failures:
        raise SystemExit(f"{failures} post(s) failed. Check public availability and the widget format.")


if __name__ == "__main__":
    main()
