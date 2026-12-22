"""Monta os quatro projetos Power BI (PBIP) a partir de uma descrição única.

Modelo em TMDL, relatório em PBIR. Os dados são lidos dos CSVs públicos deste
repositório, então qualquer pessoa pode abrir o .pbip e clicar em Atualizar.

Uso: python scripts/gerar_powerbi.py
"""
import json
import shutil
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
URL = "https://raw.githubusercontent.com/lealhenriquefernando/portfolio-bi/main/dados/"
ESQ = "https://developer.microsoft.com/json-schemas/fabric/"
CINZA = "#A9B3C3"
FMT = {"int": "#,0", "dec": "#,0.0", "pct": "0.0%", "reais": '"R$"\\ #,0', "dias": '#,0.0" d"', "horas": '#,0" h"', "texto": None}
TIPO_M = {"int64": "Int64.Type", "double": "type number", "string": "type text", "dateTime": "type date", "boolean": "type logical"}


def ident(*p):
    return uuid.uuid5(uuid.NAMESPACE_URL, "portfolio-bi/" + "/".join(p))


def q(n):
    return n if n.replace("_", "").isalnum() and n.isascii() else f"'{n}'"


# ------------------------------------------------------------------- modelo
def tabela_tmdl(tema, nome, colunas, m, medidas=(), data=False):
    o = [f"table {q(nome)}", f"\tlineageTag: {ident(tema, nome)}"]
    if data:
        o.append("\tdataCategory: Time")
    o.append("")
    for md in medidas:
        n, pasta, fmt, dax, desc = md
        o.append(f"\t/// {desc}")
        ls = dax.strip().split("\n")
        o += [f"\tmeasure {q(n)} = {ls[0]}"] if len(ls) == 1 else [f"\tmeasure {q(n)} ="] + ["\t\t\t" + x for x in ls]
        if FMT[fmt]:
            v = FMT[fmt]
            o.append("\t\tformatString: " + ('"' + v.replace('"', '""') + '"' if v.startswith('"') else v))
        o += [f"\t\tdisplayFolder: {pasta}", f"\t\tlineageTag: {ident(tema, nome, 'm', n)}", ""]
    for c in colunas:
        n, tipo, *ops = c
        op = ops[0] if ops else {}
        o += [f"\tcolumn {q(n)}", f"\t\tdataType: {tipo}"]
        if op.get("oculta"):
            o.append("\t\tisHidden")
        if op.get("chave"):
            o.append("\t\tisKey")
        if tipo == "dateTime":
            o.append("\t\tformatString: dd/mm/yyyy")
        o += [f"\t\tlineageTag: {ident(tema, nome, n)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {n}"]
        if op.get("ordem"):
            o.append(f"\t\tsortByColumn: {q(op['ordem'])}")
        o += ["", "\t\tannotation SummarizationSetBy = User", ""]
    o += [f"\tpartition {q(nome)} = m", "\t\tmode: import", "\t\tsource ="] + ["\t\t\t\t" + x for x in m.strip().split("\n")] + [""]
    return "\n".join(o)


def m_csv(tema, arq, cols, extras=()):
    """extras: [(nome, tipo, expressão M)] viram colunas calculadas na carga."""
    tipos = ", ".join('{"%s", %s}' % (c[0], TIPO_M[c[1]]) for c in cols)
    p = [f'Fonte = Csv.Document(Web.Contents(UrlBase, [RelativePath = "{tema}/{arq}.csv"]), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.None])',
         "Cabecalho = Table.PromoteHeaders(Fonte, [PromoteAllScalars = true])",
         'Vazios = Table.ReplaceValue(Cabecalho, "", null, Replacer.ReplaceValue, Table.ColumnNames(Cabecalho))',
         f'Tipos = Table.TransformColumnTypes(Vazios, {{{tipos}}}, "en-US")']
    ult = "Tipos"
    for i, (n, t, ex, *_) in enumerate(extras, 1):
        p.append(f'Extra{i} = Table.AddColumn({ult}, "{n}", each {ex}, {TIPO_M[t]})')
        ult = f"Extra{i}"
    return "let\n\t" + ",\n\t".join(p) + f"\nin\n\t{ult}"


CAL_COLS = [("Data", "dateTime", {"chave": 1}), ("Ano", "int64"), ("Mês", "string", {"ordem": "MesNumero"}), ("MesNumero", "int64", {"oculta": 1}),
            ("Ano e mês", "string", {"ordem": "AnoMesOrdem"}), ("AnoMesOrdem", "int64", {"oculta": 1}), ("Trimestre", "string")]
