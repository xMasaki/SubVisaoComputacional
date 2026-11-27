# Aplicação de demonstração
# streamlit run app.py

import cv2
import numpy as np
import streamlit as st

import pipeline


NOMES_CAMPOS = {
    "logradouro": "Logradouro",
    "numero": "Número",
    "complemento": "Complemento (opcional)",
    "bairro": "Bairro",
    "cidade": "Cidade",
    "uf": "UF",
    "cep": "CEP"
}


st.set_page_config(page_title="Extração de Endereço", layout="wide")

st.title("Extração automática de endereço")
st.write(
    "Envie a foto de um comprovante de residência (ENEL, SABESP ou VIVO). "
    "Use apenas documentos sintéticos, sem dados pessoais reais."
)


# 1. Upload da foto
arquivo = st.file_uploader("Foto do comprovante", type=["jpg", "jpeg", "png"])

if arquivo is None:
    st.stop()

# Processa só quando chega um arquivo novo
if st.session_state.get("arquivo") != arquivo.file_id:
    dados = np.frombuffer(arquivo.getvalue(), np.uint8)
    imagem = cv2.imdecode(dados, cv2.IMREAD_COLOR)

    with st.spinner("Processando: perspectiva, pré-processamento e OCR..."):
        st.session_state["resultado"] = pipeline.processar(imagem)

    st.session_state["imagem"] = imagem
    st.session_state["arquivo"] = arquivo.file_id

imagem = st.session_state["imagem"]
resultado = st.session_state["resultado"]


# 2. Imagens
coluna1, coluna2, coluna3 = st.columns(3)

with coluna1:
    st.subheader("Original")
    original = cv2.cvtColor(imagem, cv2.COLOR_BGR2RGB)
    if resultado["cantos"] is not None:
        cv2.polylines(original, [np.int32(resultado["cantos"][[0, 1, 3, 2]])], True, (255, 0, 0), 8)
    st.image(original, width="stretch")

with coluna2:
    st.subheader("Corrigida")
    st.image(cv2.cvtColor(resultado["corrigida"], cv2.COLOR_BGR2RGB), width="stretch")

with coluna3:
    st.subheader("Pré-processada (OCR)")
    st.image(resultado["entrada_ocr"], width="stretch")


# 3. Empresa e formulário
st.divider()

if resultado["empresa"] is None:
    st.error("Empresa não identificada.")
else:
    st.subheader(f"Empresa identificada: {resultado['empresa']}")

st.caption(f"Confiança média do OCR: {resultado['confianca_media']:.1f}")

if resultado["campos_duvidosos"]:
    st.warning("Campos destacados em laranja precisam ser conferidos.")

with st.form("formulario"):

    valores = {}

    for campo in pipeline.CAMPOS:

        extraido = resultado["endereco"][campo]
        confianca = resultado["confiancas"][campo]

        if campo in resultado["campos_duvidosos"]:
            rotulo = f":orange[**⚠ {NOMES_CAMPOS[campo]}** — {resultado['campos_duvidosos'][campo]}]"
        else:
            rotulo = f"{NOMES_CAMPOS[campo]} (confiança {confianca:.0f}%)"

        valores[campo] = st.text_input(rotulo, value=extraido, key=f"{arquivo.file_id}_{campo}")

    confirmado = st.form_submit_button("Confirmar endereço")


# 4. Endereço final confirmado
if confirmado:

    final = {campo: valores[campo].strip() for campo in pipeline.CAMPOS}

    corrigidos = [
        campo for campo in pipeline.CAMPOS
        if final[campo] != resultado["endereco"][campo]
    ]

    erros = pipeline.validar(final)

    if erros:
        for campo, mensagem in erros.items():
            st.error(f"{NOMES_CAMPOS[campo]}: {mensagem}")
    else:
        st.success("Endereço confirmado.")

    saida = {
        "empresa": resultado["empresa"],
        "endereco": final,
        "campos_corrigidos": corrigidos,
        "campos_sinalizados": list(resultado["campos_duvidosos"].keys()),
        "valido": not erros
    }

    st.subheader("Endereço final (JSON)")
    st.json(saida)


with st.expander("Texto reconhecido pelo OCR"):
    st.text(resultado["texto"])
