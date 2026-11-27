# pip install opencv-python numpy pillow
#
# Gera o dataset sintético de comprovantes de residência.
# Todos os nomes, números e CEPs são fictícios (sorteados).
#
# dataset/development  -> 5 imagens por empresa (usado para ajustar o pipeline)
# dataset/test         -> 5 imagens por empresa (usado só para medir)
#
# O texto é desenhado com Pillow porque o cv2.putText não aceita acentos.
# A simulação da foto (perspectiva, iluminação, ruído) é feita com OpenCV.

import os
import json
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


largura = 1240
altura = 1754


# --------------------------------------------------
# Fontes
# --------------------------------------------------

def carregar_fonte(tamanho, negrito=False):
    opcoes = [
        "C:/Windows/Fonts/arialbd.ttf" if negrito else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrito
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]
    for caminho in opcoes:
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default(tamanho)


fonte_titulo = carregar_fonte(64, True)
fonte_secao = carregar_fonte(30, True)
fonte_texto = carregar_fonte(28)
fonte_pequena = carregar_fonte(22)
fonte_marca = carregar_fonte(26, True)


# --------------------------------------------------
# Dados fictícios
# --------------------------------------------------

NOMES = ["ANA", "BRUNO", "CARLA", "DIEGO", "ELISA", "FABIO", "GABRIELA", "HUGO",
         "ISABELA", "JOAO", "LARISSA", "MARCOS", "NATALIA", "OTAVIO", "PAULA",
         "RAFAEL", "SABRINA", "TIAGO", "VANESSA", "WAGNER"]

SOBRENOMES = ["ALVES", "BATISTA", "CARDOSO", "DIAS", "FERREIRA", "GOMES", "LIMA",
              "MACHADO", "NUNES", "OLIVEIRA", "PEREIRA", "RIBEIRO", "SANTOS",
              "TEIXEIRA", "VIEIRA"]

TIPOS = ["Rua", "Rua", "Rua", "Avenida", "Avenida", "Alameda", "Travessa", "Praça"]

ABREVIACOES = {"Rua": "R.", "Avenida": "Av.", "Alameda": "Al.", "Travessa": "Tv.", "Praça": "Pç."}

NOMES_RUA = ["das Acácias", "dos Ipês", "das Palmeiras", "Sete de Setembro",
             "Quinze de Novembro", "Santos Dumont", "Tiradentes", "das Orquídeas",
             "Monteiro Lobato", "Castro Alves", "dos Bandeirantes", "Rio Branco",
             "das Hortênsias", "São Benedito", "Dom Pedro II", "Barão de Mauá",
             "José Bonifácio", "das Gaivotas", "Brasil", "das Magnólias",
             "Marechal Deodoro", "Getúlio Vargas", "dos Girassóis", "Anita Garibaldi"]

BAIRROS = ["Jardim das Flores", "Vila Nova", "Centro", "Parque Industrial",
           "Jardim América", "Boa Vista", "Santa Cecília", "Jardim Paulista",
           "Vila Rica", "Cidade Nova", "Bela Vista", "Jardim Primavera",
           "Alto da Glória", "Vila Esperança", "São José", "Jardim Europa",
           "Parque das Nações", "Vila Operária", "Jardim Santa Rita", "Morada do Sol"]

CIDADES = [("São Paulo", "SP"), ("Campinas", "SP"), ("Santos", "SP"), ("Sorocaba", "SP"),
           ("Ribeirão Preto", "SP"), ("Rio de Janeiro", "RJ"), ("Niterói", "RJ"),
           ("Belo Horizonte", "MG"), ("Uberlândia", "MG"), ("Curitiba", "PR"),
           ("Londrina", "PR"), ("Porto Alegre", "RS"), ("Florianópolis", "SC"),
           ("Salvador", "BA"), ("Recife", "PE"), ("Fortaleza", "CE"),
           ("Goiânia", "GO"), ("Brasília", "DF"), ("Vitória", "ES"), ("Manaus", "AM")]

COMPLEMENTOS = ["Apto 12", "Apto 304", "Casa 2", "Bloco B Apto 41", "Fundos",
                "Sala 7", "Casa 1", "Apto 1502", "Bloco C", "Apto 85"]


