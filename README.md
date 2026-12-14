# El Bosón de SuperTramp

Static version of the blog, built with [Hugo](https://gohugo.io) and published
with GitHub Pages. Every push to `main` rebuilds and publishes the site
(see `.github/workflows/deploy.yml`).

## Escribir un artículo nuevo

Create a file in `site/content/posts/`, for example `mi-articulo.md`:

```markdown
---
title: "Título del artículo"
date: 2027-01-15
categories: ["Metabolismo y Hormonas"]
description: "Una frase para Google (máx. ~155 caracteres)."
excerpt: "Resumen corto que aparece en las listas."
image: "/images/2027/mi-foto.jpg"
---

Texto en **Markdown**. Las imágenes van en `site/static/images/`.
```

The URL is the file name: `mi-articulo.md` → `/mi-articulo/`. Categories must
match an existing name exactly (Artículos, A hombros de gigantes, Metabolismo y
Hormonas, Hipertrofia y Fuerza, Proyecto Pelazo, Comentarios de Libros,
Píldoras). You can create and edit files directly on github.com: the site
updates about a minute after you commit.

## Preview locally

```sh
cd site && hugo server
```

## Settings (`site/hugo.toml`)

- `canonicalBase`: the address Google should treat as the original. Keep it as
  `https://elbosondesupertramp.space/` while that domain points here (or still
  serves the old WordPress site). If the site will only live on github.io,
  change it to that address.
- `goatcounter`: free, cookie-free visitor stats. Create a site at
  goatcounter.com and put its code here.

## Re-importing from WordPress

`scripts/export_wp.py` downloads everything from the WordPress REST API into
`export/`; `scripts/convert_to_hugo.py export site` turns it into Hugo content.
Only needed while the old site is still online.
