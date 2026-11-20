# ADR 0001 — Arquitetura de coleta multinível, rastreabilidade e relato integral dos resultados

- **Status:** Em revisão (implementação parcial na branch do PR #6; não incorporado à \`main\`).
- **Data:** 2026-11-20
- **Escopo:** pesquisa sobre difusão de agendas legislativas e decisões de políticas públicas no Brasil (2019–2025).
- **Decisores:** responsável pela pesquisa; proposta técnica documentada no repositório.
- **Issue/PR relacionado:** [PR #6 — Pesquisa histórica multinível](https://github.com/andrei-bonifacio/difusao-agendas-legislativas/pull/6)

## Contexto e problema

A pesquisa pretende comparar **Câmara dos Deputados, Senado Federal, assembleias legislativas e câmaras municipais**, nos eixos de **saúde, educação, segurança pública, tributação, políticas sociais e pautas morais/de costumes**. Busca caracterizar a circulação de agendas, argumentos e posicionamentos e sua relação com **proposição, tramitação, votação, aprovação e regulamentação de políticas públicas**. Indicadores econômicos não fazem parte deste desenho.

As fontes diferem em cobertura histórica, formato, campos e granularidade. Um discurso integral, uma sinopse taquigráfica, uma ementa de projeto e um evento de tramitação **não** são observações equivalentes. Também há fontes com indisponibilidade técnica (por exemplo, catálogo ParlaIbero-BR com HTTP 403 e exportação anual de proposições da ALMG retornando resposta sem conteúdo/HTTP 204 em tentativas auditadas). Resultados devem sobreviver à ausência de uma fonte sem fingir completude.

O piloto de 2024 das enchentes no RS testou coleta e estimação, **não** comprovou efeito causal dos discursos sobre políticas públicas. Não é a análise principal da pesquisa.

## Decisão

### 1. Separação dos objetos institucionais

Manter objetos identificáveis e rastreáveis para:

1. **Pronunciamento:** ID da fonte, casa, autor, data, texto integral ou resumo, URL e qualidade do conteúdo.
2. **Proposição:** ID, tipo, ementa, autoria, data, tema e link oficial.
3. **Evento de tramitação/decisão:** tipo, data, votação ou justificativa quando documentadas.
4. **Norma e regulamentação:** referência normativa e situação verificada.
5. **Relação discurso–proposição:** apenas vínculo com evidência explícita ou critério de correspondência mensurável e auditável, com grau de confiança indicado.

Não equiparar “encerrado” a “promulgado”, nem preencher filiação partidária de um discurso antigo com a filiação atual do parlamentar. Resumo e ementa não serão tratados como transcrições integrais.

### 2. Coletores independentes e formatos intermediários verificáveis

Separar rotinas por fonte; coletar com limites, pausas e paginação; preservar identificadores e links de origem. O estágio atual utiliza \`src/legis/coleta/\`, \`src/legis/corpus_multinivel.py\`, \`scripts/coleta_multinivel.py\`, \`scripts/coletar_serie_historica.py\` e importadores específicos.

Armazenar os registros intermediários localmente em **JSONL**, organizados por fonte/ano/mês, com manifestos de coleta e informações de qualidade. Quando um corpus derivado for utilizado, declarar a fonte primária, a versão e a soma de verificação (SHA-256, quando disponível); não atribuir a esse corpus a mesma procedência de um download direto do órgão público.

Os **artefatos do GitHub Actions são temporários** (retenção configurada nos workflows, tipicamente 30 dias); não são armazenamento de longo prazo nem fonte de verdade definitiva. Uma solução persistente versionada para corpus e resultados volumosos ainda precisa ser selecionada.

### 3. Medir cobertura antes de comparar instituições

Para cada casa e período, registrar: coleta concluída ou não, quantidades recebidas, disponibilidade de texto integral, de resumos e de metadados, faltantes e duplicatas. Uma fonte que respondeu 403/204 será marcada **indisponível**; nunca imputar zero discursos/proposições por causa desse erro.

Não comparar volumes brutos de fontes com cobertura diferente. Não inferir difusão vertical a partir de amostras incompletas, e não atribuir ao município de São Paulo decisões tomadas pela ALMG (MG) como se fossem uma cadeia territorial direta.

### 4. Taxonomia e PLN devem ser auditáveis

Adotar seis eixos com classificação **multilabel**. Os dicionários atualmente presentes em \`config/eixos.json\` e \`src/legis/analise_multinivel.py\` são **provisórios e não completamente harmonizados**; sua unificação e versionamento são pendências abertas.

Detecção de tópicos, análise de sentimento, detecção de posicionamento em propostas específicas e similaridade semântica são tarefas distintas. A classificação heurística atual é **exploratória**; não substituir por alegações de desempenho sem amostra anotada, validação temporal e métricas (precisão, recall, F1 e avaliação de erros).

### 5. Estratégia de análise: descrição, associação, causalidade

- **Descrição:** cobertura, prevalência temática, evolução temporal e produção legislativa observada.
- **Associação:** relações temporais entre séries institucionais, com defasagens e especificações alternativas, sempre considerando diferenças de cobertura e choques comuns.
- **Causalidade:** somente se houver variação de tratamento plausivelmente exógena, contrafactual explícito, testes de tendências/antecipação, análise de interferência e justificativa institucional. Correlação com defasagem, similaridade textual ou simples precedência **não é identificação causal**.

A matriz disponível no código prevê **432 especificações**: 9 pares origem–destino × 6 eixos × 4 defasagens (0 a 3 meses) × 2 modelos (\`tendencia_sazonal_hac\` e \`primeira_diferenca_hac\`). Esta é uma **grade de tentativa**, não 432 relações causalmente identificadas. A grade poderá ser revista com versão, justificativa e sem apagar resultados anteriores.

### 6. Relatar integralmente, inclusive nulos e falhas

Toda especificação terá uma linha no relatório de máquina, independentemente do sinal ou p-valor:

- identificação do eixo, origem, destino, desfecho, defasagem e modelo;
- \`status\`: estimado, não estimável ou erro;
- coeficiente, erro-padrão, intervalo de confiança de 95%, p-valor, q-valor de Benjamini–Hochberg (quando calculável), tamanho amostral e medidas de ajuste;
- motivo explícito quando ausente, não estimável ou inválido;
- interpretação discursiva que distingue “não significativo” de “efeito comprovadamente nulo”.

**Não filtrar resultados com base em significância** nem apresentar um efeito estimado como causal sem cumprir as condições acima. O script \`scripts/rodar_analises_multinivel.py\` foi criado para gerar \`TODAS_AS_ESTIMATIVAS.csv\`, \`cobertura_fontes.csv\`, \`atencao_instituicoes_temas.csv\`, \`resumo.json\` e \`RELATORIO_TODOS_OS_RESULTADOS.md\`.

### 7. Interface e visualizações ficam para etapa posterior

O foco imediato é **coleta válida → padronização → validação → análise → relatório integral**. Os aplicativos Streamlit existentes pertencem a fases anteriores e não devem ser divulgados como dashboard final dos seis eixos.

## Alternativas avaliadas

| Alternativa | Decisão | Motivo |
|---|---|---|
| Usar apenas discursos federais | Rejeitada como desenho final | Não responde à questão multinível. |
| Repetir o piloto RS como estudo principal | Rejeitada | Não mede influência dos discursos sobre políticas e tem identificação limitada. |
| Unificar integral, resumo e ementa numa só variável textual | Rejeitada | Introduz erro de mensuração e comparações indevidas. |
| Considerar fonte indisponível como observação zero | Rejeitada | Produz falsos resultados e vieses de cobertura. |
| Publicar somente coeficientes significativos | Rejeitada | Introduz seleção por resultado e prejudica reprodutibilidade. |
| Depender somente de GitHub Actions para guardar dados | Rejeitada | Os artefatos expiram. |
| Processar por coletores independentes e manifestos | Adotada provisoriamente | Facilita auditoria, depuração e expansão por casa. |

## Consequências e riscos

**Benefícios:** rastreabilidade, auditoria de cobertura, separação institucional, reprocessamento incremental e preservação dos resultados não significativos.

**Custos e riscos:** aumento de armazenamento, manutenção dos conectores, necessidade de padronização e validação humana, variação da qualidade textual entre casas, dados de tramitação incompletos e possibilidade de séries com poucos meses comparáveis. Os modelos atuais continuam **associativos e exploratórios**.

## Critérios de revisão/aceite antes de considerar a pesquisa concluída

1. Comprovar cobertura temporal e textual de cada instituição usada nas comparações.
2. Resolver ou documentar integralmente falhas de fonte, sem imputações silenciosas.
3. Vincular proposições e eventos de tramitação a identificadores oficiais verificáveis.
4. Harmonizar e validar taxonomias/PLN com amostra anotada.
5. Registrar todos os modelos (incluindo estimativas não significativas e não estimáveis) e respectivas versões.
6. Separar explicitamente conclusões associativas de inferências causais justificadas.
7. Escolher armazenamento durável e política de versionamento dos artefatos.
8. Só depois definir dashboard definitivo.

## Revisão futura

Criar um novo ADR quando forem tomadas decisões sobre banco/armazenamento persistente, classificação validada, critérios de ligação discurso–proposição ou estratégia de identificação causal. Não reescrever retroativamente este registro para esconder limitações.
