(() => {
  const form = document.getElementById("search-form");
  const input = document.getElementById("q");
  const status = document.getElementById("search-status");
  const results = document.getElementById("search-results");
  const indexUrl = document.getElementById("search-index").href;
  let index = null;

  // Accent- and case-insensitive: "tiroideo" finds "Tiroideo", "nutricion" finds "nutrición".
  const fold = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  const fmtDate = (iso) =>
    new Date(iso + "T12:00:00").toLocaleDateString("es-ES", { day: "numeric", month: "long", year: "numeric" });

  async function load() {
    if (index) return index;
    const res = await fetch(indexUrl);
    if (!res.ok) throw new Error("No se pudo cargar el índice de búsqueda.");
    index = (await res.json()).map((p) => ({ ...p, ft: fold(p.t), fc: fold(p.c), fb: fold(p.s + " " + p.b) }));
    return index;
  }

  function render(query, hits) {
    results.replaceChildren();
    if (!query) {
      status.textContent = "";
      return;
    }
    status.textContent = hits.length
      ? `${hits.length} artículo${hits.length === 1 ? "" : "s"} con «${query}».`
      : `Ningún artículo contiene «${query}». Prueba con otra palabra o revisa el archivo.`;
    for (const p of hits.slice(0, 50)) {
      const art = document.createElement("article");
      art.className = "entry";
      const h = document.createElement("h3");
      h.className = "entry-title";
      const a = document.createElement("a");
      a.href = new URL(p.u, location.origin).href;
      a.textContent = p.t;
      h.append(a);
      const meta = document.createElement("p");
      meta.className = "meta";
      meta.textContent = fmtDate(p.d) + (p.c ? `, en ${p.c}` : "");
      const sum = document.createElement("p");
      sum.className = "entry-summary";
      sum.textContent = p.s;
      const text = document.createElement("div");
      text.className = "entry-text";
      text.append(h, meta, sum);
      art.append(text);
      results.append(art);
    }
  }

  async function run(query) {
    query = query.trim();
    const url = new URL(location.href);
    query ? url.searchParams.set("q", query) : url.searchParams.delete("q");
    history.replaceState(null, "", url);
    if (!query) return render("", []);
    try {
      const terms = fold(query).split(/\s+/).filter(Boolean);
      const scored = [];
      for (const p of await load()) {
        let score = 0;
        for (const t of terms) {
          if (p.ft.includes(t)) score += 10;
          else if (p.fc.includes(t)) score += 4;
          else if (p.fb.includes(t)) score += 1;
          else { score = 0; break; }
        }
        if (score) scored.push([score, p]);
      }
      scored.sort((a, b) => b[0] - a[0] || b[1].d.localeCompare(a[1].d));
      render(query, scored.map((x) => x[1]));
    } catch (e) {
      status.textContent = e.message;
    }
  }

  let timer;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => run(input.value), 150);
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    run(input.value);
  });

  const initial = new URLSearchParams(location.search).get("q");
  if (initial) {
    input.value = initial;
    run(initial);
  }
})();
