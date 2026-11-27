# pip install opencv-python pytesseract numpy
#
# Pipeline de extração de endereço em comprovantes de residência
#
# Aquisição -> Pré-processamento -> Correção de perspectiva
# -> OCR -> Extração das informações -> Decisão

import os
import re
import sys
import unicodedata
from difflib import SequenceMatcher

import cv2
import numpy as np
import pytesseract


# Localizar o Tesseract no Windows
# (no Linux / Streamlit Cloud ele já está no PATH)
possiveis_caminhos = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"
]

for caminho in possiveis_caminhos:
    if os.path.exists(caminho):
        pytesseract.pytesseract.tesseract_cmd = caminho
        break


# Tamanho da imagem corrigida (proporção A4)
largura = 1240
altura = 1754

# Confiança mínima de um campo (mesmo limiar usado em aula)
limiar = 70

CAMPOS = ["logradouro", "numero", "complemento", "bairro", "cidade", "uf", "cep"]

UFS = [
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"
]

# Palavras usadas para identificar cada empresa
PALAVRAS_EMPRESA = {
    "ENEL": ["ENEL", "ENERGIA", "ELETRICA", "KWH", "CONSUMIDORA"],
    "SABESP": ["SABESP", "SANEAMENTO", "AGUA", "ESGOTO", "HIDROMETRO"],
    "VIVO": ["VIVO", "TELEFONICA", "INTERNET", "FIBRA", "TELEFONE"]
}

# Título do bloco que contém o endereço do titular em cada layout
ANCORA_TITULAR = {
    "ENEL": "DADOS DA UNIDADE CONSUMIDORA",
    "SABESP": "DADOS DO IMOVEL",
    "VIVO": "ENDERECO DE INSTALACAO"
}


def normalizar(texto):
    # maiúsculas, sem acento e com traços padronizados
    texto = unicodedata.normalize("NFKD", texto)
    texto = texto.encode("ascii", "ignore").decode("ascii")
    texto = texto.replace("—", "-").replace("–", "-")
    return texto.upper().strip()


# --------------------------------------------------
# Correção de perspectiva
# --------------------------------------------------

def ordenar_cantos(pontos):
    # ordem usada em aula:
    # superior esquerdo, superior direito,
    # inferior esquerdo, inferior direito
    soma = pontos.sum(axis=1)
    diferenca = pontos[:, 1] - pontos[:, 0]

    return np.float32([
        pontos[np.argmin(soma)],
        pontos[np.argmin(diferenca)],
        pontos[np.argmax(diferenca)],
        pontos[np.argmax(soma)]
    ])


