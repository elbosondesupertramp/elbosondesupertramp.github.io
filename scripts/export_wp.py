"""Download every post, page, category, tag, comment and uploaded file from the
WordPress site through its public REST API. Output goes to export/ (raw JSON)
and export/uploads/ (files, mirroring wp-content/uploads/).

Usage: python3 -I scripts/export_wp.py <export_dir>
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SITE = "https://elbosondesupertramp.space"
API = SITE + "/wp-json/wp/v2/"
UA = {"User-Agent": "Mozilla/5.0 (site-migration-export)"}
OUT = os.path.abspath(sys.argv[1])


def get(url, retries=4):
    for i in range(retries):
        try:
            # Some file names contain accents (DAÑOS, TAMAÑO); percent-encode them.
            req = urllib.request.Request(urllib.parse.quote(url, safe=":/%?=&#"), headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(), r.headers
        except Exception as e:  # noqa: BLE001
            if i == retries - 1:
                raise
            print("  retry", url, e)
            time.sleep(2 * (i + 1))


def fetch_all(endpoint, params=""):
    items, page = [], 1
    while True:
        body, headers = get(f"{API}{endpoint}?per_page=100&page={page}{params}")
        items += json.loads(body)
        if page >= int(headers.get("X-WP-TotalPages", 1)):
            return items
        page += 1


KINDS = {"posts": "&status=publish", "pages": "", "categories": "", "tags": "", "media": "", "comments": ""}


def main():
    os.makedirs(OUT, exist_ok=True)
    data = {}
    for k, params in KINDS.items():
        path = os.path.join(OUT, f"{k}.json")
        if "--uploads-only" in sys.argv:
            with open(path, encoding="utf8") as f:
                data[k] = json.load(f)
            continue
        data[k] = fetch_all(k, params)
        print(f"{k}: {len(data[k])}", flush=True)
        with open(path, "w", encoding="utf8") as f:
            json.dump(data[k], f, ensure_ascii=False, indent=1)

    # Every upload URL referenced anywhere (content, srcset, media library).
    blob = json.dumps(data, ensure_ascii=False).replace("\\/", "/")
    urls = set(re.findall(r"https?://(?:www\.)?elbosondesupertramp\.space/wp-content/uploads/[^\s\"'<>)\\,]+", blob))
    for m in data["media"]:
        urls.add(m["source_url"])
    print("upload files referenced:", len(urls), flush=True)

    failed = []

    def download(url):
        path = urllib.parse.unquote(url.split("/wp-content/uploads/", 1)[1])
        dest = os.path.normpath(os.path.join(OUT, "uploads", path))
        if not dest.startswith(os.path.join(OUT, "uploads")) or os.path.exists(dest):
            return
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        try:
            body, _ = get(url.replace("http://", "https://").replace("://www.", "://"))
            with open(dest + ".part", "wb") as f:  # rename only when complete
                f.write(body)
            os.replace(dest + ".part", dest)
        except Exception as e:  # noqa: BLE001
            failed.append((url, str(e)))

    with ThreadPoolExecutor(max_workers=6) as pool:
        for n, _ in enumerate(pool.map(download, sorted(urls)), 1):
            if n % 100 == 0:
                print(f"  {n}/{len(urls)}", flush=True)
    print("failed downloads:", len(failed))
    with open(os.path.join(OUT, "failed_downloads.json"), "w") as f:
        json.dump(failed, f, indent=1)


if __name__ == "__main__":
    main()
