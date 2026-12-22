"""Gera os dados fictícios dos quatro BIs do portfólio.

Tudo aqui é simulado: nenhuma linha vem de empresa, cliente ou sistema real.
A semente é fixa, então rodar de novo produz exatamente os mesmos arquivos.

Uso: python scripts/gerar_dados.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1] / "dados"
INICIO, FIM = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-11-30")
MESES = pd.date_range(INICIO, FIM, freq="MS")


def salvar(df: pd.DataFrame, tema: str, nome: str) -> None:
    pasta = RAIZ / tema
    pasta.mkdir(parents=True, exist_ok=True)
    df.to_csv(pasta / f"{nome}.csv", index=False, encoding="utf-8",
              date_format="%Y-%m-%d", lineterminator="\n")
    print(f"{tema}/{nome}.csv: {len(df)} linhas")


# --------------------------------------------------------------- 1. Gestão ágil
def gestao_agil() -> None:
    rng = np.random.default_rng(11)
    times = pd.DataFrame({
        "time_id": [1, 2, 3, 4],
        "time": ["Canais Digitais", "Plataforma de Dados", "Integrações", "Sistemas Internos"],
        "pessoas": [8, 7, 6, 9],
    })
    demanda_mes = {1: 13, 2: 12, 3: 9, 4: 14}
    fator_cycle = {1: 0.85, 2: 1.35, 3: 1.0, 4: 0.95}
    areas = ["Comercial", "Financeiro", "Logística", "Marketing", "RH", "Operações"]
    linhas = []
    for mes in MESES:
        for t, media in demanda_mes.items():
            for _ in range(rng.poisson(media)):
                entrada = mes + pd.Timedelta(days=int(rng.integers(0, mes.days_in_month)))
                tipo = rng.choice(["História", "Melhoria", "Defeito", "Débito técnico"],
                                  p=[.46, .27, .19, .08])
                pontos = int(rng.choice([1, 2, 3, 5, 8, 13], p=[.12, .22, .27, .22, .12, .05]))
                prioridade = rng.choice(["Alta", "Média", "Baixa"], p=[.25, .5, .25])
                # Limite de WIP adotado em mar/2026: a fila encurta aos poucos.
                avanco = np.clip((entrada - pd.Timestamp("2026-02-15")).days / 120, 0, 1)
                fila = rng.gamma(2.2, (11 - 6.5 * avanco))
                fila *= {"Alta": .5, "Média": 1, "Baixa": 1.5}[prioridade]
                execucao = rng.gamma(3, 2.6) * fator_cycle[t] * (.65 + pontos / 9)
                execucao *= 1 - .28 * avanco
                homolog = rng.gamma(2, 3.4 if t == 2 else 1.7) * (1 - .3 * avanco)
                inicio = entrada + pd.Timedelta(days=round(fila))
                em_homolog = inicio + pd.Timedelta(days=max(1, round(execucao)))
                conclusao = em_homolog + pd.Timedelta(days=round(homolog))
                prazo = entrada + pd.Timedelta(days=int({"Alta": 25, "Média": 40, "Baixa": 55}[prioridade]))
                cancelada = rng.random() < .04
                if cancelada and inicio <= FIM:
                    status, inicio, em_homolog, conclusao = "Cancelado", pd.NaT, pd.NaT, pd.NaT
                elif conclusao <= FIM:
                    status = "Concluído"
                elif em_homolog <= FIM:
                    status, conclusao = "Homologação", pd.NaT
                elif inicio <= FIM:
                    status, em_homolog, conclusao = "Em desenvolvimento", pd.NaT, pd.NaT
                else:
                    status, inicio, em_homolog, conclusao = "Backlog", pd.NaT, pd.NaT, pd.NaT
                linhas.append([t, tipo, rng.choice(areas), prioridade, pontos, status,
                               entrada, inicio, em_homolog, conclusao, prazo])
    df = pd.DataFrame(linhas, columns=["time_id", "tipo", "area_solicitante", "prioridade", "pontos",
                                       "status", "data_entrada", "data_inicio", "data_homologacao",
                                       "data_conclusao", "data_prazo"])
    df = df.sort_values(["data_entrada", "time_id"], kind="stable").reset_index(drop=True)
    df.insert(0, "demanda_id", [f"DEM-{i:04d}" for i in range(1, len(df) + 1)])
    salvar(times, "gestao-agil", "dTimes")
    salvar(df, "gestao-agil", "fDemandas")


# ----------------------------------------------------------------- 2. Comercial
def comercial() -> None:
    rng = np.random.default_rng(22)
    produtos = pd.DataFrame([
        (1, "Cafeteira Serra 20", "Cozinha", 389, .60), (2, "Panela Vale 24 cm", "Cozinha", 219, .55),
        (3, "Liquidificador Brisa", "Cozinha", 259, .62), (4, "Jogo de Facas Trilha", "Cozinha", 179, .50),
        (5, "Luminária Aurora", "Decoração", 169, .46), (6, "Tapete Areia 2x3", "Decoração", 549, .54),
        (7, "Espelho Lago", "Decoração", 329, .49), (8, "Cadeira Campo", "Móveis", 459, .63),
        (9, "Mesa Mirante", "Móveis", 1590, .66), (10, "Estante Colina", "Móveis", 890, .64),
        (11, "Furadeira Pico", "Ferramentas", 349, .68), (12, "Kit Chaves Rota", "Ferramentas", 149, .57),
    ], columns=["produto_id", "produto", "categoria", "preco_lista", "custo_pct"])
    regioes = pd.DataFrame({"regiao_id": [1, 2, 3, 4, 5],
                            "regiao": ["Sudeste", "Sul", "Nordeste", "Centro-Oeste", "Norte"]})
    peso_reg = {1: 1.0, 2: .56, 3: .42, 4: .27, 5: .15}
    cresc = {1: .05, 2: .02, 3: .34, 4: .10, 5: .06}
    canais = {"Loja própria": .42, "E-commerce": .33, "Revenda": .25}
    peso_prod = dict(zip(range(1, 13), [1.2, 1.3, 1.1, .9, 1.0, .55, .6, .9, .3, .4, .7, 1.1]))
    sazonal = [.86, .84, .95, .94, 1.10, .98, .97, 1.0, .96, 1.02, 1.38, 1.30]
    vendas, metas, n = [], [], 0
    for mes in MESES:
        anos = (mes.year - 2025) + (mes.month - 1) / 12
        for r in regioes.regiao_id:
            base_meta = 0.0
            for p in produtos.itertuples():
                for canal, pc in canais.items():
                    if canal == "E-commerce":
                        pc *= 1 + .28 * anos
                    esperado = 62 * peso_reg[r] * peso_prod[p.produto_id] * pc * sazonal[mes.month - 1]
                    qtd = int(rng.poisson(esperado * (1 + cresc[r]) ** anos))
                    base_meta += esperado * 1.09 ** anos * p.preco_lista * .93
                    if qtd == 0:
                        continue
                    desconto = rng.normal(.06, .015)
                    if canal == "E-commerce":  # a disputa por preço corrói a margem em 2026
                        desconto += .015 + .10 * np.clip(anos - .9, 0, 1)
                    desconto = float(np.clip(desconto, 0, .3))
                    receita = round(qtd * p.preco_lista * (1 - desconto), 2)
                    pedidos = max(1, int(round(qtd / rng.uniform(1.25, 1.7))))
                    n += 1
                    vendas.append([n, mes, p.produto_id, r, canal, pedidos, qtd, receita,
                                   round(qtd * p.preco_lista * desconto, 2),
                                   round(qtd * p.preco_lista * p.custo_pct * rng.normal(1, .012), 2)])
            metas.append([mes, r, round(base_meta, -3)])
    salvar(produtos.drop(columns="custo_pct"), "comercial", "dProdutos")
    salvar(regioes, "comercial", "dRegioes")
    salvar(pd.DataFrame(vendas, columns=["venda_id", "data", "produto_id", "regiao_id", "canal", "pedidos",
                                         "quantidade", "receita", "desconto", "custo"]), "comercial", "fVendas")
    salvar(pd.DataFrame(metas, columns=["data", "regiao_id", "meta_receita"]), "comercial", "fMetas")


# ---------------------------------------------------------------- 3. Financeiro
def financeiro() -> None:
    rng = np.random.default_rng(33)
    contas = pd.DataFrame([
        (1, "Receita de produtos", "Receita bruta", 1, 1), (2, "Receita de serviços", "Receita bruta", 1, 1),
        (3, "Impostos sobre vendas", "Deduções", 2, -1), (4, "Devoluções", "Deduções", 2, -1),
        (5, "Matéria-prima", "Custos", 3, -1), (6, "Mão de obra direta", "Custos", 3, -1),
        (7, "Fretes e logística", "Despesas", 4, -1), (8, "Pessoal administrativo", "Despesas", 4, -1),
        (9, "Marketing", "Despesas", 4, -1), (10, "Tecnologia", "Despesas", 4, -1),
        (11, "Ocupação", "Despesas", 4, -1),
    ], columns=["conta_id", "conta", "grupo", "ordem_grupo", "sinal"])
    unidades = pd.DataFrame({"unidade_id": [1, 2, 3], "unidade": ["Matriz", "Filial Sul", "Filial Nordeste"]})
    peso = {1: 1.0, 2: .55, 3: .38}
    saz = [.90, .88, .98, .97, 1.04, 1.0, 1.0, 1.02, 1.0, 1.05, 1.12, 1.08]
    pct = {3: .165, 4: .018, 5: .335, 6: .115}
    fixo = {8: 385, 9: 150, 10: 128, 11: 118}
    linhas = []
    for mes in MESES:
        k = (mes.year - 2025) * 12 + mes.month - 1
        for u, pu in peso.items():
            orc_prod = 4300 * pu * saz[mes.month - 1] * 1.007 ** k
            orc_serv = 620 * pu * 1.012 ** k
            real_prod = orc_prod * rng.normal(1.012, .022)
            real_serv = orc_serv * rng.normal(1.03, .035)
            orc_rec, real_rec = orc_prod + orc_serv, real_prod + real_serv
            linhas += [[mes, u, 1, orc_prod, real_prod], [mes, u, 2, orc_serv, real_serv]]
            for c, p in pct.items():
                linhas.append([mes, u, c, orc_rec * p, real_rec * p * rng.normal(1.0, .018)])
            # Frete: reajuste de transportadoras a partir de jul/2026, fora do orçamento.
            choque = 1.0 if mes < pd.Timestamp("2026-07-01") else 1.31
            linhas.append([mes, u, 7, orc_rec * .072, real_rec * .072 * choque * rng.normal(1.0, .025)])
            for c, v in fixo.items():
                orc = v * pu * 1.004 ** k
                desvio = {8: 1.0, 9: .96, 10: 1.03, 11: 1.0}[c]
                linhas.append([mes, u, c, orc, orc * desvio * rng.normal(1, .03)])
    df = pd.DataFrame(linhas, columns=["data", "unidade_id", "conta_id", "orcado", "realizado"])
    df[["orcado", "realizado"]] = (df[["orcado", "realizado"]] * 1000).round(2)
    salvar(contas, "financeiro", "dContas")
    salvar(unidades, "financeiro", "dUnidades")
    salvar(df, "financeiro", "fLancamentos")


# ------------------------------------------------------------------ 4. Operação
def operacao() -> None:
    rng = np.random.default_rng(44)
    linhas_prod = pd.DataFrame({"linha_id": [1, 2, 3, 4],
                                "linha": ["Linha 1", "Linha 2", "Linha 3", "Linha 4"],
                                "processo": ["Estampagem", "Usinagem", "Injeção", "Montagem"],
                                "pecas_hora_ideal": [420, 260, 340, 300]})
    motivos = pd.DataFrame({"motivo_id": [1, 2, 3, 4, 5, 6],
                            "motivo": ["Setup", "Quebra de máquina", "Falta de material",
                                       "Ajuste de processo", "Falta de operador", "Limpeza"],
                            "categoria": ["Planejada", "Não planejada", "Não planejada",
                                          "Não planejada", "Não planejada", "Planejada"]})
    base = {1: 34, 2: 25, 3: 14, 4: 13, 5: 8, 6: 8}  # minutos por turno
    prod, paradas = [], []
    for dia in pd.bdate_range(INICIO, FIM):
        # Troca rápida (SMED) na Linha 3 a partir de jun/2026.
        ganho = np.clip((dia - pd.Timestamp("2026-06-01")).days / 60, 0, 1)
        for ln in linhas_prod.itertuples():
            for turno, ft in (("Manhã", .92), ("Tarde", 1.0), ("Noite", 1.22)):
                total = 0
                for m, mins in base.items():
                    media = mins * ft
                    if ln.linha_id == 3 and m == 1:
                        media *= 2.35 - 1.35 * ganho
                    if ln.linha_id == 2 and m == 2:
                        media *= 1.45
                    v = int(round(rng.gamma(2.2, media / 2.2)))
                    if m in (2, 3, 5) and rng.random() < .35:
                        v = 0
                    if v and total + v <= 400:
                        total += v
                        paradas.append([dia, ln.linha_id, turno, m, v])
                operando = 480 - total
                perf = np.clip(rng.normal({1: .93, 2: .90, 3: .91, 4: .94}[ln.linha_id] - .02 * (ft > 1.1), .025), .7, .995)
                pecas = int(operando / 60 * ln.pecas_hora_ideal * perf)
                refugo = np.clip(rng.normal({1: .018, 2: .026, 3: .034, 4: .014}[ln.linha_id] * ft, .006), .001, .12)
                prod.append([dia, ln.linha_id, turno, 480, total, pecas, int(pecas * (1 - refugo))])
    salvar(linhas_prod, "operacao", "dLinhas")
    salvar(motivos, "operacao", "dMotivos")
    salvar(pd.DataFrame(prod, columns=["data", "linha_id", "turno", "min_planejados", "min_parada",
                                       "pecas_produzidas", "pecas_boas"]), "operacao", "fProducao")
    salvar(pd.DataFrame(paradas, columns=["data", "linha_id", "turno", "motivo_id", "minutos"]),
           "operacao", "fParadas")


if __name__ == "__main__":
    gestao_agil()
    comercial()
    financeiro()
    operacao()
