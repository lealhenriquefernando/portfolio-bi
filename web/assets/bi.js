// Biblioteca mínima dos dashboards: leitura de CSV, filtros, KPIs e gráficos em SVG. Sem dependências.
const BI = (() => {
  const MES = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"];
  const nf = (c) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
  const num = (v, c = 0) => v == null || !isFinite(v) ? "–" : nf(c).format(v).replace("-", "\u2212");
  const pct = (v, c = 1) => v == null || !isFinite(v) ? "–" : num(v * 100, c) + "%";
  const reais = (v) => { if (v == null || !isFinite(v)) return "–"; const a = Math.abs(v), s = v < 0 ? "\u2212" : "";
    return s + "R$\u00a0" + (a >= 1e6 ? num(a / 1e6, a >= 1e8 ? 1 : 2) + "\u00a0mi" : a >= 1e3 ? num(a / 1e3) + "\u00a0mil" : num(a)); };
  const soma = (l, f) => l.reduce((t, r) => t + (typeof f === "string" ? r[f] : f(r)), 0);
  const div = (a, b) => b ? a / b : null;
  const mediana = (l) => { if (!l.length) return null; const s = [...l].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
  const dias = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const agrupar = (l, f) => { const m = new Map(); for (const r of l) { const k = f(r); m.has(k) ? m.get(k).push(r) : m.set(k, [r]); } return m; };

  // Os CSVs do projeto não têm aspas nem vírgula dentro dos campos.
  async function csv(caminho, numericos = []) {
    const r = await fetch(caminho); if (!r.ok) throw new Error(caminho);
    const [cab, ...ls] = (await r.text()).trim().split("\n").map((l) => l.trim().split(","));
    return ls.map((c) => Object.fromEntries(cab.map((k, i) => [k, numericos.includes(k) ? +c[i] : c[i]])));
  }
  const ano = (d) => +d.slice(0, 4), mes = (d) => +d.slice(5, 7);
  // Janela do filtro de ano e a mesma janela do ano anterior (jan–nov quando 2026).
  const noAno = (campo, a) => (r) => r[campo] && (a === "todos" || ano(r[campo]) === +a);
  const anterior = (campo, a) => (r) => a === "2026" && r[campo] && ano(r[campo]) === 2025 && mes(r[campo]) <= 11;
  // Série mensal: um ano contra o anterior, ou os 23 meses em sequência.
  function mensal(linhas, campo, a, f) {
    const g = agrupar(linhas.filter((r) => r[campo]), (r) => r[campo].slice(0, 7));
    const v = (y, m) => { const k = `${y}-${String(m).padStart(2, "0")}`; return g.has(k) ? f(g.get(k)) : null; };
    if (a === "todos") { const x = [], s = []; for (let i = 0; i < 23; i++) { const y = 2025 + (i / 12 | 0), m = i % 12 + 1; x.push(`${MES[m - 1]}/${y - 2000}`); s.push(v(y, m)); } return { x, series: [{ nome: "2025–2026", v: s }] }; }
    const doAno = (y) => MES.map((_, i) => v(y, i + 1));
    return { x: MES, series: a === "2026" ? [{ nome: "2026", v: doAno(2026) }, { nome: "2025", v: doAno(2025), cor: "--mudo" }] : [{ nome: a, v: doAno(+a) }] };
  }

  const dica = () => document.getElementById("dica") || document.body.appendChild(Object.assign(document.createElement("div"), { id: "dica" }));
  document.addEventListener("pointermove", (e) => {
    const t = e.target.closest?.("[data-d]"), d = dica(); if (!t) { d.style.opacity = 0; return; }
    d.innerHTML = t.dataset.d; d.style.opacity = 1;
    d.style.left = Math.min(e.clientX + 14, innerWidth - d.offsetWidth - 8) + "px"; d.style.top = Math.max(8, e.clientY - d.offsetHeight - 12) + "px";
  });
  const D = (t, ls) => ` data-d="${esc(`<b>${esc(t)}</b><br>` + ls.map(esc).join("<br>"))}"`;

  function filtros(alvo, defs, aoMudar) {
    const est = Object.fromEntries(defs.map((d) => [d.id, d.padrao ?? "todos"]));
    alvo.innerHTML = defs.map((d) => `<label>${d.rotulo}<select data-f="${d.id}">${[["todos", d.todos ?? "Todos"], ...d.opcoes].map(([v, t]) => `<option value="${v}"${String(v) === String(est[d.id]) ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`).join("") + `<button type="button">Limpar filtros</button>`;
    alvo.addEventListener("change", (e) => { est[e.target.dataset.f] = e.target.value; aoMudar(est); });
    alvo.querySelector("button").onclick = () => { defs.forEach((d) => { est[d.id] = d.padrao ?? "todos"; alvo.querySelector(`[data-f=${d.id}]`).value = est[d.id]; }); aoMudar(est); };
    aoMudar(est);
  }
  // delta: {v, tipo:"pct"|"pp"|"abs", alta:"boa"|"ruim", un}
  function kpis(alvo, lista) {
    alvo.innerHTML = lista.map((k) => { let d = k.nota ?? "&nbsp;";
      if (k.delta && k.delta.v != null && isFinite(k.delta.v)) { const x = k.delta.v, t = k.delta.tipo === "pct" ? num(Math.abs(x) * 100, 1) + "%" : k.delta.tipo === "pp" ? num(Math.abs(x) * 100, 1) + " p.p." : num(Math.abs(x), 1) + " " + (k.delta.un ?? "");
        const cls = Math.abs(x) < 5e-4 ? "" : (x > 0) === (k.delta.alta !== "ruim") ? "bom" : "ruim"; d = `<span class="${cls}">${cls ? (x > 0 ? "▲" : "▼") : "="} ${t}</span> ${k.delta.contra ?? "vs. 2025"}`; }
      return `<div class="kpi"><div class="r">${k.rotulo}</div><div class="v">${k.valor}</div><div class="d">${d}</div></div>`; }).join("");
  }

  const vivos = new Map();
  function cartao(id, { titulo, nota = "", tabela, legenda = [], desenhar }) {
    const el = document.getElementById(id), aberto = el.dataset.tab === "1";
    el.innerHTML = `<div class="cab"><h2>${titulo}</h2>${tabela && desenhar ? `<button type="button" aria-pressed="${aberto}">${aberto ? "Gráfico" : "Tabela"}</button>` : ""}</div><p class="nota">${nota}</p>` +
      (legenda.length && !aberto ? `<div class="leg">${legenda.map((l) => `<span><i class="${l.forma ?? ""}" style="${l.forma === "t" ? "" : `background:var(${l.cor})`}"></i>${esc(l.nome)}</span>`).join("")}</div>` : "") + `<div class="area rolagem"></div>`;
    const area = el.querySelector(".area");
    const pintar = () => { if (aberto || !desenhar) area.innerHTML = tab(tabela); else { area.classList.remove("rolagem"); area.innerHTML = desenhar(Math.max(280, area.clientWidth)); } };
    el.querySelector("button")?.addEventListener("click", () => { el.dataset.tab = aberto ? "0" : "1"; cartao(id, { titulo, nota, tabela, legenda, desenhar }); });
    vivos.set(id, pintar); pintar();
  }
  let quadro; addEventListener("resize", () => { cancelAnimationFrame(quadro); quadro = requestAnimationFrame(() => vivos.forEach((p) => p())); });
  // colunas: [{t, n:true, f, classe}]; linhas: vetores; tot: índices de linhas de total
  const tab = ({ colunas, linhas, tot = [] }) => `<table><thead><tr>${colunas.map((c) => `<th class="${c.n ? "n" : ""}">${c.t}</th>`).join("")}</tr></thead><tbody>${linhas.length ? linhas.map((l, i) => `<tr class="${tot.includes(i) ? "tot" : ""}">${l.map((v, j) => `<td class="${colunas[j].n ? "n " : ""}${colunas[j].classe?.(v, l) ?? ""}">${colunas[j].f ? colunas[j].f(v) : esc(v ?? "–")}</td>`).join("")}</tr>`).join("") : `<tr><td colspan="${colunas.length}">Nenhum dado para estes filtros.</td></tr>`}</tbody></table>`;

  function escala(min, max, n = 4) { if (min === max) max = min + 1; const b = (max - min) / n, p = 10 ** Math.floor(Math.log10(b)), passo = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= b * .999); const a = Math.floor(min / passo + 1e-9) * passo, z = Math.ceil(max / passo - 1e-9) * passo, t = []; for (let v = a; v <= z + passo / 2; v += passo) t.push(+v.toPrecision(12)); return { a, z: t[t.length - 1], t }; }
  const VAZIO = `<p class="nota">Nenhum dado para estes filtros.</p>`;
  const tabelaSerie = (x, series, f, rot = "Mês") => ({ colunas: [{ t: rot }, ...series.map((s) => ({ t: s.nome, n: 1, f }))], linhas: x.map((k, i) => [k, ...series.map((s) => s.v[i])]) });
  const barra = (x, y, w, h, cor, lado = "cima") => { if (h <= 0 || w <= 0) return ""; const r = Math.min(4, w / 2, h / (lado === "dir" || lado === "esq" ? 2 : 1)); const p = lado === "cima" ? `M${x},${y + h}V${y + r}q0,${-r} ${r},${-r}H${x + w - r}q${r},0 ${r},${r}V${y + h}Z` : lado === "baixo" ? `M${x},${y}V${y + h - r}q0,${r} ${r},${r}H${x + w - r}q${r},0 ${r},${-r}V${y}Z` : lado === "dir" ? `M${x},${y}H${x + w - r}q${r},0 ${r},${r}V${y + h - r}q0,${r} ${-r},${r}H${x}Z` : lado === "esq" ? `M${x + w},${y}H${x + r}q${-r},0 ${-r},${r}V${y + h - r}q0,${r} ${r},${r}H${x + w}Z` : `M${x},${y}h${w}v${h}h${-w}Z`; return `<path d="${p}" fill="var(${cor})"/>`; };

  function quadroXY(L, A, x, esc_, f, m) {
    const px = (i) => m.e + (L - m.e - m.d) * (i + .5) / x.length, py = (v) => A - m.b - (A - m.b - m.t) * (v - esc_.a) / (esc_.z - esc_.a);
    const pulo = Math.ceil(x.length / Math.max(3, (L - m.e - m.d) / 46));
    return { px, py, base: esc_.t.map((v) => `<line x1="${m.e}" x2="${L - m.d}" y1="${py(v)}" y2="${py(v)}" stroke="var(--grade)"/><text x="${m.e - 8}" y="${py(v) + 4}" text-anchor="end">${f(v)}</text>`).join("") + x.map((k, i) => i % pulo ? "" : `<text x="${px(i)}" y="${A - 6}" text-anchor="middle">${k}</text>`).join("") };
  }
  const alvos = (L, A, x, m, px, txt) => x.map((k, i) => { const w = (L - m.e - m.d) / x.length; return `<rect class="alvo" x="${px(i) - w / 2}" y="${m.t}" width="${w}" height="${A - m.b - m.t}"${D(k, txt(i))}/>`; }).join("");

  function linhas(x, series, { f, fe = f, zero = false, ref, A = 250 }) {
    return (L) => { const vs = series.flatMap((s) => s.v).filter((v) => v != null); if (!vs.length) return VAZIO; if (ref) vs.push(ref.v);
      const e = escala(zero ? 0 : Math.min(...vs), Math.max(...vs)), m = { e: 48, d: 56, t: 14, b: 26 }, q = quadroXY(L, A, x, e, fe, m); let o = q.base;
      if (ref) o += `<line x1="${m.e}" x2="${L - m.d}" y1="${q.py(ref.v)}" y2="${q.py(ref.v)}" stroke="var(--tinta2)" stroke-width="1.5" stroke-dasharray="6 4"/><text x="${m.e + 4}" y="${q.py(ref.v) - 6}">${ref.nome} ${f(ref.v)}</text>`;
      const pontas = [];
      [...series].reverse().forEach((s) => { const cor = s.cor ?? "--s1"; let d = "", novo = true, ult = -1; s.v.forEach((v, i) => { if (v == null) { novo = true; return; } d += `${novo ? "M" : "L"}${q.px(i)},${q.py(v)}`; novo = false; ult = i; });
        if (ult < 0) return; o += `<path d="${d}" fill="none" stroke="var(${cor})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${q.px(ult)}" cy="${q.py(s.v[ult])}" r="4.5" fill="var(${cor})" stroke="var(--sup)" stroke-width="2"/>`;
        if (cor !== "--mudo") pontas.push([q.px(ult), q.py(s.v[ult]), f(s.v[ult])]); });
      pontas.sort((a, b) => a[1] - b[1]).forEach((p, i, l) => { if (i && p[1] - l[i - 1][1] < 14) p[1] = l[i - 1][1] + 14; o += `<text class="val" x="${p[0] + 9}" y="${p[1] + 4}">${p[2]}</text>`; });
      return `<svg viewBox="0 0 ${L} ${A}" height="${A}" role="img">${o}${alvos(L, A, x, m, q.px, (i) => [...series.map((s) => `${s.nome}: ${f(s.v[i])}`), ...(ref ? [`${ref.nome}: ${f(ref.v)}`] : [])])}</svg>`; };
  }
  // Colunas lado a lado; série com marca:true vira traço de meta sobre a coluna.
  function colunas(x, series, { f, fe = f, A = 250 }) {
    return (L) => { const vs = series.flatMap((s) => s.v).filter((v) => v != null); if (!vs.length) return VAZIO;
      const e = escala(Math.min(0, ...vs), Math.max(...vs)), m = { e: 62, d: 8, t: 14, b: 26 }, q = quadroXY(L, A, x, e, fe, m), cs = series.filter((s) => !s.marca), ms = series.filter((s) => s.marca);
      const banda = (L - m.e - m.d) / x.length, w = Math.min(24, (banda * .72 - 2 * (cs.length - 1)) / cs.length), tot = w * cs.length + 2 * (cs.length - 1); let o = q.base;
      x.forEach((_, i) => { cs.forEach((s, j) => { const v = s.v[i]; if (v != null) o += barra(q.px(i) - tot / 2 + j * (w + 2), Math.min(q.py(v), q.py(0)), w, Math.abs(q.py(v) - q.py(0)), s.cor ?? "--s1", v < 0 ? "baixo" : "cima"); }); ms.forEach((s) => { if (s.v[i] != null) o += `<line x1="${q.px(i) - tot / 2 - 3}" x2="${q.px(i) + tot / 2 + 3}" y1="${q.py(s.v[i])}" y2="${q.py(s.v[i])}" stroke="var(--sup)" stroke-width="5"/><line x1="${q.px(i) - tot / 2 - 3}" x2="${q.px(i) + tot / 2 + 3}" y1="${q.py(s.v[i])}" y2="${q.py(s.v[i])}" stroke="var(--tinta)" stroke-width="2.5"/>`; }); });
      return `<svg viewBox="0 0 ${L} ${A}" height="${A}" role="img">${o}${alvos(L, A, x, m, q.px, (i) => series.map((s) => `${s.nome}: ${f(s.v[i])}`))}</svg>`; };
  }
  // Barras horizontais. itens: [{nome, v:[...]}]; empilhar soma as séries; ref desenha linha de referência.
  function barras(itens, series, { f, empilhar = false, ref, diverg = false, e = 130, d = 64, passo = 40 }) {
    return (L) => { if (!itens.length) return VAZIO; const curto = L < 420; const eBase = e, e_ = curto ? 0 : eBase; const n = empilhar ? 1 : series.length, h = empilhar || n === 1 ? 20 : 16, alt = Math.max(passo, n * (h + 2) + 14) + (curto ? 12 : 0), A = itens.length * alt + (ref ? 22 : 4), topo = ref ? 20 : 2;
      const tots = itens.flatMap((i) => empilhar ? [soma(i.v, (v) => v ?? 0)] : i.v.filter((v) => v != null)), mx = Math.max(ref?.v ?? 0, ...tots, 0), mn = diverg ? Math.min(0, ...tots) : 0;
      const larg = L - e_ - d - (mn < 0 ? d : 0), px = (v) => e_ + (mn < 0 ? d : 0) + larg * (v - mn) / ((mx - mn) || 1); let o = ""; const linhaRef = () => ref ? `<line x1="${px(ref.v)}" x2="${px(ref.v)}" y1="${topo - 2}" y2="${A}" stroke="var(--tinta2)" stroke-width="1.5" stroke-dasharray="6 4"/><text x="${px(ref.v)}" y="12" text-anchor="middle">${ref.nome} ${f(ref.v)}</text>` : ""; let rot = "", zonas = "";
      itens.forEach((it, i) => { const c = topo + i * alt + alt / 2 + (curto ? 8 : 0); o += curto ? `<text x="0" y="${topo + i * alt + 12}">${esc(it.nome)}</text>` : `<text x="${e_ - 10}" y="${c + 4}" text-anchor="end">${esc(it.nome)}</text>`;
        if (empilhar) { let a = 0; it.v.forEach((v, j) => { const x0 = px(a), w = px(a + v) - x0 - (j < it.v.length - 1 ? 2 : 0); o += barra(x0, c - h / 2, w, h, series[j].cor, j === it.v.length - 1 ? "dir" : "reto"); a += v; }); rot += `<text class="val" x="${px(a) + 7}" y="${c + 4}">${f(a)}</text>`; }
        else it.v.forEach((v, j) => { if (v == null) return; const y = c - (n * (h + 2) - 2) / 2 + j * (h + 2), neg = v < 0; o += barra(Math.min(px(0), px(v)), y, Math.abs(px(v) - px(0)), h, it.cor ?? series[j].cor, neg ? "esq" : "dir"); if (j === 0 && ref) rot += `<text class="dentro" x="${px(v) - 7}" y="${y + h / 2 + 4}" text-anchor="end">${f(v)}</text>`; else if (j === 0) rot += `<text class="val" x="${px(v) + (neg ? -7 : 7)}" y="${y + h / 2 + 4}" text-anchor="${neg ? "end" : "start"}">${f(v)}</text>`; });
        zonas += `<rect class="alvo" x="0" y="${topo + i * alt}" width="${L}" height="${alt}"${D(it.nome, [...series.map((s, j) => `${s.nome}: ${f(it.v[j])}`), ...(it.extra ?? [])])}/>`; });
      if (mn < 0) o += `<line x1="${px(0)}" x2="${px(0)}" y1="${topo}" y2="${A}" stroke="var(--mudo)"/>`;
      o += linhaRef() + rot + zonas;
      return `<svg viewBox="0 0 ${L} ${A}" height="${A}" role="img">${o}</svg>`; };
  }
  // Ponte: [{nome, v, total:true|false}]
  function ponte(passos, { f, fe = f, fc = f, boa = (v) => v >= 0, A = 270 }) {
    return (L) => { let ac = 0; const b = passos.map((p) => { const i = p.total ? 0 : ac; ac = p.total ? p.v : ac + p.v; return { ...p, i, z: ac }; }); const vs = b.flatMap((p) => p.total ? [p.z] : [p.i, p.z]);
      // A escala não parte do zero: os totais ficam cortados e a nota do cartão avisa.
      const mn = Math.min(...vs), mx = Math.max(...vs), e = escala(mn - (mx - mn) * .25, mx), m = { e: 62, d: 8, t: 22, b: 26 }, q = quadroXY(L, A, b.map((p) => p.nome), e, fe, m), w = Math.min(54, (L - 70) / b.length * .6), g = L < 520 ? fc : f; let o = L < 520 ? q.base.replace(/<text x="[^"]*" y="\d+" text-anchor="middle">[^<]*<\/text>/g, "") + b.map((p, i) => `<text x="${q.px(i)}" y="${A - 6}" text-anchor="middle" style="font-size:9.5px">${p.nome}</text>`).join("") : q.base;
      b.forEach((p, k) => { const y0 = q.py(p.total ? e.a : p.i), y1 = q.py(p.z), t = Math.min(y0, y1); o += barra(q.px(k) - w / 2, t, w, Math.max(1.5, Math.abs(y1 - y0)), p.total ? "--s1" : boa(p.v) ? "--s3" : "--s2", p.total || p.v >= 0 ? "cima" : "baixo") + `<text class="val" x="${q.px(k)}" y="${t - 6}" text-anchor="middle">${p.total ? g(p.v) : (p.v >= 0 ? "+" : "") + g(p.v)}</text>`; if (k < b.length - 1) o += `<line x1="${q.px(k) + w / 2}" x2="${q.px(k + 1) - w / 2}" y1="${y1}" y2="${y1}" stroke="var(--mudo)"/>`; });
      return `<svg viewBox="0 0 ${L} ${A}" height="${A}" role="img">${o}${alvos(L, A, b.map((p) => p.nome), m, q.px, (i) => [f(b[i].v)])}</svg>`; };
  }
  function calor(ls, cs, v, { f }) {
    return (L) => { const vs = ls.flatMap((_, i) => cs.map((_, j) => v[i][j])).filter((x) => x != null); if (!vs.length) return VAZIO; const mn = Math.min(...vs), mx = Math.max(...vs), e = 78, h = 46, w = (L - e) / cs.length; let o = cs.map((c, j) => `<text x="${e + w * (j + .5)}" y="14" text-anchor="middle">${c}</text>`).join("");
      ls.forEach((l, i) => { o += `<text x="${e - 10}" y="${24 + i * h + h / 2 + 3}" text-anchor="end">${esc(l)}</text>`; cs.forEach((c, j) => { const x = v[i][j]; if (x == null) return; const t = mx > mn ? (x - mn) / (mx - mn) : .5, forte = 12 + t * 88;
        o += `<rect x="${e + j * w + 1}" y="${24 + i * h + 1}" width="${w - 2}" height="${h - 2}" rx="4" style="fill:color-mix(in oklab,var(--s1) ${forte}%,var(--sup))"${D(`${l} · ${c}`, [f(x)])}/><text class="val" x="${e + w * (j + .5)}" y="${24 + i * h + h / 2 + 4}" text-anchor="middle" pointer-events="none" style="${forte > 62 ? "fill:var(--dentro)" : ""}">${f(x)}</text>`; }); });
      return `<svg class="calor" viewBox="0 0 ${L} ${26 + ls.length * h}" height="${26 + ls.length * h}" role="img">${o}</svg>`; };
  }
  const legenda = (series) => series.length < 2 ? [] : series.map((s) => ({ nome: s.nome, cor: s.cor ?? "--s1", forma: s.marca ? "t" : s.linha ? "l" : "" }));
  const achados = (l) => { document.getElementById("achados").innerHTML = `<h2>O que os dados mostram</h2><ul>${l.map((t) => `<li>${t}</li>`).join("")}</ul>`; };
  const iniciar = (f) => f().catch((e) => { console.error(e); document.getElementById("filtros").innerHTML = `<div class="erro">Não consegui carregar os dados. Se você abriu o arquivo direto do computador, rode <code>python -m http.server</code> na raiz do repositório e acesse por <code>localhost:8000</code>.</div>`; });
  return { MES, num, pct, reais, soma, div, mediana, dias, agrupar, csv, ano, mes, noAno, anterior, mensal, filtros, kpis, cartao, linhas, colunas, barras, ponte, calor, legenda, tabelaSerie, achados, iniciar };
})();
