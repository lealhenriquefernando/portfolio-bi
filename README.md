# Portfólio de BI | Fernando Leal

Quatro dashboards de negócio, cada um em **Power BI** e em **versão web interativa**. Cada BI parte de uma pergunta de gestão e termina em uma recomendação.

**[Abrir o portfólio](https://lealhenriquefernando.github.io/portfolio-bi/)** · [Portfólio de IA](https://lealhenriquefernando.github.io/portfolio-ia/)

> Todos os dados são fictícios e gerados por script. Nenhuma informação vem de empresas ou clientes reais.

## Os quatro BIs

| | Pergunta | O que os dados mostram | Abrir |
|---|---|---|---|
| **Gestão ágil** | Onde o tempo das demandas é gasto? | O limite de trabalho em andamento reduziu o lead time mediano de 34,5 para 18 dias. O próximo gargalo é a homologação. | [Web](https://lealhenriquefernando.github.io/portfolio-bi/web/gestao-agil.html) · [Power BI](powerbi/gestao-agil) |
| **Comercial** | Estamos crescendo com margem? | O e-commerce cresceu 31%, mas o desconto derrubou a margem do canal de 35,6% para 31,5%. | [Web](https://lealhenriquefernando.github.io/portfolio-bi/web/comercial.html) · [Power BI](powerbi/comercial) |
| **Financeiro** | Por que o resultado saiu do orçamento? | O frete ficou 32% acima do orçado desde julho e anulou o ganho de receita. | [Web](https://lealhenriquefernando.github.io/portfolio-bi/web/financeiro.html) · [Power BI](powerbi/financeiro) |
| **Operação** | Quanto a fábrica perde e por quê? | A troca rápida de ferramenta levou o OEE da Linha 3 de 62,3% para 70,4%. | [Web](https://lealhenriquefernando.github.io/portfolio-bi/web/operacao.html) · [Power BI](powerbi/operacao) |

### Telas da versão web

| Gestão ágil | Comercial |
|---|---|
| [![Dashboard de gestão ágil](imagens/gestao-agil.png)](https://lealhenriquefernando.github.io/portfolio-bi/web/gestao-agil.html) | [![Dashboard comercial](imagens/comercial.png)](https://lealhenriquefernando.github.io/portfolio-bi/web/comercial.html) |
| **Financeiro** | **Operação** |
| [![Dashboard financeiro](imagens/financeiro.png)](https://lealhenriquefernando.github.io/portfolio-bi/web/financeiro.html) | [![Dashboard de operação](imagens/operacao.png)](https://lealhenriquefernando.github.io/portfolio-bi/web/operacao.html) |

## Como abrir no Power BI

1. Baixe o repositório em **Code > Download ZIP** e extraia.
2. Abra o arquivo `.pbip` do tema, por exemplo `powerbi/comercial/Comercial.pbip`, em uma versão recente do Power BI Desktop.
3. Clique em **Atualizar**. Se o Power BI pedir credencial, escolha **Anônimo**.

Os dados vêm dos CSVs públicos deste repositório. Para usar uma cópia sua, troque o parâmetro `UrlBase`.

## O que olhar no código

- **Modelo estrela:** fatos e dimensões separados, calendário próprio e chaves ocultas.
- **Relação inativa com `USERELATIONSHIP`:** no BI de gestão ágil, a mesma demanda é contada pela data de entrada e pela data de entrega.
- **Meta que some quando não se aplica:** no BI comercial, a meta existe por região. Ela fica em branco quando há filtro de canal ou categoria, em vez de mostrar um percentual errado.
- **OEE que fecha:** disponibilidade, performance e qualidade são ponderadas pela capacidade, então o produto dos três dá o OEE em qualquer filtro.
- **Medidas documentadas:** cada medida DAX tem descrição e pasta. O modelo está em TMDL e o relatório em PBIR, formatos de texto que permitem revisar mudanças no Git.

## Estrutura

```
index.html      página inicial do portfólio
web/            dashboards em HTML, CSS e JavaScript, sem dependências
powerbi/        um projeto PBIP por tema e o tema visual compartilhado
dados/          CSVs fictícios, em modelo estrela
scripts/        geração dos dados e dos projetos Power BI
imagens/        telas usadas neste README
```

Para rodar a versão web no seu computador: `python -m http.server` na raiz e abra `http://localhost:8000`.
