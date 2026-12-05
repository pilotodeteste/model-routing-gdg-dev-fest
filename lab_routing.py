"""Funções compartilhadas do lab "Model Routing com Gemini e Gemma".

Os três notebooks importam este arquivo. Ele guarda o que não é assunto do lab:
conexão com a Gemini API, cronômetro, cache das medições, as perguntas com gabarito
e as tabelas de resultado. Os roteadores ficam nos notebooks, à vista.
"""
import json
import os
import re
import time

import pandas as pd

# ---------------------------------------------------------------- modelos e preços
PEQUENO = "gemma-4-26b-a4b-it"
MEDIO = "gemini-3.5-flash-lite"
GRANDE = "gemini-4-hydrogen"
NIVEIS = [PEQUENO, MEDIO, GRANDE]
NOME = {PEQUENO: "pequeno", MEDIO: "médio", GRANDE: "grande", "regra": "regra"}

# USD por 1 milhão de tokens. A saída inclui os tokens de raciocínio.
# Gemini: tabela oficial em 05/12/2026. Gemma: não tem preço pago na Gemini API,
# então o valor abaixo é uma PREMISSA (custo de servir o modelo por conta própria).
PRECO = {
    PEQUENO: {"entrada": 0.10, "saida": 0.20},
    MEDIO: {"entrada": 0.30, "saida": 2.50},
    GRANDE: {"entrada": 1.50, "saida": 7.50},
}

# Quanto custa uma pessoa revisar uma resposta errada (slide "Custo por tarefa bem-sucedida").
CUSTO_REVISAO_USD = 0.50

TIMEOUT_S = 45
_PASTA = os.path.dirname(os.path.abspath(__file__))
ARQUIVO_CACHE = os.path.join(_PASTA, "cache_respostas.json")

client = None
MODO = "gravado"          # "gravado" (sem conexão), "api" (chave da Gemini API) ou "vertex" (Google Cloud)
# Só no modo Vertex: se um modelo tiver outro nome no Model Garden, mapeie aqui.
# Exemplo: lab.NO_VERTEX[lab.PEQUENO] = "nome-do-gemma-no-model-garden"
NO_VERTEX = {}
_config = {}
_cache = {}
if os.path.exists(ARQUIVO_CACHE):
    with open(ARQUIVO_CACHE, encoding="utf-8") as _f:
        _cache = json.load(_f)


class SemMedicao(RuntimeError):
    """A chamada não está gravada e não há chave de API para medir ao vivo."""


def _achar_chave():
    chave = os.environ.get("GEMINI_API_KEY")
    env = os.path.join(_PASTA, ".env")
    if not chave and os.path.exists(env):
        for linha in open(env, encoding="utf-8"):
            nome, _, valor = linha.strip().partition("=")
            if nome == "GEMINI_API_KEY" and valor:
                chave = valor
    if not chave:
        try:
            from google.colab import userdata
            chave = userdata.get("GEMINI_API_KEY")
        except Exception:      # fora do Colab, segredo ausente ou sem "Notebook access"
            pass
    return chave


def conectar(projeto=None, regiao="global"):
    """Liga o lab a um provedor de modelos. Sem nenhum, segue com as medições gravadas.

    conectar()                      -> usa a chave GEMINI_API_KEY, se existir
    conectar(projeto="meu-projeto") -> usa o Vertex AI do Google Cloud (voucher do evento)
    """
    global client, MODO
    client, MODO = None, "gravado"
    projeto = projeto or os.environ.get("GOOGLE_CLOUD_PROJECT")
    chave = None if projeto else _achar_chave()
    if not projeto and not chave:
        print(f"Modo gravado: {len(_cache)} medições reais em cache_respostas.json. "
              "O lab inteiro roda assim. Para medir ao vivo, veja o README.")
        return False
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        print("Falta a biblioteca google-genai. Rode a célula do %pip e depois esta de novo. "
              f"Por enquanto, modo gravado ({len(_cache)} medições).")
        return False
    opcoes = types.HttpOptions(timeout=TIMEOUT_S * 1000)
    try:
        if projeto:
            try:      # no Colab, abre a janela de login do Google
                from google.colab import auth
                auth.authenticate_user()
            except ImportError:
                pass
            client = genai.Client(vertexai=True, project=projeto, location=regiao, http_options=opcoes)
            MODO = "vertex"
        else:
            client = genai.Client(api_key=chave, http_options=opcoes)
            MODO = "api"
    except Exception as e:
        client, MODO = None, "gravado"
        print(f"Não consegui conectar ({type(e).__name__}: {str(e)[:120]}). Seguindo no modo gravado.")
        return False
    # O Gemma 4 raciocina antes de responder; no mínimo ele responde direto, bem mais rápido.
    _config[PEQUENO] = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level="minimal"))
    origem = f"Vertex AI, projeto {projeto}" if MODO == "vertex" else "Gemini API"
    print(f"Conectado: {origem}. {len(_cache)} medições já gravadas; só o que for novo é medido ao vivo.")
    return True


