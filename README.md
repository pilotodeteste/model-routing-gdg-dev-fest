# Lab: Model Routing com Gemini e Gemma

Workshop prático de 50 minutos do DevFest Pernambuco 2026, continuação da palestra "LLM, SLM e Model Routing".

Você manda as mesmas 16 perguntas para três modelos, mede **acerto, custo e latência**, e constrói roteadores que decidem qual modelo atende cada pergunta. No fim, monta uma arquitetura multimodelo com regras, escalonamento e fallback.

## Abrir no Colab

| Notebook | Tempo | O que você faz |
|---|---|---|
| [1 · Linha de base](https://colab.research.google.com/github/pilotodeteste/model-routing-gdg-dev-fest/blob/main/01_linha_de_base.ipynb) | 15 min | Compara pequeno, médio e grande; calcula o custo por tarefa bem-sucedida |
| [2 · Roteadores](https://colab.research.google.com/github/pilotodeteste/model-routing-gdg-dev-fest/blob/main/02_roteadores.ipynb) | 20 min | Roteador por regra (exercício), roteador com LLM e cascata por confiança |
| [3 · Arquitetura multimodelo](https://colab.research.google.com/github/pilotodeteste/model-routing-gdg-dev-fest/blob/main/03_multimodelo.ipynb) | 15 min | Regra antes do modelo, concordância entre modelos, escalonamento e fallback |

Cada notebook roda sozinho, do começo ao fim.

## Precisa de chave de API?

Não. O repositório traz as medições reais já gravadas em `cache_respostas.json`, e os três notebooks rodam inteiros com elas, em segundos.

Com uma chave gratuita da Gemini API, o que você mudar (um prompt novo, uma pergunta nova) é medido ao vivo:

1. Crie a chave em https://aistudio.google.com/apikey
2. No Colab, abra 🔑 **Secrets**, crie `GEMINI_API_KEY` e ative "Notebook access"
3. Rode a célula de setup de novo

Fora do Colab, salve a chave num arquivo `.env` na pasta do projeto: `GEMINI_API_KEY=...`

## Voucher do Google Cloud (se a chave gratuita travar)

O nível gratuito da Gemini API tem cota baixa. Se você receber o voucher do Google Cloud no evento, há dois jeitos de usá-lo. Nenhum dos dois é necessário para fazer o lab: eles só liberam mais medições ao vivo.

**Opção A, a mais simples: a mesma chave, com faturamento.**

1. Resgate o voucher no link que a organização passar. Isso cria uma conta de faturamento com créditos.
2. Em https://aistudio.google.com/apikey, abra o projeto da sua chave e vincule essa conta de faturamento.
3. Rode a célula de setup de novo. Nada muda no código; os limites da chave sobem.

**Opção B: Vertex AI, sem chave.**

1. No console do Google Cloud, crie ou escolha um projeto ligado à conta de faturamento do voucher e ative a API do Vertex AI.
2. No notebook, depois da célula de setup, rode:

```python
lab.conectar(projeto="ID_DO_SEU_PROJETO")
lab.diagnostico()
```

No Colab, vai abrir uma janela pedindo o login do Google. O `diagnostico()` testa uma chamada em cada um dos três modelos e diz qual respondeu.

Se o Gemma aparecer com outro nome no Model Garden, aponte o nome certo e rode o diagnóstico de novo:

```python
lab.NO_VERTEX[lab.PEQUENO] = "nome-do-gemma-no-model-garden"
```

A opção B foi escrita seguindo a documentação, mas não pôde ser testada antes do evento, porque dependia do voucher. Se ela falhar, use a opção A ou siga no modo gravado.

## Se algo der errado

| O que aparece | O que fazer |
|---|---|
| `Modo gravado: ... medições reais` | Não é erro. Você está sem chave e o lab roda inteiro assim. |
| `Esta chamada ... é nova e não está gravada` | Você mudou um prompt ou criou uma pergunta. Para medir, salve a chave nos Secrets e rode o setup de novo. |
| `erro 503, tentando de novo em 4s` | O modelo está sobrecarregado. O lab tenta de novo sozinho; espere. |
| `Cota diária gratuita ... esgotada` | Acabou a cota do dia para aquele modelo. Siga com o que está gravado ou use o voucher. |
| `ModuleNotFoundError: lab_routing` | A célula de setup não rodou. Rode as duas primeiras células do notebook. |
| Chave salva, mas continua em modo gravado | No Colab, confira se o nome é exatamente `GEMINI_API_KEY` e se "Notebook access" está ligado. |
| Nada funciona | `lab.diagnostico()` mostra o modo atual e testa os três modelos. |

## Os três níveis

| Nível | Modelo | Preço por 1M tokens (entrada / saída) |
|---|---|---|
| pequeno | `gemma-4-26b-a4b-it` | US$ 0,10 / 0,20 (premissa) |
| médio | `gemini-3.5-flash-lite` | US$ 0,30 / 2,50 |
| grande | `gemini-4-hydrogen` | US$ 1,50 / 7,50 |

Preços do Gemini conforme a tabela oficial em 05/12/2026. O Gemma não tem preço pago na Gemini API; o valor é uma premissa de custo para servir o modelo por conta própria, e pode ser alterado em `lab_routing.py`.

## O que você vai ver no fim

Medição real de 05/12/2026, 16 perguntas:

| Estratégia | Acerto | Custo por 1.000 requisições | Latência p50 |
|---|---|---|---|
| **arquitetura multimodelo** | **100%** | **US$ 0,24** | 1,36 s |
| sempre o modelo grande | 100% | US$ 1,36 | 3,55 s |
| roteador por regra | 93,8% | US$ 0,49 | 0,85 s |
| sempre o modelo médio | 87,5% | US$ 0,02 | 0,68 s |
| sempre o modelo pequeno | 87,5% | US$ 0,005 | 0,72 s |

A arquitetura multimodelo acerta o mesmo que o modelo grande por quase um sexto do custo. O lab mostra como chegar lá, e por que dois roteadores que parecem boas ideias não funcionam.

## Arquivos

- `01_linha_de_base.ipynb`, `02_roteadores.ipynb`, `03_multimodelo.ipynb`: os notebooks do lab.
- `lab_routing.py`: o que não é assunto do lab (conexão com a API, cronômetro, cache, perguntas com gabarito, tabelas).
- `cache_respostas.json`: medições reais, uma por par (modelo, prompt).
- `docs/guia-do-facilitador.md`: roteiro detalhado, números esperados em cada tabela e o que fazer quando algo falha.
- `requirements.txt` e `.env.example`: para rodar fora do Colab.

## Limites do nível gratuito

- O modelo grande aceita poucas requisições por dia no nível gratuito. As 16 respostas dele já vêm gravadas; use a sua cota para testar ideias novas, não para repetir a linha de base.
- O Gemma devolve erro 503 com frequência em horário de pico. O lab espera e tenta de novo sozinho.
- São 16 perguntas: cada uma vale 6 pontos de acerto. Serve para aprender o método, não para concluir qual modelo é melhor.

## Roteiro para quem conduz (16:30 às 17:20)

| Horário | O que acontece |
|---|---|
| 16:30 | Abrir o notebook 1 pelo link. Quem tiver chave salva nos Secrets; quem não tiver segue com as medições gravadas. |
| 16:35 | Notebook 1: ler a linha de base juntos e brincar com o custo da revisão humana. |
| 16:47 | Notebook 2: o exercício de código é o roteador por regra. Depois, rodar o roteador LLM e a cascata e discutir por que cada um decepciona. |
| 17:05 | Notebook 3: regra antes do modelo, concordância, escalonamento e fallback. Ler a comparação final. |
| 17:15 | Desafio `meu_roteador` e fecho com os quatro pontos do fim do notebook 3. |

Se o tempo apertar, o notebook 3 pode ser só demonstrado no telão.

O roteiro completo, com os números que devem aparecer e as perguntas mais comuns, está em [docs/guia-do-facilitador.md](docs/guia-do-facilitador.md).

## Rodar fora do Colab

```bash
git clone https://github.com/pilotodeteste/model-routing-gdg-dev-fest.git
cd model-routing-gdg-dev-fest
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt jupyter
cp .env.example .env   # opcional: cole a sua chave
jupyter notebook
```
