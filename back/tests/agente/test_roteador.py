import pytest

from app.agente import jev, roteador
from app.agente.intencao import Decisao

PREVISAO = "Quantos passageiros vamos ter na semana que vem?"


@pytest.fixture
def jev_responde(monkeypatch):
    def programar(resposta):
        def decidir(mensagem):
            if isinstance(resposta, Exception):
                raise resposta
            return resposta

        monkeypatch.setattr(jev, "disponivel", lambda: True)
        monkeypatch.setattr(jev, "decidir", decidir)

    return programar


def test_sem_jev_decide_por_regras(monkeypatch):
    monkeypatch.setattr(jev, "disponivel", lambda: False)
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem, rota.esclarecer) == ("previsao", "regras", False)


def test_confianca_alta_segue_o_jev(jev_responde):
    jev_responde(Decisao("isolation_forest", 0.8))
    rota = roteador.decidir(PREVISAO)
    assert rota == roteador.Rota(Decisao("isolation_forest", 0.8), "jev")


def test_confianca_media_com_regras_concordando_executa(jev_responde):
    jev_responde(Decisao("previsao", 0.4))
    assert roteador.decidir(PREVISAO) == roteador.Rota(Decisao("previsao", 0.4), "jev")


def test_confianca_media_discordando_pede_esclarecimento(jev_responde):
    jev_responde(Decisao("comparacao", 0.4))
    rota = roteador.decidir(PREVISAO)
    assert rota.esclarecer is True
    assert rota.decisao.opcao == "comparacao"
    assert "comparar" in roteador.ESCLARECIMENTOS[rota.decisao.opcao]


def test_confianca_baixa_volta_para_as_regras(jev_responde):
    jev_responde(Decisao("comparacao", 0.1))
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem) == ("previsao", "regras")
    assert "confiança baixa" in rota.aviso


def test_conversa_com_confianca_media_nao_pede_esclarecimento(jev_responde):
    jev_responde(Decisao("conversa", 0.4))
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem, rota.esclarecer) == ("previsao", "regras", False)


def test_jev_fora_do_ar_volta_para_as_regras(jev_responde):
    jev_responde(jev.JevIndisponivel("Sem conexão com o Jev."))
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem, rota.aviso) == ("previsao", "regras", "Sem conexão com o Jev.")


def test_todo_esclarecimento_e_de_uma_opcao_com_dados():
    assert set(roteador.ESCLARECIMENTOS) == {"consulta", "comparacao", "isolation_forest", "dbscan", "previsao"}