def localizar_documento(imagem):
    # Reduz a imagem para a detecção ficar mais rápida
    proporcao = imagem.shape[0] / 800
    pequena = cv2.resize(imagem, (int(imagem.shape[1] / proporcao), 800))

    cinza = cv2.cvtColor(pequena, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(cinza, (5, 5), 0)

    # Bordas: cv2.Canny() destaca os limites do documento
    bordas = cv2.Canny(blur, 50, 150)
    bordas = cv2.dilate(bordas, np.ones((3, 3), np.uint8), iterations=2)

    # Contornos: cv2.findContours() localiza o contorno externo
    contornos, _ = cv2.findContours(
        bordas,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    contornos = sorted(contornos, key=cv2.contourArea, reverse=True)

    area_total = pequena.shape[0] * pequena.shape[1]

    for contorno in contornos[:5]:

        perimetro = cv2.arcLength(contorno, True)
        aproximado = cv2.approxPolyDP(contorno, 0.02 * perimetro, True)

        # O documento é o maior contorno com 4 cantos
        if len(aproximado) == 4 and cv2.contourArea(aproximado) > 0.2 * area_total:
            return ordenar_cantos(aproximado.reshape(4, 2) * proporcao)

    # Se não achou 4 cantos, usa o retângulo mínimo do maior contorno
    if contornos and cv2.contourArea(contornos[0]) > 0.2 * area_total:
        caixa = cv2.boxPoints(cv2.minAreaRect(contornos[0]))
        return ordenar_cantos(caixa * proporcao)

    return None


def corrigir_perspectiva(imagem):
    origem = localizar_documento(imagem)

    if origem is None:
        # documento não encontrado: usa a imagem inteira
        h, w = imagem.shape[:2]
        origem = np.float32([[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1]])

    destino = np.float32([
        [0, 0],
        [largura - 1, 0],
        [0, altura - 1],
        [largura - 1, altura - 1]
    ])

    M = cv2.getPerspectiveTransform(origem, destino)

    corrigida = cv2.warpPerspective(imagem, M, (largura, altura))

    return corrigida, origem


# --------------------------------------------------
# Pré-processamento
# --------------------------------------------------

def preprocessar(imagem):
    cinza = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY)

    # Normalização de iluminação:
    # o fechamento remove o texto e estima o fundo (papel + sombra),
    # depois dividimos a imagem pelo fundo
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (31, 31))
    fundo = cv2.morphologyEx(cinza, cv2.MORPH_CLOSE, kernel)
    normalizada = cv2.divide(cinza, fundo, scale=255)

    # Filtro para reduzir o ruído
    suave = cv2.GaussianBlur(normalizada, (3, 3), 0)

    # Limiarização (Otsu escolhe o limiar automaticamente)
    _, binaria = cv2.threshold(
        suave,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    return binaria


# --------------------------------------------------
# OCR
# --------------------------------------------------

def executar_ocr(imagem):
    if len(imagem.shape) == 3:
        imagem = cv2.cvtColor(imagem, cv2.COLOR_BGR2RGB)

    # Texto completo
    texto = pytesseract.image_to_string(imagem, lang="por")

    # Palavras, posições e confianças
    dados = pytesseract.image_to_data(
        imagem,
        lang="por",
        output_type=pytesseract.Output.DICT
    )

    # Agrupa as palavras por linha, na ordem de leitura do Tesseract
    linhas = {}
    confiancas = []

    for i in range(len(dados["text"])):

        palavra = dados["text"][i].strip()

        if not palavra:
            continue

        confianca = float(dados["conf"][i])

        if confianca < 0:
            continue

        confiancas.append(confianca)

        chave = (dados["block_num"][i], dados["par_num"][i], dados["line_num"][i])

        if chave not in linhas:
            linhas[chave] = []

        linhas[chave].append((palavra, confianca))

    lista_linhas = []

    for palavras in linhas.values():
        lista_linhas.append({
            "texto": " ".join(p for p, c in palavras),
            "palavras": palavras
        })

    media = sum(confiancas) / len(confiancas) if confiancas else 0

    return texto, lista_linhas, media


# --------------------------------------------------
# Identificação da empresa
# --------------------------------------------------

def identificar_empresa(texto):
    texto = normalizar(texto)

    pontos = {}

    for empresa, palavras in PALAVRAS_EMPRESA.items():
        pontos[empresa] = sum(1 for p in palavras if p in texto)

    melhor = max(pontos, key=pontos.get)

    if pontos[melhor] == 0:
        return None

    return melhor


# --------------------------------------------------
# Extração do endereço do titular
# --------------------------------------------------

def encontrar_ancora(linhas, ancora):
    for i, linha in enumerate(linhas):
        texto = normalizar(linha["texto"])
        if ancora in texto or SequenceMatcher(None, texto, ancora).ratio() > 0.8:
            return i
    return None


def valor_rotulo(texto):
    # "Bairro: Centro" -> "Centro"
    if ":" in texto:
        return texto.split(":", 1)[1].strip()
    partes = texto.split(" ", 1)
    return partes[1].strip() if len(partes) > 1 else ""


def separar_logradouro(texto):
    # "Rua das Acácias, 123 - Apto 45" -> logradouro, número, complemento
    resultado = re.match(r"^(.*?)[,\s]+(\d+)\b[\s,\-]*(.*)$", texto)

    if resultado is None:
        return texto.strip(" ,-"), "", ""

    logradouro = resultado.group(1).strip(" ,-")
    numero = resultado.group(2)
    complemento = resultado.group(3).strip(" ,-")

    return logradouro, numero, complemento


def extrair_enel(linhas):
    # Campos com rótulo:
    # Endereço: R. das Acácias, 123 - Apto 45
    # Bairro: ...  /  Cidade/UF: Campinas/SP  /  CEP: 13045-120
    endereco = {}

    for linha in linhas[:8]:
        texto = linha["texto"].replace("—", "-").replace("–", "-")
        rotulo = normalizar(texto)

        if rotulo.startswith("END") and "logradouro" not in endereco:
            logradouro, numero, complemento = separar_logradouro(valor_rotulo(texto))
            endereco["logradouro"] = logradouro
            endereco["numero"] = numero
            endereco["complemento"] = complemento

        elif rotulo.startswith("BAIR") and "bairro" not in endereco:
            endereco["bairro"] = valor_rotulo(texto)

        elif rotulo.startswith("CID") and "cidade" not in endereco:
            valor = valor_rotulo(texto)
            if "/" in valor:
                cidade, uf = valor.rsplit("/", 1)
            else:
                cidade, uf = valor[:-2], valor[-2:]
            endereco["cidade"] = cidade.strip(" -")
            endereco["uf"] = uf.strip()

        elif rotulo.startswith("CEP") and "cep" not in endereco:
            endereco["cep"] = valor_rotulo(texto)
            break

    return endereco


def extrair_sabesp(linhas):
    # Sem rótulos:
    # CLIENTE: NOME
    # RUA DAS ACÁCIAS, 123 APTO 45
    # JARDIM DAS FLORES
    # 13045-120 CAMPINAS - SP
    endereco = {}

    bloco = [l["texto"] for l in linhas[:6] if not normalizar(l["texto"]).startswith("CLIENTE")]

    linha_cep = None
    for i, texto in enumerate(bloco):
        if re.search(r"\d{5}\s*-?\s*\d{3}", texto):
            linha_cep = i
            break

    if bloco:
        logradouro, numero, complemento = separar_logradouro(bloco[0])
        endereco["logradouro"] = logradouro
        endereco["numero"] = numero
        endereco["complemento"] = complemento

    if linha_cep is not None:
        if linha_cep >= 2:
            endereco["bairro"] = bloco[linha_cep - 1].strip()

        texto = bloco[linha_cep].replace("—", "-").replace("–", "-")
        resultado = re.match(r"^\s*(\d{5}\s*-?\s*\d{3})\s*(.*?)[\s\-]+([A-Za-z]{2})\s*$", texto)

        if resultado:
            endereco["cep"] = resultado.group(1)
            endereco["cidade"] = resultado.group(2).strip(" -")
            endereco["uf"] = resultado.group(3)

    return endereco


def extrair_vivo(linhas):
    # Assinante: NOME
    # Rua das Acácias, 123, Apto 45 - Jardim das Flores
    # Campinas - SP - CEP 13045-120
    endereco = {}

    bloco = [l["texto"] for l in linhas[:6] if not normalizar(l["texto"]).startswith("ASSINANTE")]

    for i, texto in enumerate(bloco):
        texto = texto.replace("—", "-").replace("–", "-")

        if "CEP" in normalizar(texto) and "cep" not in endereco:
            resultado = re.match(
                r"^(.*?)[\s\-]+([A-Za-z]{2})[\s\-]+CEP\s*:?\s*(\d{5}\s*-?\s*\d{3})",
                texto
            )
            if resultado:
                endereco["cidade"] = resultado.group(1).strip(" -")
                endereco["uf"] = resultado.group(2)
                endereco["cep"] = resultado.group(3)

            # a linha anterior tem logradouro, número, complemento e bairro
            if i >= 1:
                anterior = bloco[i - 1].replace("—", "-").replace("–", "-")
                if " - " in anterior:
                    rua, bairro = anterior.rsplit(" - ", 1)
                else:
                    rua, bairro = anterior, ""
                logradouro, numero, complemento = separar_logradouro(rua)
                endereco["logradouro"] = logradouro
                endereco["numero"] = numero
                endereco["complemento"] = complemento
                endereco["bairro"] = bairro.strip()
            break

    return endereco


def extrair_endereco(linhas, empresa):
    endereco = {campo: "" for campo in CAMPOS}
    palavras = []

    if empresa is None:
        return endereco, palavras

    # Procura o título do bloco do titular (não usa coordenadas fixas)
    inicio = encontrar_ancora(linhas, ANCORA_TITULAR[empresa])

    if inicio is None:
        return endereco, palavras

    bloco = linhas[inicio + 1:]

    if empresa == "ENEL":
        encontrado = extrair_enel(bloco)
    elif empresa == "SABESP":
        encontrado = extrair_sabesp(bloco)
    else:
        encontrado = extrair_vivo(bloco)

    endereco.update(encontrado)

    # Formata o CEP e a UF
    digitos = re.sub(r"\D", "", endereco["cep"])
    if len(digitos) == 8:
        endereco["cep"] = digitos[:5] + "-" + digitos[5:]
    endereco["uf"] = endereco["uf"].upper()

    for linha in bloco[:8]:
        palavras.extend(linha["palavras"])

    return endereco, palavras


# --------------------------------------------------
# Validação e confiança
# --------------------------------------------------

def validar(endereco):
    erros = {}

    if not re.fullmatch(r"\d{5}-\d{3}", endereco["cep"]):
        erros["cep"] = "CEP fora do formato 00000-000"

    if endereco["uf"] not in UFS:
        erros["uf"] = "UF inválida"

    if not re.search(r"\d", endereco["numero"]):
        erros["numero"] = "Número ausente"

    for campo in ["logradouro", "bairro", "cidade"]:
        if len(endereco[campo]) < 2:
            erros[campo] = "Campo obrigatório vazio"

    return erros


def confianca_campo(valor, palavras):
    # Média das confianças das palavras do OCR que formam o campo
    tokens = re.sub(r"[^A-Z0-9]", " ", normalizar(valor)).split()

    confiancas = []

    for palavra, confianca in palavras:
        partes = re.sub(r"[^A-Z0-9]", " ", normalizar(palavra)).split()
        if any(p in tokens for p in partes):
            confiancas.append(confianca)

    if not confiancas:
        return 0.0

    return sum(confiancas) / len(confiancas)


# --------------------------------------------------
# Pipeline completo
# --------------------------------------------------

def processar(imagem, corrigir=True, usar_preprocessamento=True):
    origem = None
    corrigida = imagem

    if corrigir:
        corrigida, origem = corrigir_perspectiva(imagem)

    entrada_ocr = corrigida

    if usar_preprocessamento:
        entrada_ocr = preprocessar(corrigida)

    texto, linhas, media = executar_ocr(entrada_ocr)

    empresa = identificar_empresa(texto)

    endereco, palavras = extrair_endereco(linhas, empresa)

    erros = validar(endereco)

    # Decisão: campo duvidoso = baixa confiança ou falha na validação
    confiancas = {}
    duvidosos = {}

    for campo in CAMPOS:

        if endereco[campo] == "":
            confiancas[campo] = 0.0
        else:
            confiancas[campo] = round(confianca_campo(endereco[campo], palavras), 1)

        if campo in erros:
            duvidosos[campo] = erros[campo]
        elif endereco[campo] != "" and confiancas[campo] < limiar:
            duvidosos[campo] = f"Confiança baixa ({confiancas[campo]:.0f}%)"

    return {
        "empresa": empresa,
        "endereco": endereco,
        "confiancas": confiancas,
        "campos_duvidosos": duvidosos,
        "texto": texto,
        "confianca_media": round(media, 1),
        "cantos": origem,
        "corrigida": corrigida,
        "entrada_ocr": entrada_ocr
    }


if __name__ == "__main__":

    # Uso: python pipeline.py caminho/da/imagem.jpg
    caminho = sys.argv[1] if len(sys.argv) > 1 else "dataset/development/enel_01.jpg"

    imagem = cv2.imread(caminho)

    if imagem is None:
        raise FileNotFoundError("Imagem não encontrada.")

    resultado = processar(imagem)

    nome = os.path.splitext(caminho)[0]
    cv2.imwrite(nome + "_corrigida.png", resultado["corrigida"])
    cv2.imwrite(nome + "_preprocessada.png", resultado["entrada_ocr"])

    print("=== TEXTO RECONHECIDO ===")
    print(resultado["texto"])

    print("Empresa identificada:", resultado["empresa"])
    print(f"Confiança média do OCR: {resultado['confianca_media']:.1f}")

    print("\n=== ENDEREÇO DO TITULAR ===")
    for campo in CAMPOS:
        aviso = ""
        if campo in resultado["campos_duvidosos"]:
            aviso = "  <-- " + resultado["campos_duvidosos"][campo]
        print(
            f"{campo:12} {resultado['endereco'][campo]:35} "
            f"confiança: {resultado['confiancas'][campo]:5.1f}{aviso}"
        )

    print("\nImagem corrigida salva em:", nome + "_corrigida.png")
