# Guia do facilitador

Para quem vai conduzir o lab "Model Routing com Gemini e Gemma" (16:30 às 17:20, Banker Coworking, Sala 3, até 10 pessoas).

## A ideia em uma frase

Medir antes de rotear: as mesmas 16 perguntas vão para três modelos, e a sala descobre que dá para ter o acerto do modelo grande pagando uma fração do preço, desde que a arquitetura seja bem desenhada.

## Antes de começar (10 minutos antes)

1. Abra o notebook 1 no telão pelo link do README e rode as duas primeiras células.
2. Confira a mensagem do setup. `Modo gravado` ou `Conectado`: os dois servem.
3. Deixe o link curto ou o QR code do repositório visível: https://github.com/pilotodeteste/model-routing-gdg-dev-fest
4. Combine a regra de ouro com a sala: **ninguém precisa de chave para acompanhar**. Chave e voucher são para quem quiser testar ideias próprias.

## Roteiro

| Horário | Bloco | O que fazer | Onde a sala trava |
|---|---|---|---|
| 16:30 | Abertura | Todos abrem o notebook 1 no Colab e rodam o setup. | Aviso do Colab "notebook não foi criado pelo Google": clicar em "Executar assim mesmo". |
| 16:35 | Notebook 1 | Ler a linha de base e o custo por tarefa bem-sucedida. | Quem quer chave: mostrar o passo a passo do README, sem parar a turma. |
| 16:47 | Notebook 2 | Exercício: mexer em `nivel_por_regra`. Depois rodar roteador LLM e cascata. | Erro de sintaxe ao editar a regra: pedir para rodar a célula original de novo. |
| 17:05 | Notebook 3 | Regra, concordância, escalonamento, fallback e a comparação final. | Nenhum ponto típico; é quase todo leitura. |
| 17:15 | Fecho | Desafio `meu_roteador` e os quatro pontos finais. | |

Se atrasar, corte nesta ordem: desafio final, fallback (camada 4), cascata por confiança.

## Os números que devem aparecer

Com as medições gravadas, todo mundo vê exatamente estas tabelas. Se alguém vir algo diferente, é porque mudou o código ou mediu ao vivo.

### Notebook 1 · linha de base

| Estratégia | Acerto | Custo por 1.000 req. | Latência p50 |
|---|---|---|---|
| sempre pequeno (Gemma 4) | 87,5% | US$ 0,0054 | 0,72 s |
| sempre médio (Flash-Lite) | 87,5% | US$ 0,0220 | 0,68 s |
| sempre grande (Gemini 4 Hydrogen) | 100% | US$ 1,3628 | 3,55 s |

O que comentar:

- Só o grande acerta as 16, mas custa cerca de 250 vezes o pequeno e 60 vezes o médio, e é cinco vezes mais lento.
- Pequeno e médio erram duas cada um. Os dois erram a pergunta do CAS inválido. Fora ela, o pequeno erra a das canetas e o médio a dos dias. **Erros diferentes**: guarde isso para o notebook 3.
- Custo por tarefa bem-sucedida: com revisão humana a US$ 0,50 por erro, o grande passa a ser o mais barato (US$ 0,0014 contra US$ 0,0625). Com revisão a zero, o pequeno vence. É o slide da palestra virando número.

### Notebook 2 · roteadores

| Estratégia | Acerto | Custo por 1.000 req. | Chamadas por tarefa |
|---|---|---|---|
| roteador por regra | 93,8% | US$ 0,4873 | 1 |
| roteador LLM | 87,5% | US$ 0,4713 | 2 |
| cascata por confiança | 87,5% | US$ 0,0100 | 1 |

O que comentar:

- **Roteador por regra:** já melhora o acerto e custa um terço do grande. Ele erra só o CAS inválido, que manda para o médio. É o exercício: trocando `numeros >= 4` por `numeros >= 3`, o acerto vai a 100% por US$ 0,89 a cada 1.000 requisições, ainda abaixo do grande.
- **Roteador LLM:** paga duas chamadas em toda pergunta e não melhora o acerto. O classificador manda para o médio duas perguntas que só o grande acerta (o CAS inválido e a dos dias).
- **Cascata por confiança:** o Gemma responde "CONFIANCA: ALTA" em todas, inclusive nas duas que erra. Nunca escala. É a melhor demonstração do lab de que confiança declarada não é sinal confiável.

### Notebook 3 · comparação final

| Estratégia | Acerto | Custo por 1.000 req. | Custo por tarefa ok | Latência p50 |
|---|---|---|---|---|
| **multimodelo** | **100%** | **US$ 0,2390** | **US$ 0,0002** | 1,36 s |
| sempre grande | 100% | US$ 1,3628 | US$ 0,0014 | 3,55 s |
| roteador por regra | 93,8% | US$ 0,4873 | US$ 0,0317 | 0,85 s |
| sempre pequeno | 87,5% | US$ 0,0054 | US$ 0,0625 | 0,72 s |
| sempre médio | 87,5% | US$ 0,0220 | US$ 0,0625 | 0,68 s |
| cascata por confiança | 87,5% | US$ 0,0100 | US$ 0,0625 | 0,78 s |
| roteador LLM | 87,5% | US$ 0,4713 | US$ 0,0630 | 1,76 s |

A frase do fecho: **o multimodelo acerta o mesmo que o grande, custa quase seis vezes menos e responde mais rápido na maioria das perguntas.**

Como ele chega lá, das 16 perguntas:

- 4 são resolvidas por regra, sem modelo nenhum, inclusive o CAS que os dois modelos baratos erram;
- 10 terminam nos dois modelos baratos, que concordam;
- 2 sobem para o grande, exatamente as duas em que pequeno e médio discordam (canetas e dias).

## Perguntas que costumam aparecer

- **"Por que o Gemma tem preço se ele é gratuito na API?"** Porque em produção alguém paga a máquina. O valor em `lab_routing.py` é uma premissa; mude e veja o ranking mudar.
- **"16 perguntas provam alguma coisa?"** Não. Cada pergunta vale 6 pontos de acerto. O lab ensina o método; a conclusão vem com centenas de exemplos do tráfego real.
- **"Dois modelos baratos não custam mais que um?"** Custam, e mesmo assim a soma fica muito abaixo do grande. Em produção eles rodam em paralelo, então a latência é a do mais lento, não a soma.
- **"E se os dois baratos errarem igual?"** Aí o erro passa. Por isso ajuda usar modelos de famílias diferentes, e por isso a regra vem antes: o que tem regra não depende de modelo.

## Se a rede ou a API falharem

- **Sem internet no Colab:** não há o que fazer no Colab. Use o telão com o notebook já executado: o repositório guarda os três notebooks com as saídas.
- **Chave gratuita esgotada:** siga no modo gravado. O modelo grande aceita poucas requisições por dia no nível gratuito.
- **Voucher do Google Cloud:** o README tem duas opções. A mais simples é vincular o faturamento do voucher à mesma chave no AI Studio. A opção com Vertex AI (`lab.conectar(projeto=...)`) não foi testada antes do evento.
- **Dúvida sobre o estado de alguém:** peça para rodar `lab.diagnostico()`.