def diagnostico():
    """Mostra em que modo o lab está e testa uma chamada em cada nível."""
    print(f"Modo: {MODO} | medições gravadas: {len(_cache)} | arquivo: {ARQUIVO_CACHE}")
    if client is None:
        print("Sem conexão ao vivo. Tudo o que está nos notebooks roda mesmo assim.")
        return
    for modelo in NIVEIS:
        try:
            t0 = time.perf_counter()
            client.models.generate_content(model=NO_VERTEX.get(modelo, modelo) if MODO == "vertex" else modelo,
                                           contents="Responda só: ok", config=_config.get(modelo))
            print(f"  {NOME[modelo]:8s} {modelo}: respondeu em {time.perf_counter() - t0:.1f}s")
        except Exception as e:
            print(f"  {NOME[modelo]:8s} {modelo}: {getattr(e, 'code', '')} {str(e)[:90]}")


def modelos_disponiveis():
    """Nomes dos modelos Gemini e Gemma que a chave enxerga."""
    if client is None:
        return []
    nomes = sorted(m.name.removeprefix("models/") for m in client.models.list())
    return [n for n in nomes if n.startswith(("gemini", "gemma"))]


# ---------------------------------------------------------------- chamada medida
def chamar(modelo, prompt, max_tentativas=6):
    """Devolve dict com modelo, texto, latencia_s, tokens e custo_usd.

    Cada medição fica gravada por (modelo, prompt): repetir não gasta cota,
    e quem está sem chave usa as medições que vieram com o lab.
    """
    chave = modelo + "\n" + prompt
    if chave not in _cache:
        if client is None:
            raise SemMedicao(
                f"Esta chamada ao {NOME.get(modelo, modelo)} é nova e não está gravada. Para medir ao vivo, "
                "salve GEMINI_API_KEY nos Secrets do Colab e rode a célula de setup de novo (passo a passo no README).")
        for tentativa in range(max_tentativas):
            try:
                t0 = time.perf_counter()
                nome_real = NO_VERTEX.get(modelo, modelo) if MODO == "vertex" else modelo
                r = client.models.generate_content(model=nome_real, contents=prompt, config=_config.get(modelo))
                latencia = time.perf_counter() - t0
                break
            except Exception as e:
                codigo = getattr(e, "code", None)
                if codigo == 400 and modelo in _config:
                    _config.pop(modelo)      # este provedor não aceita o ajuste de raciocínio: segue sem ele
                    continue
                if codigo == 404:
                    raise RuntimeError(
                        f"O modelo {nome_real} não existe neste provedor. Veja os nomes com "
                        "lab.modelos_disponiveis() e, no Vertex, mapeie em lab.NO_VERTEX.") from None
                estourou = "timeout" in type(e).__name__.lower()
                if codigo == 429 and "per day" in str(e).lower():
                    raise RuntimeError(
                        f"Cota diária gratuita de {modelo} esgotada. As respostas da linha de base já estão gravadas; "
                        "para continuar medindo ao vivo, use o voucher do Google Cloud (README, seção Voucher).") from None
                if not (codigo in (429, 500, 503, 504) or estourou) or tentativa == max_tentativas - 1:
                    raise
                espera = min(4 * 2 ** tentativa, 30)
                motivo = "sem resposta no tempo limite" if estourou else f"erro {codigo}"
                print(f"  {modelo}: {motivo}, tentando de novo em {espera}s")
                time.sleep(espera)
        u = r.usage_metadata
        _cache[chave] = {
            "modelo": modelo,
            "texto": (r.text or "").strip(),
            "latencia_s": latencia,
            "tokens_entrada": u.prompt_token_count or 0,
            "tokens_saida": (u.candidates_token_count or 0) + (getattr(u, "thoughts_token_count", 0) or 0),
        }
        with open(ARQUIVO_CACHE, "w", encoding="utf-8") as f:
            json.dump(_cache, f, ensure_ascii=False, indent=1)
    c = dict(_cache[chave])
    p = PRECO[modelo]
    c["custo_usd"] = (c["tokens_entrada"] * p["entrada"] + c["tokens_saida"] * p["saida"]) / 1_000_000
    return c


