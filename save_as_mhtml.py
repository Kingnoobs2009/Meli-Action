"""Save one public webpage as a compressed MHTML snapshot."""
import argparse
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile, ZIP_DEFLATED
from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--title", default="")
    args = parser.parse_args()
    target = urlsplit(args.url)
    if target.scheme not in ("http", "https") or not target.hostname or target.username or target.password:
        raise SystemExit("A public HTTP(S) URL is required")
    name = re.sub(r"[^\w.-]+", "_", args.title or target.hostname)[:90].strip("._-") or "webpage"
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch()
        try:
            page = browser.new_page()
            response = page.goto(args.url, wait_until="domcontentloaded", timeout=45000)
            if response is None or not response.ok:
                raise SystemExit("Could not load the requested page")
            page.wait_for_load_state("load", timeout=30000)
            session = page.context.new_cdp_session(page)
            snapshot = session.send("Page.captureSnapshot", {"format": "mhtml"})["data"]
            if not snapshot.strip():
                raise SystemExit("Chromium returned an empty snapshot")
        finally:
            browser.close()
    output = Path("download")
    output.mkdir(exist_ok=True)
    with ZipFile(output / f"{name}.zip", "w", ZIP_DEFLATED) as archive:
        archive.writestr(f"{name}.mhtml", snapshot.encode("utf-8"))


if __name__ == "__main__":
    main()
