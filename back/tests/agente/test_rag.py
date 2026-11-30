import joblib
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer

from app.db import vetorial

_HASH = HashingVectorizer(n_features=256, strip_accents="unicode", alternate_sign=False)


def codificador_falso(textos: list[str]) -> np.ndarray:
    return _HASH.transform(textos).toarray().astype(np.float32)


def test_divide_em_trechos_sem_passar_do_tamanho():
    texto = "\n\n".join(["parágrafo " + "x" * 300] * 10)
    trechos = vetorial.dividir(texto, tamanho=900)
    assert len(trechos) > 1
    assert all(len(t) <= 900 for t in trechos)


def test_acha_o_documento_pelo_assunto(tmp_path):
    (tmp_path / "decreto_atrasos.md").write_text(
        "Art. 3º O descumprimento de horário por mais de 15 minutos gera notificação à operadora.",
        encoding="utf-8",
    )
    (tmp_path / "manual_tarifas.txt").write_text(
        "A tarifa de integração é cobrada uma vez a cada duas horas no cartão.", encoding="utf-8"
    )
    (tmp_path / "corrompido.pdf").write_bytes(b"%PDF")
    indice = vetorial.construir(tmp_path, codificador_falso)
    assert {t.documento for t in indice.trechos} == {"decreto_atrasos.md", "manual_tarifas.txt"}

    achados = indice.buscar("descumprimento de horário da operadora")
    assert achados[0].documento == "decreto_atrasos.md"


def test_nota_junta_sentido_e_letras(tmp_path):
    (tmp_path / "a.txt").write_text("frota reserva em dias de pico", encoding="utf-8")
    indice = vetorial.construir(tmp_path, codificador_falso)
    nota = indice.notas("frota reserva em dias de pico")[0]
    assert abs(nota - 1.0) < 1e-5


def test_erro_de_digitacao_ainda_acha_pelas_letras(tmp_path):
    (tmp_path / "frota.md").write_text("A frota reserva fica na garagem.", encoding="utf-8")
    (tmp_path / "tarifa.md").write_text("A tarifa sobe uma vez por ano.", encoding="utf-8")
    indice = vetorial.construir(tmp_path, codificador_falso)
    assert indice.buscar("frota reseva", minimo=0.0)[0].documento == "frota.md"


def test_sem_documentos_nao_acha_nada(tmp_path):
    assert vetorial.construir(tmp_path / "nao_existe", codificador_falso).buscar("qualquer coisa") == []


def test_consulta_vazia_nao_acha_nada(tmp_path):
    (tmp_path / "a.txt").write_text("frota reserva", encoding="utf-8")
    assert vetorial.construir(tmp_path, codificador_falso).buscar("   ") == []


def test_indice_salvo_e_carregado(tmp_path):
    (tmp_path / "a.txt").write_text("frota reserva em dias de pico", encoding="utf-8")
    arquivo = tmp_path / "indice.joblib"
    vetorial.salvar(vetorial.construir(tmp_path, codificador_falso), arquivo)
    assert vetorial.carregar(arquivo).buscar("frota reserva")[0].documento == "a.txt"


def test_indice_antigo_so_tfidf_e_descartado(tmp_path):
    arquivo = tmp_path / "indice.joblib"
    joblib.dump({"vetorizador": "TF-IDF de palavras", "matriz": None}, arquivo)
    assert vetorial.carregar(arquivo) is None


DECRETO = """# Regulamento de horários

Dispõe sobre o cumprimento dos horários das linhas municipais e as penalidades aplicáveis às operadoras.

Art. 12. O descumprimento do horário programado sujeita a operadora a multa.

§ 1º A multa é de 50 UFM por viagem.

Art. 13. A reincidência dobra o valor da penalidade.
"""


def test_divide_um_trecho_por_artigo():
    partes = vetorial.dividir_por_artigo(DECRETO)
    assert [ref for ref, _ in partes] == ["", "Art. 12", "Art. 13"]
    assert "§ 1º" in partes[1][1]
    assert partes[0][1].startswith("Dispõe")


def test_sem_artigos_volta_ao_corte_por_tamanho():
    assert vetorial.dividir_por_artigo("um texto qualquer\n\noutro parágrafo") == [
        ("", "um texto qualquer\n\noutro parágrafo")]


def test_trecho_sabe_citar_a_fonte(tmp_path):
    (tmp_path / "horarios.md").write_text(DECRETO, encoding="utf-8")
    trechos = vetorial.ler_documentos(tmp_path)
    assert [t.fonte for t in trechos] == [
        "Regulamento de horários", "Regulamento de horários, Art. 12", "Regulamento de horários, Art. 13"]
    assert trechos[1].para_busca.startswith("Regulamento de horários\nArt. 12")


def test_le_pdf(tmp_path):
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    pdf.multi_cell(0, 6, "Decreto de frota\n\nArt. 30. A frota reserva deve ser de 10% da frota operante.")
    pdf.output(str(tmp_path / "decreto.pdf"))
    trechos = vetorial.ler_documentos(tmp_path)
    assert [t.fonte for t in trechos] == ["Decreto de frota, Art. 30"]
    assert "frota reserva" in trechos[0].texto