def gerar_endereco(com_complemento):
    cidade, uf = random.choice(CIDADES)
    return {
        "tipo": random.choice(TIPOS),
        "nome_rua": random.choice(NOMES_RUA),
        "numero": str(random.randint(1, 3999)),
        "complemento": random.choice(COMPLEMENTOS) if com_complemento else "",
        "bairro": random.choice(BAIRROS),
        "cidade": cidade,
        "uf": uf,
        "cep": f"{random.randint(10000, 99999)}-{random.randint(0, 999):03d}"
    }


def gabarito(endereco):
    return {
        "logradouro": endereco["tipo"] + " " + endereco["nome_rua"],
        "numero": endereco["numero"],
        "complemento": endereco["complemento"],
        "bairro": endereco["bairro"],
        "cidade": endereco["cidade"],
        "uf": endereco["uf"],
        "cep": endereco["cep"]
    }


def gerar_nome():
    return random.choice(NOMES) + " " + random.choice(SOBRENOMES) + " " + random.choice(SOBRENOMES)


# --------------------------------------------------
# Desenho dos layouts
# --------------------------------------------------

def nova_pagina():
    pagina = Image.new("RGB", (largura, altura), "white")
    desenho = ImageDraw.Draw(pagina)

    # Marca obrigatória em todos os documentos
    desenho.rectangle([0, 0, largura, 50], fill=(225, 225, 225))
    desenho.text((largura // 2, 25), "DOCUMENTO SINTÉTICO - DADOS FICTÍCIOS - SEM VALOR",
                 font=fonte_marca, fill=(90, 90, 90), anchor="mm")
    desenho.rectangle([0, altura - 50, largura, altura], fill=(225, 225, 225))
    desenho.text((largura // 2, altura - 25), "DOCUMENTO SINTÉTICO",
                 font=fonte_marca, fill=(90, 90, 90), anchor="mm")
    return pagina, desenho


def escrever(desenho, y, linhas, fonte=None, x=70, espaco=40):
    for linha in linhas:
        desenho.text((x, y), linha, font=fonte or fonte_texto, fill=(20, 20, 20))
        y += espaco
    return y


def secao(desenho, y, titulo, cor):
    # faixa em tom claro da cor da empresa, título na cor da empresa
    claro = tuple(int(c * 0.15 + 255 * 0.85) for c in cor)
    desenho.rectangle([60, y, largura - 60, y + 44], fill=claro)
    desenho.rectangle([60, y, 70, y + 44], fill=cor)
    desenho.text((85, y + 7), titulo, font=fonte_secao, fill=cor)
    return y + 60


def tabela(desenho, y, cabecalho, linhas):
    xs = [70, 400, 700, 950]
    for i, coluna in enumerate(cabecalho):
        desenho.text((xs[i], y), coluna, font=fonte_secao, fill=(20, 20, 20))
    y += 42
    for linha in linhas:
        for i, coluna in enumerate(linha):
            desenho.text((xs[i], y), coluna, font=fonte_texto, fill=(20, 20, 20))
        y += 36
    return y + 10


def codigo_barras(desenho, y):
    x = 120
    while x < largura - 120:
        espessura = random.choice([2, 3, 5])
        desenho.rectangle([x, y, x + espessura, y + 70], fill="black")
        x += espessura + random.choice([2, 4, 6])
    return y + 90


def historico(unidade):
    meses = ["JUN/26", "JUL/26", "AGO/26", "SET/26", "OUT/26"]
    return [[m, f"{random.randint(5, 400)} {unidade}", f"R$ {random.randint(30, 300)},{random.randint(0, 99):02d}"]
            for m in random.sample(meses, random.randint(2, 4))]


def layout_enel(titular, nome, sede, agencia):
    pagina, desenho = nova_pagina()
    azul = (0, 70, 150)

    desenho.text((70, 80), "enel", font=fonte_titulo, fill=azul)
    desenho.text((330, 95), "Conta de Energia Elétrica", font=fonte_secao, fill=azul)
    y = escrever(desenho, 170, [
        "Enel Distribuição (empresa fictícia para fins acadêmicos)",
        f"Sede: {ABREVIACOES[sede['tipo']]} {sede['nome_rua']}, {sede['numero']} - "
        f"{sede['bairro']} - {sede['cidade']}/{sede['uf']}",
        f"CEP {sede['cep']} - CNPJ 00.000.000/0001-00"
    ], fonte_pequena, espaco=30)

    y += random.randint(20, 60)

    def bloco_titular(y):
        y = secao(desenho, y, "DADOS DA UNIDADE CONSUMIDORA", azul)
        logradouro = f"{ABREVIACOES[titular['tipo']]} {titular['nome_rua']}, {titular['numero']}"
        if titular["complemento"]:
            logradouro += " - " + titular["complemento"]
        return escrever(desenho, y, [
            f"Titular: {nome}",
            f"Endereço: {logradouro}",
            f"Bairro: {titular['bairro']}",
            f"Cidade/UF: {titular['cidade']}/{titular['uf']}",
            f"CEP: {titular['cep']}",
            f"Nº da Instalação: {random.randint(10000000, 99999999)}   Classe: Residencial"
        ]) + 30

    def bloco_agencia(y):
        y = secao(desenho, y, "AGÊNCIA DE ATENDIMENTO PRESENCIAL", azul)
        return escrever(desenho, y, [
            f"Endereço: {ABREVIACOES[agencia['tipo']]} {agencia['nome_rua']}, {agencia['numero']}",
            f"Bairro: {agencia['bairro']}",
            f"Cidade/UF: {agencia['cidade']}/{agencia['uf']}",
            f"CEP: {agencia['cep']}",
            "Horário: segunda a sexta, das 8h às 17h"
        ]) + 30

    def bloco_conta(y):
        y = secao(desenho, y, "CONSUMO DE ENERGIA ELÉTRICA (kWh)", azul)
        y = escrever(desenho, y, [
            f"Mês de referência: NOV/2026    Vencimento: {random.randint(10, 28)}/12/2026",
            f"Leitura atual: {random.randint(1000, 9999)}   Consumo: {random.randint(80, 500)} kWh",
            f"TOTAL A PAGAR: R$ {random.randint(60, 600)},{random.randint(0, 99):02d}"
        ])
        y = tabela(desenho, y + 10, ["Mês", "Consumo", "Valor"], historico("kWh"))
        return y + 20

    # A ordem dos blocos varia para não existir posição fixa
    blocos = [bloco_titular, bloco_agencia, bloco_conta]
    random.shuffle(blocos)
    for bloco in blocos:
        y = bloco(y)

    codigo_barras(desenho, altura - 180)
    return pagina


def layout_sabesp(titular, nome, sede, agencia):
    pagina, desenho = nova_pagina()
    azul = (0, 110, 160)

    desenho.text((70, 80), "SABESP", font=fonte_titulo, fill=azul)
    desenho.text((420, 95), "Conta de Água e Esgoto", font=fonte_secao, fill=azul)
    y = escrever(desenho, 170, [
        "Companhia de Saneamento (empresa fictícia para fins acadêmicos)",
        f"Sede: {sede['tipo']} {sede['nome_rua']}, {sede['numero']} - {sede['cidade']} - {sede['uf']}",
        f"CEP {sede['cep']}"
    ], fonte_pequena, espaco=30)

    y += random.randint(20, 60)

    def bloco_titular(y):
        y = secao(desenho, y, "DADOS DO IMÓVEL", azul)
        rua = f"{titular['tipo']} {titular['nome_rua']}, {titular['numero']}"
        if titular["complemento"]:
            rua += " " + titular["complemento"]
        return escrever(desenho, y, [
            f"CLIENTE: {nome}",
            rua.upper(),
            titular["bairro"].upper(),
            f"{titular['cep']} {titular['cidade'].upper()} - {titular['uf']}",
            f"RGI: {random.randint(1000000000, 9999999999)}    Hidrômetro: A{random.randint(10, 99)}B{random.randint(100, 999)}"
        ]) + 30

    def bloco_agencia(y):
        y = secao(desenho, y, "AGÊNCIA DE ATENDIMENTO", azul)
        return escrever(desenho, y, [
            f"{agencia['tipo']} {agencia['nome_rua']}, {agencia['numero']}".upper(),
            agencia["bairro"].upper(),
            f"{agencia['cep']} {agencia['cidade'].upper()} - {agencia['uf']}"
        ]) + 30

    def bloco_conta(y):
        y = secao(desenho, y, "CONSUMO DE ÁGUA (m³)", azul)
        agua = random.randint(30, 200)
        y = escrever(desenho, y, [
            f"Referência: NOV/2026    Vencimento: {random.randint(10, 28)}/12/2026",
            f"Água: R$ {agua},{random.randint(0, 99):02d}    Esgoto: R$ {agua - 5},{random.randint(0, 99):02d}",
            f"TOTAL A PAGAR: R$ {2 * agua},{random.randint(0, 99):02d}"
        ])
        y = tabela(desenho, y + 10, ["Mês", "Consumo", "Valor"], historico("m³"))
        return y + 20

    blocos = [bloco_titular, bloco_agencia, bloco_conta]
    random.shuffle(blocos)
    for bloco in blocos:
        y = bloco(y)

    codigo_barras(desenho, altura - 180)
    return pagina


def layout_vivo(titular, nome, sede, agencia):
    pagina, desenho = nova_pagina()
    roxo = (102, 0, 153)

    desenho.text((70, 80), "vivo", font=fonte_titulo, fill=roxo)
    desenho.text((330, 95), "Fatura Internet Fibra e Telefone", font=fonte_secao, fill=roxo)
    y = escrever(desenho, 170, [
        "Telefônica (empresa fictícia para fins acadêmicos)",
        f"Sede: {sede['tipo']} {sede['nome_rua']}, {sede['numero']} - {sede['bairro']} - "
        f"{sede['cidade']} - {sede['uf']} - CEP {sede['cep']}"
    ], fonte_pequena, espaco=30)

    y += random.randint(20, 60)

    def bloco_titular(y):
        y = secao(desenho, y, "ENDEREÇO DE INSTALAÇÃO", roxo)
        rua = f"{titular['tipo']} {titular['nome_rua']}, {titular['numero']}"
        if titular["complemento"]:
            rua += ", " + titular["complemento"]
        return escrever(desenho, y, [
            f"Assinante: {nome}",
            f"{rua} - {titular['bairro']}",
            f"{titular['cidade']} - {titular['uf']} - CEP {titular['cep']}",
            f"Código do cliente: {random.randint(100000, 999999)}"
        ]) + 30

    def bloco_agencia(y):
        y = secao(desenho, y, "LOJA VIVO MAIS PRÓXIMA", roxo)
        return escrever(desenho, y, [
            f"{agencia['tipo']} {agencia['nome_rua']}, {agencia['numero']} - {agencia['bairro']}",
            f"{agencia['cidade']} - {agencia['uf']} - CEP {agencia['cep']}"
        ]) + 30

    def bloco_conta(y):
        y = secao(desenho, y, "RESUMO DA FATURA", roxo)
        y = escrever(desenho, y, [
            f"Plano Internet Fibra {random.choice([300, 500, 700])} Mega    Vencimento: {random.randint(10, 28)}/12/2026",
            f"Telefone fixo ilimitado    Período: 01/11/2026 a 30/11/2026",
            f"TOTAL A PAGAR: R$ {random.randint(90, 300)},{random.randint(0, 99):02d}"
        ])
        y = tabela(desenho, y + 10, ["Mês", "Dados", "Valor"], historico("GB"))
        return y + 20

    blocos = [bloco_titular, bloco_agencia, bloco_conta]
    random.shuffle(blocos)
    for bloco in blocos:
        y = bloco(y)

    codigo_barras(desenho, altura - 180)
    return pagina


# --------------------------------------------------
# Simulação da foto
# --------------------------------------------------

def simular_foto(documento):
    H, W = 2000, 1600

    # Fundo (mesa) com textura suave
    cor = np.array([random.randint(40, 140) for _ in range(3)], np.float32)
    textura = np.random.normal(0, 30, (H // 20, W // 20, 1)).astype(np.float32)
    textura = cv2.resize(textura, (W, H))[:, :, None]
    fundo = np.clip(cor + textura, 0, 255)

    # Enquadramento: escala e posição variam
    escala = random.uniform(0.6, 0.82)
    w = largura * escala
    h = altura * escala
    cx = random.uniform(w / 2 + 40, W - w / 2 - 40) if W - w > 80 else W / 2
    cy = random.uniform(h / 2 + 40, H - h / 2 - 40) if H - h > 80 else H / 2

    # Inclinação
    angulo = np.radians(random.uniform(-12, 12))
    cantos = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [-w / 2, h / 2], [w / 2, h / 2]])
    rotacao = np.array([[np.cos(angulo), -np.sin(angulo)], [np.sin(angulo), np.cos(angulo)]])
    cantos = cantos @ rotacao.T + [cx, cy]

    # Perspectiva: desloca cada canto um pouco
    cantos += np.random.uniform(-0.05, 0.05, (4, 2)) * [w, h]
    cantos[:, 0] = np.clip(cantos[:, 0], 10, W - 10)
    cantos[:, 1] = np.clip(cantos[:, 1], 10, H - 10)

    origem = np.float32([[0, 0], [largura - 1, 0], [0, altura - 1], [largura - 1, altura - 1]])
    M = cv2.getPerspectiveTransform(origem, np.float32(cantos))

    papel = cv2.warpPerspective(documento, M, (W, H)).astype(np.float32)
    mascara = cv2.warpPerspective(np.ones((altura, largura), np.float32), M, (W, H))[:, :, None]

    foto = papel * mascara + fundo * (1 - mascara)

    # Iluminação: gradiente em direção aleatória + sombra
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    direcao = random.uniform(0, 2 * np.pi)
    gradiente = (np.cos(direcao) * xx / W + np.sin(direcao) * yy / H)
    gradiente = (gradiente - gradiente.min()) / (gradiente.max() - gradiente.min())
    claro = random.uniform(0.95, 1.1)
    escuro = random.uniform(0.5, 0.85)
    luz = escuro + (claro - escuro) * gradiente

    if random.random() < 0.5:
        sx, sy = random.uniform(0, W), random.uniform(0, H)
        raio = random.uniform(300, 700)
        distancia = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2)
        luz *= 1 - 0.3 * np.clip(1 - distancia / raio, 0, 1)

    foto = foto * luz[:, :, None]

    # Ruído e desfoque leve da câmera
    foto += np.random.normal(0, random.uniform(3, 8), foto.shape)
    foto = np.clip(foto, 0, 255).astype(np.uint8)

    if random.random() < 0.5:
        foto = cv2.GaussianBlur(foto, (3, 3), 0)

    return foto


# --------------------------------------------------
# Geração dos conjuntos
# --------------------------------------------------

LAYOUTS = {"enel": layout_enel, "sabesp": layout_sabesp, "vivo": layout_vivo}


def gerar_conjunto(pasta, semente):
    random.seed(semente)
    np.random.seed(semente)

    os.makedirs(pasta, exist_ok=True)
    gabaritos = {}

    for empresa, layout in LAYOUTS.items():
        for i in range(1, 6):

            titular = gerar_endereco(random.random() < 0.5)
            sede = gerar_endereco(False)
            agencia = gerar_endereco(False)

            pagina = layout(titular, gerar_nome(), sede, agencia)
            documento = cv2.cvtColor(np.array(pagina), cv2.COLOR_RGB2BGR)

            foto = simular_foto(documento)

            nome_arquivo = f"{empresa}_{i:02d}.jpg"
            cv2.imwrite(os.path.join(pasta, nome_arquivo), foto, [cv2.IMWRITE_JPEG_QUALITY, random.randint(75, 92)])

            gabaritos[nome_arquivo] = {"empresa": empresa.upper(), "endereco": gabarito(titular)}

            print("Gerado:", os.path.join(pasta, nome_arquivo))

    with open(os.path.join(pasta, "ground_truth.json"), "w", encoding="utf-8") as arquivo:
        json.dump(gabaritos, arquivo, ensure_ascii=False, indent=2)


if __name__ == "__main__":

    # Sementes diferentes: os dois conjuntos não compartilham documentos
    gerar_conjunto("dataset/development", 2026)
    gerar_conjunto("dataset/test", 1127)
