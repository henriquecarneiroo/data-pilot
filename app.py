from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from data_pilot import metricas
from data_pilot.agente import ErroAgente, responder
from data_pilot.dados import carregar_dados
from data_pilot.ferramentas import formatar_brl

load_dotenv(Path(__file__).resolve().parent / ".env")

st.set_page_config(page_title="Data Pilot", layout="wide")


@st.cache_data
def _dados() -> pd.DataFrame:
    return carregar_dados()


df = _dados()
categorias = sorted(df["categoria"].unique())

menu = st.sidebar.radio("Menu", ["Painel", "Chatbot"])


def mostrar_painel() -> None:
    st.title("Data Pilot - Painel de vendas")
    st.caption(
        f"Base limpa com {len(df)} pedidos de {df['data'].min():%d/%m/%Y} a "
        f"{df['data'].max():%d/%m/%Y}. Filtre por categoria e os cards e "
        "os gráficos são recalculados."
    )

    escolha = st.selectbox("Categoria", ["Todas"] + categorias)
    categoria = None if escolha == "Todas" else escolha
    resumo = metricas.resumo(df, categoria)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Receita total", formatar_brl(resumo["receita_total"]))
    col2.metric("Pedidos concluídos", f"{resumo['total_pedidos']}")
    col3.metric("Ticket médio", formatar_brl(resumo["ticket_medio"]))
    col4.metric("Clientes únicos", f"{resumo['clientes_unicos']}")

    col5, col6 = st.columns(2)
    col5.metric(
        "Taxa de cancelamento",
        f"{resumo['taxa_cancelamento']:.2f}%".replace(".", ","),
    )
    col6.metric(
        "Receita média por cliente",
        formatar_brl(resumo["receita_media_por_cliente"]),
        help="Melhoria do projeto: receita concluída dividida pelos clientes.",
    )

    st.subheader("Receita por mês")
    mensal = pd.DataFrame(metricas.receita_por_mes(df, categoria))
    figura_mes = px.bar(
        mensal,
        x="mes",
        y="receita",
        text_auto=".2s",
        labels={"mes": "Mês", "receita": "Receita (R$)"},
        hover_data={"pedidos": True},
    )
    figura_mes.update_layout(xaxis_title=None, yaxis_tickprefix="R$ ")
    st.plotly_chart(figura_mes, width="stretch")

    st.subheader("Top 5 cidades por receita")
    cidades = pd.DataFrame(metricas.top_cidades(df, limite=5, categoria=categoria))
    figura_cidades = px.bar(
        cidades.sort_values("receita"),
        x="receita",
        y="cidade",
        orientation="h",
        text_auto=".2s",
        labels={"receita": "Receita (R$)", "cidade": ""},
        hover_data={"pedidos": True},
    )
    figura_cidades.update_layout(xaxis_tickprefix="R$ ")
    st.plotly_chart(figura_cidades, width="stretch")

    coluna_categoria, coluna_canal = st.columns(2)
    with coluna_categoria:
        st.subheader("Receita por categoria")
        por_categoria = pd.DataFrame(metricas.receita_por_categoria(df))
        st.plotly_chart(
            px.bar(
                por_categoria,
                x="categoria",
                y="receita",
                text_auto=".2s",
                labels={"categoria": "", "receita": "Receita (R$)"},
                hover_data={"pedidos": True},
            ),
            width="stretch",
        )
    with coluna_canal:
        st.subheader("Receita por canal")
        por_canal = pd.DataFrame(metricas.receita_por_canal(df, categoria))
        st.plotly_chart(
            px.bar(
                por_canal,
                x="canal",
                y="receita",
                text_auto=".2s",
                labels={"canal": "", "receita": "Receita (R$)"},
                hover_data={"pedidos": True},
            ),
            width="stretch",
        )

    st.subheader("Top 5 produtos por receita")
    produtos = pd.DataFrame(metricas.top_produtos(df, limite=5, categoria=categoria))
    produtos["receita_formatada"] = produtos["receita"].map(formatar_brl)
    st.dataframe(
        produtos[["produto", "receita_formatada", "pedidos"]].rename(
            columns={
                "produto": "Produto",
                "receita_formatada": "Receita",
                "pedidos": "Pedidos concluídos",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    with st.expander("Ver tabela mensal e amostra da base limpa"):
        st.dataframe(mensal, width="stretch", hide_index=True)
        st.dataframe(df.head(20), width="stretch", hide_index=True)


PERGUNTAS_SUGERIDAS = [
    "Qual foi a receita total?",
    "Qual o ticket médio de Eletrônicos?",
    "Quais são as 5 cidades que mais vendem?",
    "Quanto faturamos em março de 2025?",
    "Qual a receita média por cliente?",
    "Qual a taxa de cancelamento?",
]


def _processar_pergunta(pergunta: str) -> None:
    historico = st.session_state.setdefault("historico", [])
    historico.append({"role": "user", "content": pergunta})
    try:
        resultado = responder(pergunta, df, historico[:-1])
        historico.append(
            {
                "role": "assistant",
                "content": resultado["resposta"],
                "ferramentas": resultado["ferramentas_usadas"],
            }
        )
    except ErroAgente as erro:
        historico.append({"role": "assistant", "content": f"{erro}", "ferramentas": []})


def mostrar_chat() -> None:
    st.title("Chatbot")
    st.caption(
        "Pergunte em português. O modelo escolhe sozinho qual função de "
        "métrica chamar."
    )

    if not os.getenv("OPENROUTER_API_KEY", "").strip():
        st.warning(
            "Falta a chave do OpenRouter: copie `.env.example` para `.env`, "
            "cole a sua chave em `OPENROUTER_API_KEY` e reinicie o app. "
            "O painel funciona sem a chave, mas o chatbot precisa dela."
        )

    st.write("Perguntas para testar:")
    colunas = st.columns(3)
    for indice, sugestao in enumerate(PERGUNTAS_SUGERIDAS):
        if colunas[indice % 3].button(sugestao, width="stretch"):
            st.session_state["pergunta_pendente"] = sugestao

    historico = st.session_state.setdefault("historico", [])
    for item in historico:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
            if item.get("ferramentas"):
                with st.expander("Ferramentas chamadas pelo modelo"):
                    st.json(item["ferramentas"])

    if historico and st.button("Limpar conversa"):
        st.session_state["historico"] = []
        st.rerun()

    pergunta = st.chat_input("Ex.: qual foi a receita de Móveis em 2025?")
    if st.session_state.get("pergunta_pendente"):
        pergunta = st.session_state.pop("pergunta_pendente")
    if pergunta:
        with st.spinner("Consultando os dados..."):
            _processar_pergunta(pergunta)
        st.rerun()


if menu == "Painel":
    mostrar_painel()
else:
    mostrar_chat()
