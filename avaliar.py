# Avaliação do pipeline nos conjuntos development e test
#
# Métricas (conforme o escopo):
# - acerto por campo, por empresa e do endereço completo
# - sinalização dos campos duvidosos: erros sinalizados x erros sem aviso
# - comparação do OCR com e sem pré-processamento (mesmas imagens)
#
# Uso: python avaliar.py

import os
import re
import sys
import csv
import json

import cv2

import pipeline


# Abreviações usuais aceitas na comparação com o gabarito
ABREVIACOES = {
    "R": "RUA", "AV": "AVENIDA", "AL": "ALAMEDA",
    "TV": "TRAVESSA", "TRAV": "TRAVESSA", "PC": "PRACA", "PCA": "PRACA"
}

# Variações comparadas (mesmas imagens)
MODOS = {
    "sem_preprocessamento": {"corrigir": False, "usar_preprocessamento": False},
    "so_perspectiva": {"corrigir": True, "usar_preprocessamento": False},
    "pipeline_completo": {"corrigir": True, "usar_preprocessamento": True}
}

EMPRESAS = ["ENEL", "SABESP", "VIVO"]


def comparavel(valor, campo):
    # ignora maiúsculas, acentos, espaços, pontuação,
    # abreviações do logradouro e hífen do CEP
    texto = pipeline.normalizar(valor)

    if campo == "cep":
        return re.sub(r"\D", "", texto)

    tokens = re.sub(r"[^A-Z0-9]", " ", texto).split()

    if campo == "logradouro" and tokens and tokens[0] in ABREVIACOES:
        tokens[0] = ABREVIACOES[tokens[0]]

    return "".join(tokens)


def porcentagem(parte, total):
    return round(100 * parte / total, 1) if total else 0.0


def avaliar_conjunto(conjunto, modo):
    pasta = os.path.join("dataset", conjunto)

    with open(os.path.join(pasta, "ground_truth.json"), encoding="utf-8") as arquivo:
        gabarito = json.load(arquivo)

    resultados = []

    for nome, esperado in gabarito.items():

        imagem = cv2.imread(os.path.join(pasta, nome))

        resultado = pipeline.processar(imagem, **MODOS[modo])

        # Salva a imagem corrigida do pipeline completo
        if modo == "pipeline_completo":
            saida = os.path.join("resultados", "corrigidas", conjunto)
            os.makedirs(saida, exist_ok=True)
            cv2.imwrite(os.path.join(saida, nome.replace(".jpg", ".png")), resultado["corrigida"])

        campos = {}

        for campo in pipeline.CAMPOS:
            extraido = resultado["endereco"][campo]
            correto = esperado["endereco"][campo]
            campos[campo] = {
                "esperado": correto,
                "extraido": extraido,
                "acerto": comparavel(extraido, campo) == comparavel(correto, campo),
                "confianca": resultado["confiancas"][campo],
                "sinalizado": campo in resultado["campos_duvidosos"]
            }

        resultados.append({
            "arquivo": nome,
            "empresa_esperada": esperado["empresa"],
            "empresa_identificada": resultado["empresa"],
            "confianca_media": resultado["confianca_media"],
            "campos": campos
        })

        total = sum(c["acerto"] for c in campos.values())
        print(f"  {nome:15} empresa: {str(resultado['empresa']):7} campos corretos: {total}/7")

    return resultados


