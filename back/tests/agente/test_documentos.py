from app.agente import rag
from app.agente.ferramentas import documentos


def test_cita_o_artigo_literalmente(monkeypatch):
    trechos = [{"documento": "h.md", "fonte": "Horários, Art. 12", "texto": "Art. 12. Multa de 50 UFM."},
               {"documento": "h.md", "fonte": "Horários, Art. 13", "texto": "Art. 13. Reincidência dobra."}]
    monkeypatch.setattr(rag, "buscar", lambda consulta: trechos)
    resultado = documentos.buscar_documentos(None, None, "atraso")
    assert "Horários, Art. 12: “Art. 12. Multa de 50 UFM.”" in resultado.texto
    assert "Veja também: Horários, Art. 13." in resultado.texto
    assert resultado.tela["tabela"]["linhas"][0][0] == "Horários, Art. 12"


def test_citacao_longa_e_cortada_numa_palavra():
    citacao = documentos.citar({"fonte": "F", "texto": "palavra " * 100}, tamanho=30)
    assert citacao.endswith("(...)”")
    assert len(citacao) < 50


def test_sem_trechos_avisa(monkeypatch):
    monkeypatch.setattr(rag, "buscar", lambda consulta: [])
    assert "Não encontrei" in documentos.buscar_documentos(None, None, "x").texto
