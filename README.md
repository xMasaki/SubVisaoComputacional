# Extração de endereço em comprovantes de residência

Substitutiva GS - Applied Computer Vision

**Integrante:** Lucas Masaki Nagahama - RM 553084

- Repositório: https://github.com/xMasaki/SubVisaoComputacional
- Aplicação publicada: https://subvisaocomputacional-extracao-endereco.streamlit.app/

## O que o projeto faz

Você envia a foto de um comprovante (ENEL, SABESP ou VIVO). O sistema:

1. acha o documento na foto e corrige a perspectiva;
2. identifica a empresa;
3. lê o texto com OCR;
4. pega só o endereço do titular (ignora sede, agência e loja);
5. valida os campos e avisa quais podem estar errados.

## Arquivos

| Arquivo ou pasta | O que é |
|---|---|
| pipeline.py | O processamento da imagem(OpenCV + Tesseract) |
| app.py | A aplicação web(Streamlit) |
| avaliar.py | Mede o acerto nos dois conjuntos e cria a pasta(resultados/) |
| gerar_dataset.py | Gera as imagens sintéticas e o gabarito |
| dataset/development/ | 15 imagens + ground_truth.json, usadas para ajustar o pipeline |
| dataset/test/ | 15 imagens + ground_truth.json, usadas só para medir |
| resultados/ | Gerada pelo avaliar.py: métricas (JSON), detalhes por campo (CSV) e imagens corrigidas |

## Como executar

1. Instale o Tesseract OCR com o idioma português.
   - Windows: instale em `C:\Program Files\Tesseract-OCR`.
   - Linux: `apt install tesseract-ocr tesseract-ocr-por`
2. Instale as bibliotecas:

```
pip install -r requirements.txt
```

3. Teste com uma imagem:

```
python pipeline.py dataset/development/enel_01.jpg
```

4. Calcule as métricas (isso cria a pasta `resultados/`):

```
python avaliar.py
```

5. Abra a aplicação:

```
streamlit run app.py
```

Para gerar o dataset de novo (opcional): `python gerar_dataset.py`

## Resultados

Medidos no conjunto de teste (15 imagens). As mesmas imagens passam por três versões do pipeline:

| Versão | Empresa correta | Campos corretos | Endereço completo correto |
|---|---|---|---|
| Sem correção de perspectiva e sem pré-processamento | 73,3% | 50,5% | 46,7% |
| Só correção de perspectiva | 100% | 100% | 100% |
| Pipeline completo (perspectiva + pré-processamento) | 100% | 99,0% | 93,3% |

O que isso mostra:

- Corrigir a perspectiva é o que mais ajuda.
- Neste dataset, o pré-processamento extra não melhorou o resultado. O único erro do pipeline completo foi uma letra trocada no nome da cidade (ENEL), e o sistema não avisou.
- O dataset é sintético e limpo. Em fotos reais, o resultado tende a ser pior.

Os números completos estão em `resultados/metricas_test.json` e `resultados/metricas_development.json`.

## Dataset

Todos os documentos são **sintéticos**: têm a marca "DOCUMENTO SINTÉTICO" e nomes, endereços e CEPs inventados (nenhum dado pessoal real). As fotos são simuladas por código, com inclinação, perspectiva, enquadramento, iluminação, sombra e ruído diferentes. Os dois conjuntos usam sorteios diferentes e não têm documentos em comum.

## Deploy

A aplicação é publicada no Streamlit Community Cloud, apontando para `app.py`. O arquivo `packages.txt` instala o Tesseract e o idioma português no servidor.
