import pytest

from app.agente import jev, llm, roteador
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


@pytest.fixture
def llm_responde(monkeypatch):
    def programar(resposta):
        def interpretar(mensagem):
            if isinstance(resposta, Exception):
                raise resposta
            return resposta if isinstance(resposta, llm.Leitura) else llm.Leitura(resposta, None)

        monkeypatch.setattr(llm, "disponivel", lambda: True)
        monkeypatch.setattr(llm, "interpretar", interpretar)

    return programar


def test_sem_jev_com_llm_decide_pela_llm(monkeypatch, llm_responde):
    monkeypatch.setattr(jev, "disponivel", lambda: False)
    llm_responde(Decisao("comparacao", 0.9))
    assert roteador.decidir("Agosto foi melhor que julho?") == roteador.Rota(Decisao("comparacao", 0.9), "llm")


def test_llm_falhando_volta_para_as_regras(monkeypatch, llm_responde):
    monkeypatch.setattr(jev, "disponivel", lambda: False)
    llm_responde(llm.LLMIndisponivel("Limite de uso da LLM atingido."))
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem, rota.aviso) == ("previsao", "regras", "Limite de uso da LLM atingido.")


def test_jev_confiante_nem_chama_a_llm(jev_responde, llm_responde):
    jev_responde(Decisao("isolation_forest", 0.8))
    llm_responde(AssertionError("não devia chamar a LLM"))
    assert roteador.decidir(PREVISAO).origem == "jev"


def test_jev_em_duvida_passa_para_a_llm(jev_responde, llm_responde):
    jev_responde(Decisao("dbscan", 0.1))
    llm_responde(Decisao("previsao", 0.9))
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem) == ("previsao", "llm")
    assert "confiança baixa" in rota.aviso


def test_jev_fora_do_ar_passa_para_a_llm(jev_responde, llm_responde):
    jev_responde(jev.JevIndisponivel("Sem conexão com o Jev."))
    llm_responde(Decisao("previsao", 0.9))
    rota = roteador.decidir(PREVISAO)
    assert (rota.origem, rota.aviso) == ("llm", "Sem conexão com o Jev.")


def test_jev_em_duvida_media_chama_a_llm_antes_de_pedir_esclarecimento(jev_responde, llm_responde):
    jev_responde(Decisao("comparacao", 0.4))
    llm_responde(Decisao("previsao", 0.9))
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem, rota.esclarecer) == ("previsao", "llm", False)


def test_jev_em_duvida_e_llm_fora_do_ar_pede_esclarecimento_como_antes(jev_responde, llm_responde):
    jev_responde(Decisao("comparacao", 0.4))
    llm_responde(llm.LLMIndisponivel("Sem conexão com a LLM."))
    rota = roteador.decidir(PREVISAO)
    assert (rota.decisao.opcao, rota.origem, rota.esclarecer) == ("comparacao", "jev", True)


def test_llm_devolve_a_mensagem_corrigida(jev_responde, llm_responde):
    jev_responde(Decisao("conversa", 0.45))
    llm_responde(llm.Leitura(Decisao("consulta", 0.9), "Quantos veículos estavam em operação ontem?"))
    rota = roteador.decidir("Quantos carros estavam na rua ontem?")
    assert (rota.decisao.opcao, rota.mensagem) == ("consulta", "Quantos veículos estavam em operação ontem?")
