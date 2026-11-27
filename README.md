# Extração automática de endereço em comprovantes de residência

Substitutiva GS - Applied Computer Vision

**Integrante:** Lucas Masaki Nagahama - RM 553084

Link da aplicação publicada: _(preencher após publicar no Streamlit Community Cloud)_

## O que o projeto faz

Recebe a foto de um comprovante de residência (ENEL, SABESP ou VIVO), identifica a empresa automaticamente, extrai o endereço do titular (ignorando sede, agência e loja), valida os campos e indica quais têm baixa confiança.

Sequência usada (a mesma da aula):

Aquisição → Pré-processamento → Correção de perspectiva → OCR → Extração → Decisão

## Arquivos

| Arquivo | Função |
|---|---|
| `pipeline.py` | Pipeline completo (OpenCV + Tesseract) |
| `gerar_dataset.py` | Gera o dataset sintético |
| `avaliar.py` | Calcula as métricas em `development` e `test` |
| `app.py` | Interface Streamlit |
| `dataset/development/` | 15 imagens + `ground_truth.json` (usadas para ajustar o pipeline) |
| `dataset/test/` | 15 imagens + `ground_truth.json` (usadas só para medir) |
| `resultados/` | Métricas (JSON) e detalhes por campo (CSV) |

## Como executar

1. Instale o Tesseract OCR com o idioma **Portuguese** (Windows: `C:\Program Files\Tesseract-OCR`; Linux: `apt install tesseract-ocr tesseract-ocr-por`).
2. Instale as bibliotecas:

```
pip install -r requirements.txt
```

3. (Opcional) Regerar o dataset:

```
python gerar_dataset.py
```

4. Rodar uma imagem:

```
python pipeline.py dataset/development/enel_01.jpg
```

5. Calcular as métricas:

```
python avaliar.py
```

6. Abrir a interface:

```
streamlit run app.py
```

## Dataset

Todos os documentos são **sintéticos**, com a marca "DOCUMENTO SINTÉTICO", nomes e endereços sorteados (nenhum dado pessoal real). As fotos são simuladas por código com inclinação, perspectiva, enquadramento, iluminação, sombra e ruído variados. Os dois conjuntos usam sementes diferentes e não compartilham documentos.

## Publicação (Streamlit Community Cloud)

1. Suba o repositório no GitHub como público (sem a pasta `Referencia/`).
2. Em share.streamlit.io, crie um app apontando para `app.py`.
3. O arquivo `packages.txt` instala o Tesseract e o idioma português no servidor.
