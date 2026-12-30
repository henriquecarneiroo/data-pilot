# Data Pilot - Painel de Vendas

Projeto final do Bootcamp Santander Dados com Python e IA (DIO).

O **Data Pilot** é uma aplicação em Python com dois menus:

1. **Painel de vendas** - cards de receita total, pedidos concluídos, ticket
   médio, clientes únicos, taxa de cancelamento e receita média por cliente,
   com filtro por categoria e gráficos de receita por mês, top cidades,
   receita por categoria/canal e top produtos (usando Streamlit + Plotly);
2. **Chatbot** - você pergunta em português e um agente de IA
   responde com as métricas que o código calculou. O próprio modelo escolhe
   qual função chamar (*tool calling* pelo OpenRouter).

A regra principal se baseia em: **o Python calcula, a IA só explica.** O
modelo só escolhe a ferramenta e redige a resposta com o valor devolvido.

## Prints

![Painel de vendas](docs/screenshots/painel.png)

![Conversa com os dados](docs/screenshots/conversa.png)

## Dados utilizados

A base é o `data/sales.csv` que contém 500 pedidos de uma loja em 2025, com as colunas
`pedido_id, data, produto, categoria, cliente_id, cidade, canal, quantidade,
preco_unitario, status`. O arquivo bruto possui dados faltantes e ruídos que devem ser
removidos para melhorar a qualidade da análise.

> Nota de origem: o link do repositório base e do `sales.csv` original não
> estava disponível na plataforma nem nas descrições das aulas. A base usada
> aqui é a compartilhada por um colega no fórum do bootcamp
> gerada a partir dos dados mostrados nas aulas e adotada por outros alunos
> para concluir o desafio. A estrutura de colunas e as regras de limpeza são
> exatamente as do enunciado.

## Como o projeto é organizado

```text
data-pilot/
├── app.py                      # interface Streamlit
├── data/
│   ├── sales.csv               # base bruta
│   └── sales_clean.csv         # base limpa e formatada
├── docs/screenshots/           # prints do painel e da conversa
├── scripts/
│   └── preparar_dados.py       # gera o sales_clean.csv a partir da base bruta
├── src/data_pilot/
│   ├── dados.py                # leitura e limpeza com pandas
│   ├── metricas.py             # uma função por pergunta de negócio
│   ├── ferramentas.py          # descrição das ferramentas p/ o modelo
│   └── agente.py               # tool calling com o OpenRouter
├── tests/                      # testes de limpeza, métricas e do agente
├── .env.example                # modelo das variáveis de ambiente
├── pyproject.toml              # dependências
└── requirements.txt            # dependências
```

O fluxo é em camadas:
**dados → limpeza → métricas → painel/chat**. O painel e o chat usam as
mesmas funções de `metricas.py`.

### Preparação dos dados

Com o pandas, foram padronizados textos e o status,
convertidos datas descartando as inválidas,
convertidos quantidade e preço para número,
removidos linhas e pedidos duplicados
e criados as colunas `mes` e `receita = quantidade * preco_unitario`.
O arquivo limpo é salvo com `;` como separador e vírgula como decimal, e lido do mesmo jeito.

### Métricas (`metricas.py`)

Uma função por pergunta de negócio, sempre sobre os pedidos concluídos:
receita total, total de pedidos, ticket médio, clientes únicos, taxa de
cancelamento, receita por mês, receita por categoria, receita por canal e
top produtos/cidades. Todas aceitam filtro opcional por categoria.

## Ferramentas que o modelo pode chamar

Cada função de métrica vira uma ferramenta descrita com nome, descrição e
parâmetros em `ferramentas.py`. A descrição diz quando usar e quando não
confundir com outra parecida. É ela que guia a escolha do modelo.

| Ferramenta                  | Responde                            | Parâmetros                              |
| --------------------------- | ----------------------------------- | --------------------------------------- |
| `receita_total`             | Quanto faturamos?                   | `categoria?`                            |
| `total_pedidos`             | Quantos pedidos concluídos?         | `categoria?`                            |
| `ticket_medio`              | Valor médio por pedido              | `categoria?`                            |
| `clientes_unicos`           | Quantos clientes compraram?         | `categoria?`                            |
| `taxa_cancelamento`         | % de pedidos cancelados             | `categoria?`                            |
| `receita_por_mes`           | Evolução mensal da receita          | `categoria?`                            |
| `receita_por_categoria`     | Qual categoria vende mais?          | —                                       |
| `receita_por_canal`         | Qual canal vende mais?              | `categoria?`                            |
| `top_produtos`              | Produtos de maior receita           | `limite?`, `categoria?`                 |
| `top_cidades`               | Cidades de maior receita            | `limite?`, `categoria?`                 |
| `receita_media_por_cliente` | Quanto cada cliente vale no período | `categoria?`                            |
| `receita_por_periodo`       | Receita entre duas datas            | `data_inicio`, `data_fim`, `categoria?` |

O chat mostra, em cada resposta, quais ferramentas o modelo chamou e o que
elas devolveram.

## Melhorias escolhidas

1. **Métrica nova**: `receita_media_por_cliente`;
2. **Gráfico novo**: top 5 cidades por receita, além de receita por categoria/canal e tabela de top produtos;
3. **Intenção nova com parâmetro**: `receita_por_periodo`, para perguntas como “quanto faturamos em março de 2025?”;
4. **Portfólio**: este README, com prints do painel e de uma conversa respondida.

## Como instalar e rodar

Pré-requisito: Python 3.11+.

### Com uv

```bash
uv sync
uv run python scripts/preparar_dados.py
uv run streamlit run app.py
```

### Com pip e venv

```bash
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python scripts/preparar_dados.py
streamlit run app.py
```

Rode sempre com `streamlit run app.py`, não como um script Python comum.
O painel funciona sem uma chave de API pro modelo, só o chatbot que precisa do OpenRouter.

## Configurar o chat via OpenRouter

1. Crie uma conta em [openrouter.ai](https://openrouter.ai) e gere uma
   chave de API;
2. Copie o `.env.example` para `.env`
3. Cole a chave em `OPENROUTER_API_KEY` e mantenha
   `OPENROUTER_MODEL=openrouter/free`;
4. Reinicie o app e abra o menu **Chatbot**.

O modelo gratuito tem limite de uso e varia de
velocidade, então uma resposta pode falhar às vezes, tente de novo.
Se trocar de modelo, confira no OpenRouter se ele suporta chamada de ferramentas.

Perguntas para testar: “Qual foi a receita total?”, “Qual o ticket médio de
Eletrônicos?”, “Quais são as 5 cidades que mais vendem?”, “Quanto
faturamos em março de 2025?”, “Qual a receita média por cliente?”.

## Testes

```bash
python -m pytest -q
```

Os testes cobrem a limpeza (data inválida, duplicado, status), as métricas
sobre pedidos concluídos, o despacho das ferramentas e o fluxo de
*tool calling* com um cliente falso (sem internet e sem chave).

## Decisões que valem registrar

* **Cancelados fora da receita**: o enunciado manda calcular sobre pedidos
  concluídos, então a limpeza mantém os cancelados na base, mas nenhuma métrica de receita os inclui.

* **Datas inválidas são descartadas na limpeza**: não são convertidas para
  `NaT`, para não vazarem para agrupamentos por mês.

* **Ferramentas com parâmetros desde o início**: permite responder
  perguntas específicas sem mandar a base inteira para o modelo.

* **Sem contexto gigante no prompt**: o modelo recebe só a pergunta e a
  lista de ferramentas; os números voltam como resultado de ferramenta,
  um recorte por vez.
