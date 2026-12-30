"""Camada do agente: conversa com o modelo pelo OpenRouter.

O fluxo é o padrão de *tool calling*, sem framework de agentes:

1. mandamos a pergunta + a lista de ferramentas;
2. o modelo responde pedindo uma ferramenta (ou já responde direto);
3. executamos a ferramenta em Python e devolvemos o resultado;
4. repetimos até o modelo formular a resposta final em português.

A regra que segura tudo: **o Python calcula, a IA só explica**. Por isso o
modelo pode ser o gratuito (``openrouter/free``) sem inventar número.
"""

from __future__ import annotations

import json
import os

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

from data_pilot.dados import RAIZ
from data_pilot.ferramentas import FERRAMENTAS, executar_ferramenta

load_dotenv(RAIZ / ".env")

MODELO_PADRAO = "openrouter/free"
MAX_RODADAS = 5

PROMPT_SISTEMA = """Você é o Data Pilot, um assistente que responde perguntas sobre as vendas de uma loja em português brasileiro.

Regras obrigatórias:
- Para qualquer número (receita, pedidos, médias, taxas, rankings, períodos), chame a ferramenta correspondente antes de responder. Nunca calcule, estime ou responda um valor sem ter chamado a ferramenta.
- Use somente os valores devolvidos pelas ferramentas. Se a ferramenta retornar erro, corrija os argumentos e tente de novo.
- Responda de forma curta e direta, citando o recorte usado (categoria e/ou período) e que a base são os pedidos concluídos, exceto na taxa de cancelamento.
- Formate valores em reais no padrão brasileiro, com ponto separando milhares e vírgula nos centavos. Não use valores de exemplo.
- Se a pergunta estiver fora do alcance das ferramentas, diga o que você consegue responder em vez de inventar."""

class ErroAgente(Exception):
    """Erro amigável para mostrar no chat (chave ausente, limite, rede...)."""


def _cliente() -> OpenAI:
    chave = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not chave:
        raise ErroAgente(
            "A chave do OpenRouter não foi encontrada. Copie o `.env.example` "
            "para `.env`, cole a sua chave em `OPENROUTER_API_KEY` e reinicie o app."
        )
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=chave)


def responder(pergunta: str, df: pd.DataFrame, historico: list[dict] | None = None) -> dict:
    """Responde uma pergunta usando as ferramentas sobre o DataFrame limpo.

    Devolve ``{"resposta": str, "ferramentas_usadas": [...]}``. A lista de
    ferramentas usadas é exibida no painel como evidência de qual cálculo
    sustentou a resposta.
    """
    cliente = _cliente()
    modelo = os.getenv("OPENROUTER_MODEL", MODELO_PADRAO).strip() or MODELO_PADRAO

    mensagens: list[dict] = [{"role": "system", "content": PROMPT_SISTEMA}]
    for item in (historico or [])[-6:]:
        if item.get("role") in {"user", "assistant"} and item.get("content"):
            mensagens.append({"role": item["role"], "content": item["content"]})
    mensagens.append({"role": "user", "content": pergunta})

    ferramentas_usadas: list[dict] = []
    tentativas_sem_ferramenta = 0

    for _ in range(MAX_RODADAS):
        try:
            conclusao = cliente.chat.completions.create(
                model=modelo,
                messages=mensagens,
                tools=FERRAMENTAS,
                tool_choice="auto",
                temperature=0,
            )
        except Exception as erro:  # limite do modelo gratuito, rede, chave inválida...
            raise ErroAgente(
                "O modelo não respondeu agora (o gratuito tem limite de uso e "
                f"varia de velocidade). Tente de novo em instantes. Detalhe: {erro}"
            ) from erro

        mensagem = conclusao.choices[0].message

        if not mensagem.tool_calls:
            if not ferramentas_usadas and tentativas_sem_ferramenta < 2:
                # O modelo tentou responder sem calcular: devolve e manda
                # chamar a ferramenta em vez de mostrar número inventado.
                tentativas_sem_ferramenta += 1
                mensagens.append(mensagem.model_dump(exclude_none=True))
                mensagens.append(
                    {
                        "role": "user",
                        "content": (
                            "Você respondeu sem chamar nenhuma ferramenta. "
                            "Chame agora a ferramenta adequada para a pergunta "
                            "original e só responda com o valor que ela devolver."
                        ),
                    }
                )
                continue
            if ferramentas_usadas and mensagem.content:
                return {"resposta": mensagem.content, "ferramentas_usadas": ferramentas_usadas}
            raise ErroAgente(
                "O modelo não chamou a ferramenta de cálculo. "
                "Tente de novo ou reformule a pergunta."
            )

        # Registra o pedido do modelo e executa cada ferramenta pedida.
        mensagens.append(mensagem.model_dump(exclude_none=True))
        for chamada in mensagem.tool_calls:
            nome = chamada.function.name
            resultado = executar_ferramenta(nome, chamada.function.arguments, df)
            ferramentas_usadas.append(
                {"nome": nome, "argumentos": chamada.function.arguments, "resultado": resultado}
            )
            mensagens.append(
                {
                    "role": "tool",
                    "tool_call_id": chamada.id,
                    "content": json.dumps(resultado, ensure_ascii=False),
                }
            )

    raise ErroAgente(
        "O modelo chamou ferramentas demais sem fechar a resposta. "
        "Tente uma pergunta mais direta."
    )