def calcular_metricas(resultados):
    n = len(resultados)

    metricas = {}

    metricas["empresa_correta"] = porcentagem(
        sum(r["empresa_identificada"] == r["empresa_esperada"] for r in resultados), n
    )

    metricas["confianca_media_ocr"] = round(sum(r["confianca_media"] for r in resultados) / n, 1)

    # Acerto por campo
    metricas["acerto_por_campo"] = {}
    for campo in pipeline.CAMPOS:
        metricas["acerto_por_campo"][campo] = porcentagem(
            sum(r["campos"][campo]["acerto"] for r in resultados), n
        )

    total_campos = n * len(pipeline.CAMPOS)
    metricas["acerto_medio_campos"] = porcentagem(
        sum(c["acerto"] for r in resultados for c in r["campos"].values()), total_campos
    )

    # Endereço completo: todos os campos corretos
    completos = [all(c["acerto"] for c in r["campos"].values()) for r in resultados]
    metricas["endereco_completo"] = porcentagem(sum(completos), n)

    # Por empresa
    metricas["por_empresa"] = {}
    for empresa in EMPRESAS:
        da_empresa = [r for r in resultados if r["empresa_esperada"] == empresa]
        completos_empresa = [all(c["acerto"] for c in r["campos"].values()) for r in da_empresa]
        metricas["por_empresa"][empresa] = {
            "acerto_campos": porcentagem(
                sum(c["acerto"] for r in da_empresa for c in r["campos"].values()),
                len(da_empresa) * len(pipeline.CAMPOS)
            ),
            "endereco_completo": porcentagem(sum(completos_empresa), len(da_empresa))
        }

    # Sinalização dos campos duvidosos
    erros_sinalizados = 0
    erros_sem_aviso = 0
    acertos_sinalizados = 0
    acertos_sem_aviso = 0

    for r in resultados:
        for c in r["campos"].values():
            if not c["acerto"] and c["sinalizado"]:
                erros_sinalizados += 1
            elif not c["acerto"]:
                erros_sem_aviso += 1
            elif c["sinalizado"]:
                acertos_sinalizados += 1
            else:
                acertos_sem_aviso += 1

    metricas["sinalizacao"] = {
        "erros_sinalizados": erros_sinalizados,
        "erros_sem_aviso": erros_sem_aviso,
        "acertos_sinalizados_falso_alarme": acertos_sinalizados,
        "acertos_sem_aviso": acertos_sem_aviso,
        "percentual_erros_sinalizados": porcentagem(erros_sinalizados, erros_sinalizados + erros_sem_aviso)
    }

    return metricas


def salvar_detalhes(resultados, caminho):
    with open(caminho, "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["arquivo", "empresa", "empresa_identificada", "campo",
                           "esperado", "extraido", "acerto", "confianca", "sinalizado"])
        for r in resultados:
            for campo, c in r["campos"].items():
                escritor.writerow([r["arquivo"], r["empresa_esperada"], r["empresa_identificada"],
                                   campo, c["esperado"], c["extraido"], c["acerto"],
                                   c["confianca"], c["sinalizado"]])


def imprimir(conjunto, metricas):
    completo = metricas["pipeline_completo"]

    print(f"\n========== {conjunto.upper()} ==========")

    print(f"Empresa identificada corretamente: {completo['empresa_correta']}%")

    print("\nAcerto por campo:")
    for campo, valor in completo["acerto_por_campo"].items():
        print(f"  {campo:12} {valor:5.1f}%")

    print(f"\nEndereço completo correto: {completo['endereco_completo']}%")

    print("\nPor empresa:")
    for empresa, valores in completo["por_empresa"].items():
        print(f"  {empresa:7} campos: {valores['acerto_campos']:5.1f}%   "
              f"endereço completo: {valores['endereco_completo']:5.1f}%")

    s = completo["sinalizacao"]
    print("\nSinalização dos campos duvidosos:")
    print(f"  erros sinalizados:          {s['erros_sinalizados']}")
    print(f"  erros que passaram sem aviso: {s['erros_sem_aviso']}")
    print(f"  acertos sinalizados (falso alarme): {s['acertos_sinalizados_falso_alarme']}")
    print(f"  acertos sem aviso:          {s['acertos_sem_aviso']}")

    print("\nComparação com e sem pré-processamento:")
    print(f"  {'modo':22} {'empresa':>8} {'campos':>8} {'completo':>9} {'conf. OCR':>10}")
    for modo in MODOS:
        m = metricas[modo]
        print(f"  {modo:22} {m['empresa_correta']:7.1f}% {m['acerto_medio_campos']:7.1f}% "
              f"{m['endereco_completo']:8.1f}% {m['confianca_media_ocr']:10.1f}")


if __name__ == "__main__":

    os.makedirs("resultados", exist_ok=True)

    # python avaliar.py development  -> avalia só um conjunto
    conjuntos = sys.argv[1:] or ["development", "test"]

    for conjunto in conjuntos:

        metricas = {}

        for modo in MODOS:
            print(f"\n[{conjunto}] {modo}")
            resultados = avaliar_conjunto(conjunto, modo)
            metricas[modo] = calcular_metricas(resultados)
            salvar_detalhes(resultados, os.path.join("resultados", f"detalhes_{conjunto}_{modo}.csv"))

        with open(os.path.join("resultados", f"metricas_{conjunto}.json"), "w", encoding="utf-8") as arquivo:
            json.dump(metricas, arquivo, ensure_ascii=False, indent=2)

        imprimir(conjunto, metricas)
