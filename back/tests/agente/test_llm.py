import json

import httpx
import pytest

from app.agente import llm
from app.agente.intencao import Decisao
from app.config import config


@pytest.fixture
def com_chave(monkeypatch):
    monkeypatch.setattr(config, "llm_api_key", "chave-de-teste")
    monkeypatch.setattr(config, "llm_url", "https://llm.teste/v1/chat/completions")
    monkeypatch.setattr(config, "llm_modelo", "modelo-teste")
    monkeypatch.setattr(llm.time, "sleep", lambda segundos: None)


def _transporte(respostas, pedidos=None):
    fila = list(respostas)

    def responder(pedido: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(pedido)
        atual = fila.pop(0)
        if isinstance(atual, Exception):
            raise atual
        status, conteudo = atual
        corpo = {"choices": [{"message": {"content": conteudo}}]} if status == 200 else {"error": "x"}
        return httpx.Response(status, json=corpo, headers={"retry-after": "0"})

    return httpx.MockTransport(responder)


def test_sem_chave_nao_esta_disponivel():
    assert not llm.disponivel()
    with pytest.raises(llm.LLMIndisponivel, match="LLM_API_KEY"):
        llm.conversar("s", "u")


def test_pedido_leva_modelo_mensagens_e_json(com_chave):
    pedidos = []
    llm.conversar("sistema", "usuario", json_=True, transporte=_transporte([(200, "{}")], pedidos))
    corpo = json.loads(pedidos[0].content)
    assert pedidos[0].headers["Authorization"] == "Bearer chave-de-teste"
    assert corpo["model"] == "modelo-teste"
    assert corpo["messages"] == [{"role": "system", "content": "sistema"}, {"role": "user", "content": "usuario"}]
    assert corpo["response_format"] == {"type": "json_object"}
    assert corpo["temperature"] == 0


@pytest.mark.parametrize(("status", "trecho"), [(401, "recusada"), (404, "LLM_MODELO"), (429, "Limite"),
                                                (500, "erro 500")])
def test_erros_http_viram_llm_indisponivel(com_chave, status, trecho):
    with pytest.raises(llm.LLMIndisponivel, match=trecho):
        llm.conversar("s", "u", transporte=_transporte([(status, "")]))


def test_sem_conexao(com_chave):
    with pytest.raises(llm.LLMIndisponivel, match="conexão"):
        llm.conversar("s", "u", transporte=_transporte([httpx.ConnectError("falhou")]))


def test_resposta_vazia(com_chave):
    with pytest.raises(llm.LLMIndisponivel, match="vazio"):
        llm.conversar("s", "u", transporte=_transporte([(200, "  ")]))


def test_limite_de_uso_espera_e_tenta_de_novo(com_chave):
    resposta = llm.conversar("s", "u", tentativas=3, transporte=_transporte([(429, ""), (200, "ok")]))
    assert resposta == "ok"


def test_rota_lida_do_json(com_chave):
    transporte = _transporte([(200, '{"opcao": "previsao", "confianca": 1.7}')])
    assert llm.rotear("quanta gente amanha?", transporte=transporte) == Decisao("previsao", 1.0)


@pytest.mark.parametrize("conteudo", ['{"opcao": "inventada"}', "não é json", '{"confianca": 0.9}'])
def test_rota_invalida_vira_llm_indisponivel(com_chave, conteudo):
    with pytest.raises(llm.LLMIndisponivel):
        llm.rotear("x", transporte=_transporte([(200, conteudo)]))


def test_cardapio_da_rota_e_o_mesmo_do_jev():
    for opcao in ("consulta", "comparacao", "isolation_forest", "dbscan", "previsao", "conversa", "fora_do_escopo"):
        assert f"- {opcao}:" in llm.ROTEAMENTO


ENTRADA = llm.montar_redacao(
    "Teve algo estranho na linha 04?",
    "O Isolation Forest apontou 3 dias fora do padrão. A linha 04 fez 5.848 viagens.",
    [{"fonte": "Regulamento de horários, Art. 12", "texto": "Multa de 50 UFM por viagem."}],
)


@pytest.mark.parametrize("resposta", [
    "Foram 3 dias fora do padrão na linha 04, com 5848 viagens (Regulamento de horários, Art. 12).",
    "A linha 4 teve 3 dias atípicos; a multa prevista é de 50 UFM por viagem.",
])
def test_conferencia_aceita_o_que_estava_na_entrada(resposta):
    assert llm.conferir(resposta, ENTRADA) is None


def test_conferencia_recusa_numero_inventado():
    assert "150" in llm.conferir("A multa seria de 150 UFM.", ENTRADA)


def test_conferencia_recusa_artigo_inventado():
    assert "artigos" in llm.conferir("Veja o Art. 3 do regulamento.", ENTRADA)


def test_redigir_devolve_o_texto_conferido(com_chave):
    transporte = _transporte([(200, "Foram 3 dias fora do padrão (Regulamento de horários, Art. 12).")])
    texto = llm.redigir("x", "Foram 3 dias.", [{"fonte": "Regulamento de horários, Art. 12", "texto": "t"}],
                        transporte=transporte)
    assert texto.startswith("Foram 3 dias")


def test_redigir_descarta_resposta_com_numero_inventado(com_chave):
    transporte = _transporte([(200, "Foram 7 dias fora do padrão.")])
    with pytest.raises(llm.LLMIndisponivel, match="descartada"):
        llm.redigir("x", "Foram 3 dias.", [], transporte=transporte)


def test_espacos_especiais_viram_espaco_comum(com_chave):
    resposta = llm.conversar("s", "u", transporte=_transporte([(200, "Art.\u202f14 e 10\u00a0%")]))
    assert resposta == "Art. 14 e 10 %"


@pytest.mark.parametrize("resposta", ["For a análise da linha 04, foram 3 dias.", "The line 04 had 3 days."])
def test_conferencia_recusa_texto_em_ingles(resposta):
    assert llm.conferir(resposta, ENTRADA) == "trecho em inglês"


def test_conferencia_aceita_o_verbo_for_em_portugues():
    assert llm.conferir("Se for o caso, foram 3 dias.", ENTRADA) is None


def test_redigir_so_manda_o_artigo_que_sera_citado(com_chave):
    pedidos = []
    trechos = [{"fonte": "Itinerários, Art. 90", "texto": "a"}, {"fonte": "Itinerários, Art. 91", "texto": "b"}]
    llm.redigir("x", "Foram 3 dias.", trechos, transporte=_transporte([(200, "Foram 3 dias.")], pedidos))
    enviado = json.loads(pedidos[0].content)["messages"][1]["content"]
    assert "Art. 90" in enviado and "Art. 91" not in enviado
