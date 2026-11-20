# Plano de expansão da pesquisa (sem indicadores econômicos)

Atualização: 20/11/2026. Este documento descreve tarefas ainda não concluídas. O relatório econométrico nesta branch cobre somente a amostra federal de 2024.

## Objetivo substantivo
Medir circulação de temas, argumentos, posições e referências explícitas entre Câmara dos Deputados, Senado Federal, assembleias e câmaras municipais; associá-la à apresentação, tramitação, aprovação e regulamentação de medidas de política pública. Não confundir proximidade temporal e similaridade textual com influência causal.

## Matriz dos resultados institucionais
| Eixo | Discussões textuais a codificar | Resultados de política pública |
| --- | --- | --- |
| Saúde | vacinação, atenção básica, saúde mental, medicamentos, direitos reprodutivos | criação/alteração de programas, diretrizes de serviço, regulamentações e normas |
| Educação | alfabetização, currículo, inclusão, gestão escolar, educação sexual | diretrizes curriculares, programas, políticas de escolas |
| Segurança pública | policiamento, prevenção, guardas municipais, violência, prisões | normas de organização e prevenção, programas municipais/estaduais, leis federais |
| Tributação | reforma, incentivos, isenções, simplificação | leis, alterações de regimes, normas tributárias (sem efeitos econômicos) |
| Políticas sociais | assistência, infância, população de rua, proteção, moradia | criação/alteração de critérios de acesso de programas, normas e regulamentações |
| Pautas morais e de costumes | liberdade religiosa, aborto, drogas, família, gênero, direitos LGBTQIA+ | proposições, normas, resoluções, vetos, judicialização e validade normativa |

## Objetos e chaves
- Pronunciamento: casa, sessão, data, parlamentar, partido na data, texto integral, resumo, URL, eixos multilabel e posicionamento.
- Proposição: ID por casa, título/ementa, autoria, data, tema, texto e tramitação.
- Evento legislativo: protocolo, comissões, pareceres, emendas, votação nominal, aprovação/rejeição/arquivamento.
- Norma: competência, sanção, veto, publicação, vigência, regulamentação quando houver.
- Ligação texto-proposta: citação explícita, coocorrência na sessão, similaridade; qualidade da evidência e documentação.
- Exposição vertical: referências institucionais, região de representação e defasagem, com fonte verificável.

## Coleta por fases
1. Federal: Câmara 2019–2025 por lotes paginados com retomada, Senado por sessões/datas; proposições, votos e normas para ligações.
2. Estadual: auditar ALMG e ALESP para sessões, autoria, discursos integrais, formatos e limites; ampliar progressivamente.
3. Municipal: começar pela Câmara Municipal de São Paulo e municípios com notas taquigráficas; documentar sessões com vídeo/ata ou ausência de orador.
4. Qualidade: medir cobertura temporal por casa, texto ausente, duplicidade, filiação partidária histórica e alterações de formatação.
5. PLN: classificador temático multilabel, sentimento contextual, detecção de posicionamento, entidades e similaridade. Separar treino/teste temporalmente e validar com anotações humanas.
6. Institucional: ligar discursos a proposições, votações, normas e competências das três esferas.
7. Econometria: painéis de efeitos fixos e atrasos, duração de tramitação e estudos de eventos/DiD apenas quando houver grupos comparáveis e identificação plausível. Se não houver, análises descritivas.

## Regras de aceite
- Não publicar indicadores de sentimento e posicionamento sem validação humana.
- Não estimar difusão vertical onde só há corpus de uma casa.
- Não afirmar aprovação ou implementação com base apenas em falas.
- Não declarar causalidade com um estado tratado e testes assintóticos frágeis.
- Versionar corpus, taxonomia, scripts, datas de coleta, URLs e relatórios de qualidade.

## Próximas entregas
Corpus multinível longitudinal, propostas vinculadas, classificação supervisionada validada, resultados econométricos e só depois uma interface definitiva. O dashboard não é prioridade nesta etapa.
