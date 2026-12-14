"""Turn the WordPress export (export/*.json + export/uploads) into Hugo content.

Usage: python3 -I scripts/convert_to_hugo.py <export_dir> <hugo_site_dir>

Writes:
  content/posts/<slug>.html        one file per post (HTML body, YAML front matter)
  content/<page-slug>.html         static pages (privacy policy)
  content/categories/<slug>/_index.md
  data/comments/<slug>.json        archived comments per post
  static/wp-content/uploads/...    images, same paths as on WordPress
"""
import html
import json
import os
import re
import shutil
import sys

EXPORT, SITE = (os.path.abspath(a) for a in sys.argv[1:3])
ORIGIN = re.compile(r"(?:https?:)?//(?:www\.)?elbosondesupertramp\.space(?=/|\"|')")


def load(name):
    with open(os.path.join(EXPORT, name + ".json"), encoding="utf8") as f:
        return json.load(f)


def text(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)  # JSON strings are valid YAML


# Posts renamed in WordPress (old slug -> current slug). WordPress redirected
# these silently; here links are rewritten and each old URL gets a redirect page.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "old_slugs.json"), encoding="utf8") as _f:
    OLD_SLUGS = json.load(_f)
OLD_LINK = re.compile(r"(?<=[\"'])/(" + "|".join(map(re.escape, OLD_SLUGS)) + r")/?(?=[#\"'])")


def localise(body):
    """Make links to the old site root-relative ("/slug/"); Hugo then makes them relative."""
    body = ORIGIN.sub("", body)
    return OLD_LINK.sub(lambda m: f"/{OLD_SLUGS[m.group(1)]}/", body)


def excerpt(post):
    t = text(post["excerpt"]["rendered"])
    t = re.sub(r"\s*(…|&#8230;|\.\.\.)?\s*Leer más.*$", "", t)
    words = t.split()
    return " ".join(words[:45]) + ("…" if len(words) > 45 else "")


def hugo_key(name):
    return re.sub(r"\s+", "-", name.strip().lower())


def write(path, front, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = ["---"]
    for k, v in front.items():
        if v in (None, "", []):
            continue
        lines.append(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, list) else yaml_str(v) if isinstance(v, str) else v}")
    lines.append("---")
    with open(path, "w", encoding="utf8") as f:
        f.write("\n".join(lines) + "\n" + body.strip() + "\n")


def main():
    posts, pages = load("posts"), load("pages")
    cats = {c["id"]: c for c in load("categories")}
    tags = {t["id"]: t for t in load("tags")}
    media = {m["id"]: m["source_url"] for m in load("media")}
    comments = load("comments")

    # Regenerate imported files only; hand-written ones (content/posts/_index.md) stay.
    for d in ("content/categories", "data/comments"):
        shutil.rmtree(os.path.join(SITE, d), ignore_errors=True)
    post_dir = os.path.join(SITE, "content/posts")
    if os.path.isdir(post_dir):
        for name in os.listdir(post_dir):
            if name.endswith(".html"):
                os.remove(os.path.join(post_dir, name))

    for p in posts:
        yoast = p.get("yoast_head_json") or {}
        image = media.get(p["featured_media"])
        write(
            os.path.join(SITE, "content/posts", p["slug"] + ".html"),
            {
                "title": html.unescape(p["title"]["rendered"]),
                "date": p["date"],
                "lastmod": p["modified"],
                "slug": p["slug"],
                "categories": [html.unescape(cats[c]["name"]) for c in p["categories"] if c in cats],
                "tags": [html.unescape(tags[t]["name"]) for t in p["tags"] if t in tags],
                "description": yoast.get("description") or excerpt(p)[:160],
                "excerpt": excerpt(p),
                "image": localise(image) if image else None,
                "aliases": [f"/{old}/" for old, new in OLD_SLUGS.items() if new == p["slug"]],
                "wp_id": p["id"],
            },
            localise(p["content"]["rendered"]),
        )

    for pg in pages:
        if pg["id"] == 9:  # WordPress front page; the Hugo home template replaces it
            continue
        write(
            os.path.join(SITE, "content", pg["slug"] + ".html"),
            {
                "title": html.unescape(pg["title"]["rendered"]),
                "date": pg["date"],
                "lastmod": pg["modified"],
                "url": f"/{pg['slug']}/",
                "description": (pg.get("yoast_head_json") or {}).get("description"),
            },
            localise(pg["content"]["rendered"]),
        )

    for c in cats.values():
        if not c["count"]:
            continue
        write(
            # Hugo keys a term by its urlized name; slug keeps the WordPress URL.
            os.path.join(SITE, "content/categories", hugo_key(html.unescape(c["name"])), "_index.md"),
            {"title": html.unescape(c["name"]), "slug": c["slug"], "description": text(c.get("description"))},
            "",
        )

    slug_of = {p["id"]: p["slug"] for p in posts}
    by_post = {}
    for c in sorted(comments, key=lambda c: c["date"]):
        if c["post"] not in slug_of or c.get("status", "approved") != "approved":
            continue
        by_post.setdefault(slug_of[c["post"]], []).append(
            {
                "id": c["id"],
                "parent": c["parent"],
                "author": html.unescape(c["author_name"]) or "Anónimo",
                "is_author": c["author"] != 0,
                "date": c["date"],
                "content": localise(c["content"]["rendered"]),
            }
        )
    os.makedirs(os.path.join(SITE, "data/comments"), exist_ok=True)
    for slug, cs in by_post.items():
        with open(os.path.join(SITE, "data/comments", slug + ".json"), "w", encoding="utf8") as f:
            json.dump(cs, f, ensure_ascii=False, indent=1)

    src = os.path.join(EXPORT, "uploads")
    dst = os.path.join(SITE, "static/wp-content/uploads")
    if os.path.isdir(src):
        shutil.copytree(src, dst, dirs_exist_ok=True)

    print(f"posts {len(posts)}, pages {len(pages) - 1}, categories {len(cats)}, "
          f"posts with comments {len(by_post)}, comments {sum(map(len, by_post.values()))}")


if __name__ == "__main__":
    main()