CAL_M = '''let
	Inicio = #date(2025, 1, 1),
	Fim = #date(2026, 11, 30),
	Lista = List.Dates(Inicio, Duration.Days(Fim - Inicio) + 1, #duration(1, 0, 0, 0)),
	Base = Table.FromList(Lista, Splitter.SplitByNothing(), type table [Data = date]),
	Ano = Table.AddColumn(Base, "Ano", each Date.Year([Data]), Int64.Type),
	Numero = Table.AddColumn(Ano, "MesNumero", each Date.Month([Data]), Int64.Type),
	Mes = Table.AddColumn(Numero, "Mês", each Date.ToText([Data], "MMM", "pt-BR"), type text),
	AnoMes = Table.AddColumn(Mes, "Ano e mês", each Date.ToText([Data], "MMM/yy", "pt-BR"), type text),
	Ordem = Table.AddColumn(AnoMes, "AnoMesOrdem", each [Ano] * 100 + [MesNumero], Int64.Type),
	Trimestre = Table.AddColumn(Ordem, "Trimestre", each Text.From(Date.QuarterOfYear([Data])) & "º trimestre", type text)
in
	Trimestre'''


def vs(nome, fmt, rot="vs. ano anterior", base=None):
    """Medidas de ano anterior e de variação em texto, para os cartões."""
    aa = f"{nome} AA"
    r = [(aa, "Ano anterior", fmt, f"CALCULATE([{nome}], SAMEPERIODLASTYEAR(dCalendario[Data]))", f"{nome} no mesmo período do ano anterior.")]
    if fmt == "pct":
        dif, txt = "Atual - Anterior", 'FORMAT(ABS(Dif) * 100, "0.0") & " p.p."'
    elif fmt == "dias":
        dif, txt = "Atual - Anterior", 'FORMAT(ABS(Dif), "0.0") & " d"'
    else:
        dif, txt = "DIVIDE(Atual - Anterior, Anterior)", 'FORMAT(ABS(Dif), "0.0%")'
    r.append((f"{nome} variação", "Ano anterior", "texto", f'''VAR Atual = [{nome}]
VAR Anterior = [{aa}]
VAR Dif = {dif}
RETURN
	IF(
		ISBLANK(Anterior) || ISBLANK(Atual),
		"sem ano anterior",
		IF(Dif >= 0, "▲ ", "▼ ") & {txt} & " {rot}"
	)''', f"Variação de {nome} em texto, para o cartão."))
    return r


# ------------------------------------------------------------------ relatório
lit = lambda v: {"expr": {"Literal": {"Value": v}}}
txt = lambda s: lit("'" + s.replace("'", "''") + "'")
cor = lambda h: {"solid": {"color": lit(f"'{h}'")}}


def campo(c):
    """'Tabela[Coluna]' vira coluna; nome simples vira medida."""
    if c.endswith("]"):
        t, n = c[:-1].split("[")
        return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": n}}, "queryRef": f"{t}.{n}", "nativeQueryRef": n}
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Medidas"}}, "Property": c}}, "queryRef": f"_Medidas.{c}", "nativeQueryRef": c}


def visual(tipo, x, y, w, h, papeis, titulo=None, objs=None, ordem=None, cont=None, filtro=None):
    cs = {p: {"projections": [dict(campo(c), **({"active": True} if p in ("Category", "Rows") and i == 0 else {})) for i, c in enumerate(l)]} for p, l in papeis.items()}
    v = {"visualType": tipo, "query": {"queryState": cs}, "drillFilterOtherVisuals": True}
    if ordem:
        v["query"]["sortDefinition"] = {"sort": [{"field": campo(ordem[0])["field"], "direction": ordem[1]}], "isDefaultSort": False}
    if objs:
        v["objects"] = objs
    co = dict(cont or {})
    if titulo:
        co["title"] = [{"properties": {"show": lit("true"), "text": txt(titulo)}}]
    if co:
        v["visualContainerObjects"] = co
    return {"position": {"x": x, "y": y, "z": 0, "width": w, "height": h}, "visual": v}


def texto(x, y, w, h, s, tam, negrito=False, c="#1B2433"):
    est = {"fontFamily": "Segoe UI", "fontSize": f"{tam}pt", "color": c}
    if negrito:
        est["fontWeight"] = "bold"
    return {"position": {"x": x, "y": y, "z": 0, "width": w, "height": h}, "visual": {
        "visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": s, "textStyle": est}]}]}}]},
        "visualContainerObjects": SEM_MOLDURA, "drillFilterOtherVisuals": True}}


SEM_MOLDURA = {k: [{"properties": {"show": lit("false")}}] for k in ("background", "border", "dropShadow")}
EIXO = {"valueAxis": [{"properties": {"show": lit("true"), "showAxisTitle": lit("false")}}], "categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}],
        "labels": [{"properties": {"show": lit("false")}}]}
ROT = {"categoryAxis": [{"properties": {"showAxisTitle": lit("false")}}]}


def pinta(base, cores):
    return dict(base, dataPoint=[{"properties": {"fill": cor(h)}, "selector": {"metadata": f"_Medidas.{m}"}} for m, h in cores.items()])


