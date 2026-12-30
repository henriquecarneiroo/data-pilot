"""Teste do fluxo de tool calling sem chamar o OpenRouter de verdade.

Um cliente falso imita o modelo: primeiro pede a ferramenta ``receita_total``
e, depois de receber o resultado calculado em Python, formula a resposta.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from data_pilot import agente  # noqa: E402


class _MensagemFalsa:
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls

    def model_dump(self, exclude_none=True):
        return {
            "role": "assistant",
            "content": self.content,
            "tool_calls": [
                {
                    "id": chamada.id,
                    "type": "function",
                    "function": {
                        "name": chamada.function.name,
                        "arguments": chamada.function.arguments,
                    },
                }
                for chamada in (self.tool_calls or [])
            ],
        }


def test_agente_executa_ferramenta_e_responde(monkeypatch):
    chamada = SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(name="receita_total", arguments="{}"),
    )
    respostas = iter(
        [
            SimpleNamespace(choices=[SimpleNamespace(message=_MensagemFalsa(tool_calls=[chamada]))]),
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=_MensagemFalsa(content="A receita total foi R$ 100,00.")
                    )
                ]
            ),
        ]
    )
    cliente_falso = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: next(respostas))
        )
    )
    monkeypatch.setattr(agente, "_cliente", lambda: cliente_falso)

    df = pd.DataFrame(
        [
            {
                "pedido_id": "PED-1",
                "data": pd.Timestamp("2025-01-10"),
                "categoria": "Acessórios",
                "cliente_id": "CLI-1",
                "cidade": "Recife",
                "status": "concluido",
                "receita": 100.00,
            }
        ]
    )
    resultado = agente.responder("Qual foi a receita total?", df)

    assert resultado["resposta"] == "A receita total foi R$ 100,00."
    assert resultado["ferramentas_usadas"][0]["nome"] == "receita_total"
    assert resultado["ferramentas_usadas"][0]["resultado"]["valor"] == 100.00
