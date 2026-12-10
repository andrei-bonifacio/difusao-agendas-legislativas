# ADR 0002: Coleta auditável e grade de 630 especificações

- **Status:** Aceito nesta branch.
- **Data:** 2026-11-20
- **Escopo:** coleta da Câmara dos Deputados 2019–2025 e reprodução da grade de 630 especificações.
- **Substitui:** a contagem de 432 especificações citada no ADR 0001. A regra de relato integral do ADR 0001 continua valendo.

## Contexto

A coleta anterior da Câmara era amostral e não deixava rastro por deputado. A
grade analítica somava 432 tentativas derivadas de nove relações escritas à mão,
incluía um nó `almg_proposicoes` sem dados e usava `destino == "cmsp"`, que nunca
casava com a série `cmsp_proposicoes`. O relatório de 630 especificações existia
fora do repositório e não podia ser regenerado por um comando.

## Decisão 1: um registro de auditoria por deputado

`auditar_deputado` devolve, para cada deputado da legislatura, um registro com
`status` (`ok_com_discursos`, `ok_sem_discursos` ou `erro`), páginas lidas,
discursos, textos integrais e o erro tipado quando houver. Uma falha não aborta
os demais. Truncamento em `max_paginas` é erro explícito, não sucesso parcial.

O mês grava `camara_auditoria.json` e declara `cobertura_camara` como
`completa`, `parcial` ou `amostra`. A série analítica aceita manifestos antigos
com `toda_lista_57_ou_56` como cobertura completa; a retomada de um mês exige o
valor novo, porque só ele distingue lista completa de amostra.

Consequência: `ok_sem_discursos` é uma observação legítima e documentada. A
ausência de fala nunca é convertida em zero discursos nem em omissão silenciosa.

## Decisão 2: grade temporal por par de instituições

A grade deixa de listar relações à mão. Quatro instituições com série própria
(Câmara dos Deputados, Senado, ALMG e proposições da CMSP) geram 4 × 3 = 12
pares ordenados. Cada par combina com 6 eixos, 4 defasagens e 2 modelos, o que
dá 576 linhas temporais. Proposições da ALMG permanecem fonte de cobertura, não
nó temporal, porque a exportação nunca entregou registros.

Logit e Cox usam o mesmo catálogo de eixos e amostras: 6 × 3 × 2 = 36 linhas
logit e 6 × 3 = 18 linhas Cox. O total é 630.

Toda especificação retorna uma linha. Falha de ajuste vira
`status="nao_estimavel"` com o tipo e a mensagem da exceção no `motivo`. Não há
imputação de zero.

## Decisão 3: um ponto de entrada com manifesto de reprodução

`scripts/rodar_analises_multinivel.py` executa os três blocos, verifica as
contagens 576/36/18 e 630, e grava CSV, relatório e resumo. O
`MANIFESTO_REPRODUCAO.json` registra caminho e sha256 de cada insumo, commit do
Git quando disponível, versão do Python e dos pacotes, além da grade declarada.

O manifesto, o CSV e o relatório não carregam data de execução. Duas execuções
sobre os mesmos insumos produzem bytes idênticos, o que torna a comparação entre
execuções uma verificação útil.

Com diretório de dados vazio, as 630 linhas são emitidas com
`motivo="Insumo ausente"`. O comando não inventa linhas e não quebra.

## Decisão 4: datas, série municipal e censura

As datas do corpus passam por `legis.datas.data_hora_local`, que lê primeiro
`dd/mm/aaaa` e só então ISO. O caminho anterior usava
`pd.to_datetime(..., dayfirst=True)`, que troca dia por mês em datas ISO cujo
dia é menor ou igual a 12: `2019-01-10` virava outubro. O erro deslocava falas e
projetos de mês e contaminava toda a série temporal.

A CMSP é coletada uma vez por ano, mas cada projeto traz a data de apresentação.
A série mensal usa o mês do próprio projeto, não a pasta do manifesto. Sem isso,
a série municipal tinha um ponto por ano e nenhum par com a CMSP era estimável.
Registros repetidos em mais de um manifesto são deduplicados por `id_registro`,
para que o denominador não infle.

No Cox, projeto sem encerramento é censurado em 2025-12-31, o fim do período
alvo, e marcado como `censurado_fim_do_estudo`. Descartá-lo deixaria no risco
apenas os projetos já encerrados, uma amostra selecionada. Ajuste que não
converge e desenho com posto deficiente viram `nao_estimavel` com motivo
próprio, em vez de coeficiente arbitrário.

## Alternativas descartadas

- Manter a lista manual de relações: voltaria a divergir da contagem declarada.
- Tratar `dataNorma` como promulgação: o campo aparece em projetos não
  promulgados. O desfecho usa apenas o motivo oficial de encerramento igual a
  `PROMULGADO`.
- Preencher ausência com zero: confundiria falta de coleta com ausência real.
- Gerar o relatório externo de 26 páginas byte a byte: o Markdown do repositório
  passa a ser a referência reproduzível, e o documento externo não é recriado.

## Consequências

- A contagem publicada passa de 432 para 630, com derivação auditável.
- O CMSP deixa de ser um nó inválido e passa a casar com sua série real.
- O custo é uma execução mais longa e um relatório maior, sem filtro por
  significância.
- A coleta histórica continua dependente de rede e de artefatos temporários do
  GitHub Actions; o repositório não promete cobertura completa sem execução.