def segmentador(x, w, coluna, titulo, padrao=None):
    o = {"data": [{"properties": {"mode": txt("Dropdown")}}], "header": [{"properties": {"show": lit("true"), "text": txt(titulo)}}]}
    if padrao:
        t, n = coluna[:-1].split("[")
        o["general"] = [{"properties": {"filter": {"filter": {"Version": 2, "From": [{"Name": "t", "Entity": t, "Type": 0}], "Where": [{"Condition": {"In": {
            "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": n}}], "Values": [[{"Literal": {"Value": padrao}}]]}}}]}}}}]
    return visual("slicer", x, 64, w, 66, {"Values": [coluna]}, objs=o)


def cartoes(lista):
    n, w = len(lista), (1240 - 12 * (len(lista) - 1)) / len(lista)
    r = []
    for i, (m, rot, var) in enumerate(lista):
        x = 20 + i * (w + 12)
        lab = {"categoryLabels": [{"properties": {"show": lit("false")}}], "labels": [{"properties": {"fontSize": lit("20D")}}]}
        r.append(visual("card", x, 138, w, 72, {"Values": [m]}, rot, lab))
        if var:
            fraco = {"categoryLabels": [{"properties": {"show": lit("false")}}], "labels": [{"properties": {"fontSize": lit("9D"), "color": cor("#566074")}}]}
            r.append(visual("card", x, 210, w, 28, {"Values": [var]}, None, fraco, cont=dict(SEM_MOLDURA, title=[{"properties": {"show": lit("false")}}])))
    return r


