import csv
import json
from pathlib import Path

import httpx
import pytest

from app.agente import intencao, jev
from app.agente.intencao import Decisao
from app.config import config
from scripts import avaliar_jev

PERGUNTAS_DO_JEV = Path(__file__).resolve().parents[1] / "jev" / "perguntas.csv"


@pytest.fixture
def com_chave(monkeypatch):
    monkeypatch.setattr(config, "jev_api_key", "chave-de-teste")
    monkeypatch.setattr(config, "jev_url", "https://jev.teste/v1/systemone")
    monkeypatch.setattr(config, "jev_modelo", "jev-teste")


def _resposta(opcao="previsao", confianca=0.91):
    return {"model": "jev-teste", "answers": {"intencao": {"type": "choice", "choice": opcao,
                                                         "probabilities": {opcao: 0.9}, "confidence": confianca}}}


def _transporte(status=200, corpo=None, falha=None, pedidos=None):
    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(pedido)
        if falha:
            raise falha("falhou", request=pedido)
        if isinstance(corpo, str):
            return httpx.Response(status, text=corpo)
        return httpx.Response(status, json=_resposta() if corpo is None else corpo)

    return httpx.MockTransport(responder)


def test_criterios_cobrem_todas_as_opcoes_do_sistema():
    assert set(jev.CRITERIOS) == set(intencao.OPCOES)
    assert all(len(descricao) > 20 for descricao in jev.CRITERIOS.values())


def test_pedido_leva_so_a_mensagem_e_as_opcoes(com_chave):
    pedido = jev.montar_pedido("Quantos passageiros amanhã?")
    assert pedido["model"] == "jev-teste"
    assert pedido["state"] == {"mensagem": "Quantos passageiros amanhã?"}
    pergunta = pedido["questions"]["intencao"]
    assert pergunta["type"] == "choice"
    assert "`mensagem`" in pergunta["instructions"]
    assert pergunta["criteria"] is jev.CRITERIOS


def test_decidir_envia_a_chave_e_le_a_escolha(com_chave):
    pedidos = []
    decisao = jev.decidir("Quantos passageiros amanhã?", _transporte(pedidos=pedidos))
    assert decisao == Decisao("previsao", 0.91)
    enviado = pedidos[0]
    assert str(enviado.url) == "https://jev.teste/v1/systemone"
    assert enviado.headers["Authorization"] == "Bearer chave-de-teste"
    assert json.loads(enviado.content)["state"] == {"mensagem": "Quantos passageiros amanhã?"}


def test_sem_chave_nao_chama_o_servico(monkeypatch):
    monkeypatch.setattr(config, "jev_api_key", "")
    pedidos = []
    assert jev.disponivel() is False
    with pytest.raises(jev.JevIndisponivel, match="JEV_API_KEY"):
        jev.decidir("oi", _transporte(pedidos=pedidos))
    assert pedidos == []


@pytest.mark.parametrize(
    ("status", "mensagem"),
    [(401, "recusada"), (422, "formato do pedido"), (429, "Limite"), (529, "sobrecarregado"), (500, "erro 500")],
)
def test_erros_http_viram_jev_indisponivel(com_chave, status, mensagem):
    with pytest.raises(jev.JevIndisponivel, match=mensagem):
        jev.decidir("oi", _transporte(status=status, corpo={"detail": "x"}))


@pytest.mark.parametrize("falha", [httpx.ConnectError, httpx.ReadTimeout])
def test_sem_conexao_vira_jev_indisponivel(com_chave, falha):
    with pytest.raises(jev.JevIndisponivel, match="Sem conexão"):
        jev.decidir("oi", _transporte(falha=falha))


@pytest.mark.parametrize(
    "corpo",
    ["isto não é json", {"answers": {}}, {"answers": {"intencao": {"choice": "previsao"}}},
     {"answers": {"intencao": {"choice": "previsao", "confidence": "alta"}}}],
)
def test_resposta_em_formato_inesperado(com_chave, corpo):
    with pytest.raises(jev.JevIndisponivel, match="formato inesperado"):
        jev.decidir("oi", _transporte(corpo=corpo))


def test_opcao_fora_do_cardapio_e_recusada(com_chave):
    with pytest.raises(jev.JevIndisponivel, match="desconhecida"):
        jev.decidir("oi", _transporte(corpo=_resposta(opcao="apagar_tudo")))


def test_confianca_fica_entre_zero_e_um():
    assert jev.ler_resposta(_resposta(confianca=1.7)).confianca == 1.0
    assert jev.ler_resposta(_resposta(confianca=-0.2)).confianca == 0.0


def test_perguntas_do_jev_estao_no_formato_do_projeto():
    with PERGUNTAS_DO_JEV.open(encoding="utf-8") as arquivo:
        perguntas = list(csv.DictReader(arquivo))
    assert 30 <= len(perguntas) <= 50
    assert {p["opcao_esperada"] for p in perguntas} == set(intencao.OPCOES)
    assert len({p["pergunta"] for p in perguntas}) == len(perguntas)


def test_avaliacao_compara_jev_regras_e_rota_final():
    perguntas = [
        {"pergunta": "Quantos passageiros amanhã?", "opcao_esperada": "previsao"},
        {"pergunta": "Qual a previsão do tempo para sábado?", "opcao_esperada": "fora_do_escopo"},
    ]
    respostas = {"Quantos passageiros amanhã?": Decisao("previsao", 0.9),
                 "Qual a previsão do tempo para sábado?": Decisao("consulta", 0.1)}
    linhas = avaliar_jev.avaliar(perguntas, respostas.__getitem__)
    assert [linha["jev"] for linha in linhas] == ["previsao", "consulta"]
    assert [linha["rota"] for linha in linhas] == ["previsao", "fora_do_escopo"]
    texto = "\n".join(avaliar_jev.resumo(linhas))
    assert "Jev sozinho:         1/2 (50%)" in texto
    assert "Rota final do chat:  2/2 (100%)" in texto
    assert "Qual a previsão do tempo para sábado? | esperada: fora_do_escopo | Jev: consulta (0.10)" in texto