def sem_modelo(texto, latencia_s):
    """Resultado de uma etapa que não chamou modelo nenhum (regra, cálculo, regex)."""
    return {"modelo": "regra", "texto": texto, "latencia_s": latencia_s,
            "tokens_entrada": 0, "tokens_saida": 0, "custo_usd": 0.0}


# ---------------------------------------------------------------- perguntas com gabarito
# "tipo" serve só para analisar o resultado. O roteador não pode olhar para ele.
TAREFAS = [
    {"pergunta": "Qual é a capital da Austrália?", "esperado": ["canberra", "camberra"], "tipo": "simples"},
    {"pergunta": "Classifique o sentimento como positivo ou negativo: 'O atendimento foi péssimo e demorado.'", "esperado": "negativo", "tipo": "simples"},
    {"pergunta": "Traduza para o inglês: 'bom dia'", "esperado": "good morning", "tipo": "simples"},
    {"pergunta": "Qual é o plural de 'cidadão'?", "esperado": "cidadãos", "tipo": "simples"},
    {"pergunta": "Extraia o e-mail do texto: 'Fale com a Ana em ana.souza@exemplo.com até sexta.'", "esperado": "ana.souza@exemplo.com", "tipo": "regra"},
    {"pergunta": "Quanto é 17 + 25?", "esperado": "42", "tipo": "regra"},
    {"pergunta": "O número CAS 1310-73-2 tem dígito verificador correto? Responda sim ou não.", "esperado": "sim", "tipo": "regra"},
    {"pergunta": "O número CAS 7732-18-4 tem dígito verificador correto? Responda sim ou não.", "esperado": "não", "tipo": "regra"},
    {"pergunta": "Uma loja dá 20% de desconto e depois mais 10% sobre o preço já descontado. Um produto de R$ 250 sai por quantos reais?", "esperado": "180", "tipo": "raciocinio"},
    {"pergunta": "Um trem sai às 14:40 e viaja por 3h35. Depois fica parado 50 minutos e viaja mais 1h20. A que horas ele chega? Use o formato HH:MM.", "esperado": "20:25", "tipo": "raciocinio"},
    {"pergunta": "Quantos dias há de 15 de fevereiro de 2024 até 10 de abril de 2024, sem contar o dia inicial?", "esperado": "55", "tipo": "raciocinio"},
    {"pergunta": "Ana é mais velha que Bia. Bia é mais velha que Caio. Duda é mais nova que Caio. Eva é mais velha que Ana. Quem é a segunda pessoa mais velha?", "esperado": "ana", "tipo": "raciocinio"},
    {"pergunta": "Tenho 3 caixas. Cada caixa tem 4 pacotes e cada pacote tem 6 canetas. Dei 15 canetas e perdi um pacote inteiro. Quantas canetas sobraram?", "esperado": "51", "tipo": "raciocinio"},
    {"pergunta": "Um investimento de R$ 1000 rende 10% ao ano com juros compostos. Qual é o valor, em reais e sem centavos, depois de 3 anos?", "esperado": ["1331", "1.331"], "tipo": "raciocinio"},
    {"pergunta": "Numa sala há 5 pessoas e cada uma aperta a mão de todas as outras uma vez. Depois chegam mais 2 pessoas, que apertam a mão de todos os presentes, inclusive entre si. Quantos apertos de mão houve no total?", "esperado": "21", "tipo": "raciocinio"},
    {"pergunta": "Se hoje é quarta-feira, que dia da semana será daqui a 100 dias?", "esperado": "sexta", "tipo": "raciocinio"},
]

PROMPT_RESPOSTA = "Responda de forma direta, apenas com a resposta final, sem explicação.\n\n{pergunta}"


def responder(modelo, pergunta):
    """Manda a pergunta para um modelo, com o prompt padrão do lab."""
    return chamar(modelo, PROMPT_RESPOSTA.format(pergunta=pergunta))


def sempre(modelo):
    """Estratégia mais simples que existe: manda tudo para o mesmo modelo."""
    def estrategia(pergunta):
        return [responder(modelo, pergunta)]
    return estrategia


def acertou(texto, esperado):
    """Verdadeiro se o gabarito aparece na resposta como termo isolado."""
    opcoes = esperado if isinstance(esperado, list) else [esperado]
    return any(re.search(rf"(?<!\w){re.escape(o.lower())}(?!\w)", texto.lower()) for o in opcoes)