def grava(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")


def projeto(slug, nome, titulo, sub, tabelas, relacoes, medidas, paginas):
    base = RAIZ / "powerbi" / slug
    if base.exists():
        shutil.rmtree(base)
    sm, rp = base / f"{nome}.SemanticModel", base / f"{nome}.Report"
    plat = lambda t: {"$schema": ESQ + "gitIntegration/platformProperties/2.0.0/schema.json", "metadata": {"type": t, "displayName": nome}, "config": {"version": "2.0", "logicalId": str(ident(slug, t))}}
    grava(base / f"{nome}.pbip", {"$schema": ESQ + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0", "artifacts": [{"report": {"path": f"{nome}.Report"}}], "settings": {"enableAutoRecovery": True}})
    # modelo
    grava(sm / ".platform", plat("SemanticModel"))
    grava(sm / "definition.pbism", {"$schema": ESQ + "item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2", "settings": {}})
    d = sm / "definition"
    grava(d / "database.tmdl", "database\n\tcompatibilityLevel: 1601\n")
    todas = ["_Medidas", "dCalendario"] + [t[0] for t in tabelas]
    grava(d / "model.tmdl", "model Model\n\tculture: pt-BR\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n\tsourceQueryCulture: pt-BR\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "\n".join(f"ref table {q(t)}" for t in todas) + "\n")
    grava(d / "expressions.tmdl", f'/// Pasta pública dos CSVs. Troque aqui para usar uma cópia sua dos dados.\nexpression UrlBase = "{URL}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\tlineageTag: {ident(slug, "UrlBase")}\n')
    grava(d / "relationships.tmdl", "\n".join(f"relationship {ident(slug, a, b)}\n" + ("" if at else "\tisActive: false\n") + f"\tfromColumn: {a}\n\ttoColumn: {b}\n" for a, b, at in relacoes))
    grava(d / "tables/_Medidas.tmdl", tabela_tmdl(slug, "_Medidas", [("Vazia", "string", {"oculta": 1})], "let\n\tFonte = #table(type table [Vazia = text], {})\nin\n\tFonte", medidas))
    grava(d / "tables/dCalendario.tmdl", tabela_tmdl(slug, "dCalendario", CAL_COLS, CAL_M, data=True))
    for n, cols, extras, m in tabelas:
        grava(d / f"tables/{n}.tmdl", tabela_tmdl(slug, n, cols + [(e[0], e[1], *e[3:]) for e in extras], m or m_csv(slug, n, cols, extras)))
    # relatório
    grava(rp / ".platform", plat("Report"))
    grava(rp / "definition.pbir", {"$schema": ESQ + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0", "datasetReference": {"byPath": {"path": f"../{nome}.SemanticModel"}}})
    r = rp / "definition"
    grava(r / "version.json", {"$schema": ESQ + "item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    grava(r / "report.json", {"$schema": ESQ + "item/report/definition/report/1.3.0/schema.json", "themeCollection": {
        "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.61", "type": "SharedResources"}, "customTheme": {"name": "tema-portfolio.json", "reportVersionAtImport": "5.61", "type": "RegisteredResources"}},
        "layoutOptimization": "None", "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "tema-portfolio.json", "path": "tema-portfolio.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
    for orig, dest in (("tema-portfolio.json", "RegisteredResources/tema-portfolio.json"), ("base/CY24SU10.json", "SharedResources/BaseThemes/CY24SU10.json")):
        (rp / "StaticResources" / dest).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / "powerbi/tema" / orig, rp / "StaticResources" / dest)
    ids = []
    for i, (pn, vis, livres) in enumerate(paginas):
        pid = ident(slug, "pag", str(i)).hex[:20]
        ids.append(pid)
        vis = [texto(12, 4, 1000, 36, titulo if i == 0 else f"{titulo.split(':')[0]}: {pn.lower()}", 17, True), texto(12, 36, 1200, 26, sub, 10, c="#566074")] + vis
        nomes = [ident(slug, pn, str(k)).hex[:20] for k in range(len(vis))]
        pag = {"$schema": ESQ + "item/report/definition/page/1.4.0/schema.json", "name": pid, "displayName": pn, "displayOption": "FitToPage", "height": 720, "width": 1280}
        if livres:  # visuais que não respondem ao segmentador de ano (posição, não período)
            ano = next(k for k, v in enumerate(vis) if v["visual"]["visualType"] == "slicer")
            pag["visualInteractions"] = [{"source": nomes[ano], "target": nomes[k], "type": "NoFilter"} for k, v in enumerate(vis) if v["visual"]["visualType"] in livres]
        grava(r / f"pages/{pid}/page.json", pag)
        for k, v in enumerate(vis):
            v["position"].update(z=k * 1000, tabOrder=k * 1000)
            grava(r / f"pages/{pid}/visuals/{nomes[k]}/visual.json", {"$schema": ESQ + "item/report/definition/visualContainer/2.0.0/schema.json", "name": nomes[k], **v})
    grava(r / "pages/pages.json", {"$schema": ESQ + "item/report/definition/pagesMetadata/1.0.0/schema.json", "pageOrder": ids, "activePageName": ids[0]})
    print("powerbi/" + slug)


OC = {"oculta": 1}
A, B, C1, C2 = (20, 250, 700, 226), (732, 250, 528, 226), (20, 486, 700, 226), (732, 486, 528, 226)
ANO = lambda x=20, w=200: segmentador(x, w, "dCalendario[Ano]", "Ano", "2026L")
MESC = "dCalendario[Mês]"

# --------------------------------------------------------------- Gestão ágil
dias = lambda a, b: f"if [{a}] = null or [{b}] = null then null else Duration.Days([{b}] - [{a}])"
ST = '{"Backlog", "Em desenvolvimento", "Homologação"}'
projeto("gestao-agil", "GestaoAgil", "Gestão ágil: onde o tempo das demandas é gasto", "Fluxo de quatro times de tecnologia, da entrada do pedido à entrega. Dados fictícios.",
    [("dTimes", [("time_id", "int64", OC), ("time", "string"), ("pessoas", "int64")], [], None),
     ("fDemandas", [("demanda_id", "string"), ("time_id", "int64", OC), ("tipo", "string"), ("area_solicitante", "string"), ("prioridade", "string"), ("pontos", "int64"), ("status", "string"),
                    ("data_entrada", "dateTime"), ("data_inicio", "dateTime"), ("data_homologacao", "dateTime"), ("data_conclusao", "dateTime"), ("data_prazo", "dateTime")],
      [("lead_time", "int64", dias("data_entrada", "data_conclusao"), OC), ("cycle_time", "int64", dias("data_inicio", "data_conclusao"), OC), ("dias_fila", "int64", dias("data_entrada", "data_inicio"), OC),
       ("dias_desenvolvimento", "int64", dias("data_inicio", "data_homologacao"), OC), ("dias_homologacao", "int64", dias("data_homologacao", "data_conclusao"), OC),
       ("no_prazo", "int64", "if [data_conclusao] = null then null else if [data_conclusao] <= [data_prazo] then 1 else 0", OC)], None)],
    [("fDemandas.time_id", "dTimes.time_id", 1), ("fDemandas.data_conclusao", "dCalendario.Data", 1), ("fDemandas.data_entrada", "dCalendario.Data", 0)],
    [("Demandas entregues", "Vazão", "int", 'CALCULATE(COUNTROWS(fDemandas), fDemandas[status] = "Concluído")', "Demandas concluídas, pela data de conclusão."), *vs("Demandas entregues", "int"),
     ("Demandas que entraram", "Vazão", "int", "CALCULATE(COUNTROWS(fDemandas), USERELATIONSHIP(fDemandas[data_entrada], dCalendario[Data]))", "Demandas pela data de entrada, usando a relação inativa."),
     ("Demandas abertas", "Vazão", "int", f"CALCULATE(COUNTROWS(fDemandas), fDemandas[status] IN {ST}, REMOVEFILTERS(dCalendario))", "Posição em 30/11/2026: ignora o filtro de período."),
     ("Lead time mediano", "Tempo", "dias", "MEDIAN(fDemandas[lead_time])", "Dias entre a entrada e a entrega. Mediana, para não distorcer com casos extremos."), *vs("Lead time mediano", "dias"),
     ("Cycle time mediano", "Tempo", "dias", "MEDIAN(fDemandas[cycle_time])", "Dias entre o início do desenvolvimento e a entrega."), *vs("Cycle time mediano", "dias"),
     ("Dias em fila", "Tempo", "dec", "AVERAGE(fDemandas[dias_fila])", "Média de dias esperando para começar."), ("Dias em desenvolvimento", "Tempo", "dec", "AVERAGE(fDemandas[dias_desenvolvimento])", "Média de dias em desenvolvimento."),
     ("Dias em homologação", "Tempo", "dec", "AVERAGE(fDemandas[dias_homologacao])", "Média de dias em homologação."),
     ("Entregas no prazo", "Prazo", "pct", "DIVIDE(SUM(fDemandas[no_prazo]), [Demandas entregues])", "Entregas concluídas até a data prometida."), *vs("Entregas no prazo", "pct"),
     ("Idade em dias", "Prazo", "int", f'''CALCULATE(
	MAXX(fDemandas, DATEDIFF(fDemandas[data_entrada], DATE(2026, 11, 30), DAY)),
	fDemandas[status] IN {ST},
	REMOVEFILTERS(dCalendario)
)''', "Dias desde a entrada, só para demandas abertas."),
     ("Dias até o prazo", "Prazo", "int", f'''CALCULATE(
	MINX(fDemandas, DATEDIFF(DATE(2026, 11, 30), fDemandas[data_prazo], DAY)),
	fDemandas[status] IN {ST},
	REMOVEFILTERS(dCalendario)
)''', "Negativo indica atraso. Só para demandas abertas.")],
    [("Visão geral", [ANO(), segmentador(232, 240, "dTimes[time]", "Time"), segmentador(484, 200, "fDemandas[prioridade]", "Prioridade"),
        *cartoes([("Demandas entregues", "Demandas entregues", "Demandas entregues variação"), ("Lead time mediano", "Lead time mediano", "Lead time mediano variação"), ("Cycle time mediano", "Cycle time mediano", "Cycle time mediano variação"), ("Entregas no prazo", "Entregas no prazo", "Entregas no prazo variação"), ("Demandas abertas", "Demandas abertas em 30/11/2026", None)]),
        visual("lineChart", *A, {"Category": [MESC], "Y": ["Lead time mediano", "Lead time mediano AA"]}, "Lead time mediano por mês de entrega", pinta(EIXO, {"Lead time mediano": "#1F5FBF", "Lead time mediano AA": CINZA})),
        visual("barChart", *B, {"Category": ["dTimes[time]"], "Y": ["Dias em fila", "Dias em desenvolvimento", "Dias em homologação"]}, "Onde o tempo é gasto em cada time (média de dias)", pinta(ROT, {"Dias em fila": CINZA, "Dias em desenvolvimento": "#1F5FBF", "Dias em homologação": "#D75827"})),
        visual("clusteredColumnChart", *C1, {"Category": [MESC], "Y": ["Demandas que entraram", "Demandas entregues"]}, "Demandas que entraram e que foram entregues", pinta(EIXO, {"Demandas que entraram": CINZA, "Demandas entregues": "#1F5FBF"})),
        visual("clusteredBarChart", *C2, {"Category": ["fDemandas[tipo]"], "Y": ["Demandas entregues"]}, "Entregas por tipo de demanda", ROT, ("Demandas entregues", "Descending"))], ()),
     ("Demandas abertas", [segmentador(20, 240, "dTimes[time]", "Time"), segmentador(272, 200, "fDemandas[prioridade]", "Prioridade"),
        visual("tableEx", 20, 142, 1240, 564, {"Values": ["fDemandas[demanda_id]", "dTimes[time]", "fDemandas[tipo]", "fDemandas[area_solicitante]", "fDemandas[prioridade]", "fDemandas[status]", "Idade em dias", "Dias até o prazo"]}, "Demandas abertas, da mais antiga para a mais nova", None, ("Idade em dias", "Descending"))], ())])

# ----------------------------------------------------------------- Comercial
projeto("comercial", "Comercial", "Comercial: crescimento com ou sem margem", "Receita, meta e margem de uma empresa fictícia de produtos para casa. Dados fictícios.",
    [("dProdutos", [("produto_id", "int64", OC), ("produto", "string"), ("categoria", "string"), ("preco_lista", "double")], [], None),
     ("dRegioes", [("regiao_id", "int64", OC), ("regiao", "string")], [], None),
     ("fVendas", [("venda_id", "int64", OC), ("data", "dateTime"), ("produto_id", "int64", OC), ("regiao_id", "int64", OC), ("canal", "string"), ("pedidos", "int64", OC), ("quantidade", "int64", OC), ("receita", "double", OC), ("desconto", "double", OC), ("custo", "double", OC)], [], None),
     ("fMetas", [("data", "dateTime"), ("regiao_id", "int64", OC), ("meta_receita", "double", OC)], [], None)],
    [("fVendas.produto_id", "dProdutos.produto_id", 1), ("fVendas.regiao_id", "dRegioes.regiao_id", 1), ("fVendas.data", "dCalendario.Data", 1), ("fMetas.regiao_id", "dRegioes.regiao_id", 1), ("fMetas.data", "dCalendario.Data", 1)],
    [("Receita", "Vendas", "reais", "SUM(fVendas[receita])", "Receita líquida de desconto."), *vs("Receita", "reais"),
     ("Unidades", "Vendas", "int", "SUM(fVendas[quantidade])", "Unidades vendidas."),
     ("Ticket médio", "Vendas", "reais", "DIVIDE([Receita], SUM(fVendas[pedidos]))", "Receita por pedido."), *vs("Ticket médio", "reais"),
     ("Margem bruta", "Margem", "pct", "DIVIDE([Receita] - SUM(fVendas[custo]), [Receita])", "Receita menos custo, dividida pela receita."), *vs("Margem bruta", "pct"),
     ("Desconto médio", "Margem", "pct", "DIVIDE(SUM(fVendas[desconto]), [Receita] + SUM(fVendas[desconto]))", "Desconto sobre o preço de lista."), *vs("Desconto médio", "pct"),
     ("Meta", "Meta", "reais", '''IF(
	ISCROSSFILTERED(dProdutos[produto_id]) || ISFILTERED(fVendas[canal]),
	BLANK(),
	SUM(fMetas[meta_receita])
)''', "A meta existe por mês e região. Fica em branco quando há filtro de produto, categoria ou canal."),
     ("Atingimento da meta", "Meta", "pct", "IF(NOT ISBLANK([Meta]), DIVIDE([Receita], [Meta]))", "Receita dividida pela meta."), *vs("Atingimento da meta", "pct")],
    [("Visão geral", [ANO(), segmentador(232, 200, "dRegioes[regiao]", "Região"), segmentador(444, 200, "fVendas[canal]", "Canal"), segmentador(656, 200, "dProdutos[categoria]", "Categoria"),
        *cartoes([(m, m, m + " variação") for m in ("Receita", "Atingimento da meta", "Margem bruta", "Desconto médio", "Ticket médio")]),
        visual("clusteredColumnChart", *A, {"Category": [MESC], "Y": ["Receita", "Meta"]}, "Receita mensal e meta", pinta(EIXO, {"Receita": "#1F5FBF", "Meta": CINZA})),
        visual("clusteredBarChart", *B, {"Category": ["dRegioes[regiao]"], "Y": ["Atingimento da meta"]}, "Atingimento da meta por região", ROT, ("Atingimento da meta", "Descending")),
        visual("lineChart", *C1, {"Category": [MESC], "Series": ["fVendas[canal]"], "Y": ["Margem bruta"]}, "Margem bruta por canal", EIXO),
        visual("clusteredBarChart", *C2, {"Category": ["dProdutos[categoria]"], "Y": ["Receita"]}, "Receita por categoria", ROT, ("Receita", "Descending"))], ()),
     ("Produtos", [ANO(), segmentador(232, 200, "dRegioes[regiao]", "Região"), segmentador(444, 200, "fVendas[canal]", "Canal"),
        visual("tableEx", 20, 142, 1240, 564, {"Values": ["dProdutos[produto]", "dProdutos[categoria]", "Unidades", "Receita", "Receita variação", "Desconto médio", "Margem bruta"]}, "Produtos por receita", None, ("Receita", "Descending"))], ())])

# ---------------------------------------------------------------- Financeiro
projeto("financeiro", "Financeiro", "Financeiro: orçado x realizado até o EBITDA", "Por que o resultado ficou acima ou abaixo do orçamento e qual conta causou o desvio. Dados fictícios.",
    [("dContas", [("conta_id", "int64", OC), ("conta", "string", {"ordem": "conta_id"}), ("grupo", "string", {"ordem": "ordem_grupo"}), ("ordem_grupo", "int64", OC), ("sinal", "int64", OC)], [], None),
     ("dUnidades", [("unidade_id", "int64", OC), ("unidade", "string")], [], None),
     ("fLancamentos", [("data", "dateTime"), ("unidade_id", "int64", OC), ("conta_id", "int64", OC), ("orcado", "double", OC), ("realizado", "double", OC)], [], None)],
    [("fLancamentos.conta_id", "dContas.conta_id", 1), ("fLancamentos.unidade_id", "dUnidades.unidade_id", 1), ("fLancamentos.data", "dCalendario.Data", 1)],
    [("Realizado", "Base", "reais", "SUMX(fLancamentos, fLancamentos[realizado] * RELATED(dContas[sinal]))", "Realizado com sinal: contas redutoras entram negativas."),
     ("Orçado", "Base", "reais", "SUMX(fLancamentos, fLancamentos[orcado] * RELATED(dContas[sinal]))", "Orçado com sinal: contas redutoras entram negativas."),
     ("Desvio", "Base", "reais", "[Realizado] - [Orçado]", "Positivo é sempre favorável ao resultado."), ("Desvio %", "Base", "pct", "DIVIDE([Desvio], ABS([Orçado]))", "Desvio em relação ao orçado."),
     ("Receita líquida", "Resultado", "reais", "CALCULATE([Realizado], dContas[ordem_grupo] <= 2)", "Receita bruta menos deduções."), *vs("Receita líquida", "reais"),
     ("EBITDA", "Resultado", "reais", "CALCULATE([Realizado], REMOVEFILTERS(dContas))", "Soma de todas as contas do demonstrativo."), *vs("EBITDA", "reais"),
     ("EBITDA orçado", "Resultado", "reais", "CALCULATE([Orçado], REMOVEFILTERS(dContas))", "EBITDA previsto no orçamento."),
     ("EBITDA vs. orçado", "Resultado", "reais", "[EBITDA] - [EBITDA orçado]", "Diferença entre o EBITDA realizado e o orçado."),
     ("EBITDA vs. orçado variação", "Resultado", "texto", '''VAR Dif = DIVIDE([EBITDA vs. orçado], [EBITDA orçado])
RETURN
	IF(Dif >= 0, "▲ ", "▼ ") & FORMAT(ABS(Dif), "0.0%") & " vs. orçado"''', "Desvio do EBITDA em texto, para o cartão."),
     ("Margem EBITDA", "Resultado", "pct", "DIVIDE([EBITDA], [Receita líquida])", "EBITDA dividido pela receita líquida."), *vs("Margem EBITDA", "pct"),
     ("Despesas sobre receita", "Resultado", "pct", 'DIVIDE(-CALCULATE([Realizado], dContas[grupo] = "Despesas"), [Receita líquida])', "Peso das despesas na receita líquida."), *vs("Despesas sobre receita", "pct"),
     ("Custos e despesas: desvio", "Base", "reais", "CALCULATE([Desvio], KEEPFILTERS(dContas[ordem_grupo] >= 3))", "Negativo significa gasto acima do orçado.")],
    [("Visão geral", [ANO(), segmentador(232, 200, "dCalendario[Trimestre]", "Trimestre"), segmentador(444, 200, "dUnidades[unidade]", "Unidade"),
        *cartoes([("Receita líquida", "Receita líquida", "Receita líquida variação"), ("EBITDA", "EBITDA", "EBITDA variação"), ("Margem EBITDA", "Margem EBITDA", "Margem EBITDA variação"), ("EBITDA vs. orçado", "EBITDA vs. orçado", "EBITDA vs. orçado variação"), ("Despesas sobre receita", "Despesas sobre receita líquida", "Despesas sobre receita variação")]),
        visual("waterfallChart", *A, {"Category": ["dContas[grupo]"], "Y": ["Desvio"]}, "Desvio do orçamento por grupo, até o EBITDA", dict(ROT, sentimentColors=[{"properties": {"increaseFill": cor("#0B8569"), "decreaseFill": cor("#D75827"), "totalFill": cor("#1F5FBF")}}]), ("dContas[grupo]", "Ascending")),
        visual("clusteredBarChart", *B, {"Category": ["dContas[conta]"], "Y": ["Custos e despesas: desvio"]}, "Desvio por conta (negativo = gasto acima do orçado)", ROT, ("Custos e despesas: desvio", "Ascending")),
        visual("clusteredColumnChart", 20, 486, 1240, 226, {"Category": [MESC], "Y": ["EBITDA", "EBITDA orçado"]}, "EBITDA mensal, realizado e orçado", pinta(EIXO, {"EBITDA": "#1F5FBF", "EBITDA orçado": CINZA}))], ()),
     ("Demonstrativo", [ANO(), segmentador(232, 200, "dCalendario[Trimestre]", "Trimestre"), segmentador(444, 200, "dUnidades[unidade]", "Unidade"),
        visual("pivotTable", 20, 142, 1240, 564, {"Rows": ["dContas[grupo]", "dContas[conta]"], "Values": ["Orçado", "Realizado", "Desvio", "Desvio %"]}, "Demonstrativo de resultado (o total é o EBITDA)")], ())])

# ------------------------------------------------------------------ Operação
TURNOS = 'let\n\tFonte = #table(type table [turno = text, ordem = Int64.Type], {{"Manhã", 1}, {"Tarde", 2}, {"Noite", 3}})\nin\n\tFonte'
projeto("operacao", "Operacao", "Operação: quanto a fábrica perde e por quê", "OEE e paradas de quatro linhas de produção. Dados fictícios.",
    [("dLinhas", [("linha_id", "int64", OC), ("linha", "string"), ("processo", "string"), ("pecas_hora_ideal", "int64")], [], None),
     ("dMotivos", [("motivo_id", "int64", OC), ("motivo", "string"), ("categoria", "string")], [], None),
     ("dTurnos", [("turno", "string", {"ordem": "ordem"}), ("ordem", "int64", OC)], [], TURNOS),
     ("fProducao", [("data", "dateTime"), ("linha_id", "int64", OC), ("turno", "string", OC), ("min_planejados", "int64", OC), ("min_parada", "int64", OC), ("pecas_produzidas", "int64", OC), ("pecas_boas", "int64", OC)], [], None),
     ("fParadas", [("data", "dateTime"), ("linha_id", "int64", OC), ("turno", "string", OC), ("motivo_id", "int64", OC), ("minutos", "int64", OC)], [], None)],
    [(f"{f}.{a}", b, 1) for f in ("fProducao", "fParadas") for a, b in (("linha_id", "dLinhas.linha_id"), ("turno", "dTurnos.turno"), ("data", "dCalendario.Data"))] + [("fParadas.motivo_id", "dMotivos.motivo_id", 1)],
    [("Peças boas", "Produção", "int", "SUM(fProducao[pecas_boas])", "Peças aprovadas na qualidade."), ("Peças produzidas", "Produção", "int", "SUM(fProducao[pecas_produzidas])", "Total de peças, com refugo."),
     ("Capacidade planejada", "Produção", "int", "SUMX(fProducao, DIVIDE(fProducao[min_planejados], 60) * RELATED(dLinhas[pecas_hora_ideal]))", "Peças possíveis no tempo planejado, no ritmo ideal."),
     ("Capacidade em operação", "Produção", "int", "SUMX(fProducao, DIVIDE(fProducao[min_planejados] - fProducao[min_parada], 60) * RELATED(dLinhas[pecas_hora_ideal]))", "Peças possíveis no tempo em que a linha rodou."),
     ("Disponibilidade", "OEE", "pct", "DIVIDE([Capacidade em operação], [Capacidade planejada])", "Ponderada pela capacidade, para que os três fatores multiplicados deem o OEE."), *vs("Disponibilidade", "pct"),
     ("Performance", "OEE", "pct", "DIVIDE([Peças produzidas], [Capacidade em operação])", "Ritmo real sobre o ritmo ideal."), *vs("Performance", "pct"),
     ("Qualidade", "OEE", "pct", "DIVIDE([Peças boas], [Peças produzidas])", "Peças boas sobre o total produzido."), *vs("Qualidade", "pct"),
     ("OEE", "OEE", "pct", "[Disponibilidade] * [Performance] * [Qualidade]", "Eficiência global do equipamento."), *vs("OEE", "pct"),
     ("Meta de OEE", "OEE", "pct", "0.75", "Meta única para todas as linhas."),
     ("Horas paradas", "Paradas", "horas", "DIVIDE(SUM(fParadas[minutos]), 60)", "Tempo total de parada."), *vs("Horas paradas", "horas"),
     ("Setup por turno", "Paradas", "dec", 'DIVIDE(CALCULATE(SUM(fParadas[minutos]), dMotivos[motivo] = "Setup"), COUNTROWS(fProducao))', "Minutos médios de setup por turno trabalhado."),
     ("Refugo", "OEE", "pct", "1 - [Qualidade]", "Parcela das peças que não passou na qualidade.")],
    [("Visão geral", [ANO(), segmentador(232, 200, "dLinhas[linha]", "Linha"), segmentador(444, 200, "dTurnos[turno]", "Turno"),
        *cartoes([(m, m, m + " variação") for m in ("OEE", "Disponibilidade", "Performance", "Qualidade", "Horas paradas")]),
        visual("lineChart", *A, {"Category": [MESC], "Y": ["OEE", "OEE AA", "Meta de OEE"]}, "OEE mensal, ano anterior e meta", pinta(EIXO, {"OEE": "#1F5FBF", "OEE AA": CINZA, "Meta de OEE": "#1B2433"})),
        visual("clusteredBarChart", *B, {"Category": ["dMotivos[motivo]"], "Y": ["Horas paradas"]}, "Horas paradas por motivo", ROT, ("Horas paradas", "Descending")),
        visual("clusteredBarChart", *C1, {"Category": ["dLinhas[linha]"], "Y": ["OEE", "OEE AA"]}, "OEE por linha", pinta(ROT, {"OEE": "#1F5FBF", "OEE AA": CINZA}), ("dLinhas[linha]", "Ascending")),
        visual("pivotTable", *C2, {"Rows": ["dLinhas[linha]"], "Columns": ["dTurnos[turno]"], "Values": ["OEE"]}, "OEE por linha e turno")], ()),
     ("Linhas", [ANO(), segmentador(232, 200, "dTurnos[turno]", "Turno"),
        visual("tableEx", 20, 142, 1240, 564, {"Values": ["dLinhas[linha]", "dLinhas[processo]", "Peças boas", "Disponibilidade", "Performance", "Refugo", "OEE", "Setup por turno"]}, "Resumo por linha", None, ("dLinhas[linha]", "Ascending"))], ())])