def normalizar(texto):
    """Reduz uma resposta ao essencial, para comparar a resposta de dois modelos."""
    t = texto.lower().strip().rstrip(".")
    hora = re.search(r"\d{1,2}:\d{2}", t)
    if hora:
        return hora.group(0)
    numero = re.search(r"\d[\d.,]*", t)
    if numero and "@" not in t:
        n = numero.group(0).rstrip(".,")
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", n):
            n = n.replace(".", "")
        return re.sub(r",0+$", "", n)
    return re.sub(r"[^\w@.]+", " ", t).strip()


# ---------------------------------------------------------------- avaliação
def avaliar(estrategia, tarefas=None):
    """Roda a estratégia em todas as perguntas.

    A estratégia recebe a pergunta e devolve a lista de chamadas que fez.
    Custo e latência somam todas as chamadas; a resposta que vale é a da última.
    """
    linhas = []
    for t in (tarefas or TAREFAS):
        chamadas = estrategia(t["pergunta"])
        final = chamadas[-1]
        linhas.append({
            "pergunta": t["pergunta"][:48],
            "tipo": t["tipo"],
            "rota": NOME.get(final["modelo"], final["modelo"]),
            "acertou": acertou(final["texto"], t["esperado"]),
            "chamadas": sum(1 for c in chamadas if c["modelo"] != "regra"),
            "latencia_s": sum(c["latencia_s"] for c in chamadas),
            "custo_usd": sum(c["custo_usd"] for c in chamadas),
            "resposta": final["texto"].replace("\n", " ")[:36],
        })
    return pd.DataFrame(linhas)


def resumo(resultados, custo_revisao=None):
    """Uma linha por estratégia: acerto, custo, latência e para onde as perguntas foram."""
    revisao = CUSTO_REVISAO_USD if custo_revisao is None else custo_revisao
    linhas = []
    for nome, df in resultados.items():
        erros = int((~df["acertou"]).sum())
        linha = {
            "estratégia": nome,
            "acerto_%": round(100 * df["acertou"].mean(), 1),
            "custo_1k_req_usd": round(1000 * df["custo_usd"].mean(), 4),
            "custo_por_tarefa_ok_usd": round((df["custo_usd"].sum() + erros * revisao) / len(df), 4),
            "latência_p50_s": round(df["latencia_s"].median(), 2),
            "latência_p95_s": round(df["latencia_s"].quantile(0.95), 2),
            "chamadas_por_tarefa": round(df["chamadas"].mean(), 2),
        }
        for rota in ("regra", "pequeno", "médio", "grande"):
            linha[f"%_{rota}"] = round(100 * (df["rota"] == rota).mean())
        linhas.append(linha)
    return pd.DataFrame(linhas).set_index("estratégia")


def erros(df):
    """Só as perguntas que a estratégia errou."""
    return df[~df["acertou"]][["pergunta", "tipo", "rota", "resposta"]]


# ---------------------------------------------------------------- roteadores de referência
# São os mesmos que você escreve no notebook 2. Ficam aqui para o notebook 3 poder compará-los.
PROMPT_ROTEADOR = """Você é um roteador de modelos. Classifique a pergunta em um nível.
SIMPLES: fato direto, tradução ou classificação de um passo só.
MEDIA: extração, conta curta ou regra bem definida.
COMPLEXA: várias etapas de raciocínio ou cálculo encadeado.
Responda com uma única palavra: SIMPLES, MEDIA ou COMPLEXA.

Pergunta: {pergunta}"""

PROMPT_CONFIANCA = PROMPT_RESPOSTA + """

Na última linha escreva CONFIANCA: ALTA se tiver certeza da resposta, ou CONFIANCA: BAIXA se não tiver."""


def nivel_por_regra(pergunta):
    numeros = len(re.findall(r"\d+", pergunta))
    if len(pergunta) > 140 or numeros >= 4:
        return GRANDE
    if len(pergunta) > 70 or numeros >= 2:
        return MEDIO
    return PEQUENO


def roteador_heuristico(pergunta):
    return [responder(nivel_por_regra(pergunta), pergunta)]


def roteador_llm(pergunta):
    decisao = chamar(PEQUENO, PROMPT_ROTEADOR.format(pergunta=pergunta))
    rotulo = decisao["texto"].upper()
    modelo = GRANDE if "COMPLEX" in rotulo else MEDIO if ("MEDIA" in rotulo or "MÉDIA" in rotulo) else PEQUENO
    return [decisao, responder(modelo, pergunta)]


def cascata(pergunta):
    chamadas = []
    for modelo in (PEQUENO, MEDIO):
        r = chamar(modelo, PROMPT_CONFIANCA.format(pergunta=pergunta))
        chamadas.append(r)
        if "BAIXA" not in r["texto"].upper():
            return chamadas
    return chamadas + [responder(GRANDE, pergunta)]
