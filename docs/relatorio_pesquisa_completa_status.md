# Relatório de execução — pesquisa multinível sobre políticas públicas

**20/11/2026 — situação: coleta em desenvolvimento, SEM resultados econométricos multiníveis.**

## Pergunta de pesquisa
Em que medida a circulação de argumentos e agendas entre Câmara dos Deputados, Senado, assembleias legislativas e câmaras municipais precede e influencia a apresentação, tramitação e aprovação de políticas públicas nos eixos saúde, educação, segurança pública, tributação, políticas sociais e pautas morais e de costumes?

## Cobertura comprovada até o momento
- **Câmara dos Deputados:** infraestrutura e piloto anterior com 132 deputados, 2024. O piloto NÃO testa difusão entre casas e não é incorporado às estimativas do estudo principal.
- **Senado Federal:** coletor existente, com coleta histórica paginada por mês adicionada nesta etapa; cobertura a confirmar pelos artefatos da execução.
- **Proposições federais:** novo coletor histórico com paginação e checkpoints por mês; cobertura a confirmar pelos artefatos.
- **Assembleias estaduais:** nenhum corpus histórico harmonizado ou validado disponível.
- **Câmaras municipais:** nenhum corpus histórico harmonizado ou validado disponível.
- **Votações, normas e implementação:** ainda não vinculadas a pronunciamentos em uma base longitudinal auditada.

## Estimativas econométricas do projeto principal
**Nenhuma estimativa válida produzida até esta data.** Não se atribuem números aos seis eixos ou aos níveis estadual e municipal. Um relatório que apresentasse efeitos de difusão, taxas de aprovação, coeficientes e erros-padrão agora inventaria resultados sem dados.

## Especificações previstas
1. **Difusão textual temporal:** indicadores de similaridade semântica, citação explícita e convergência de temas entre pares de casas, com atrasos e efeitos fixos por casa e período. Medidas de correlação não serão chamadas de efeitos causais.
2. **Atenção temática e posicionamento:** painéis por parlamentar/casa-tema-mês, com efeitos fixos, tendências e controles de cobertura textual. Classificadores multilabel e de posicionamento exigem validação humana.
3. **Proposições:** modelos de contagem de apresentação e de duração até eventos de tramitação, com exposição discursiva anterior e covariáveis institucionais.
4. **Aprovação e normas:** modelos de probabilidade e riscos de aprovação, considerando censura e competência legislativa; sem equiparar proposição a política implementada.
5. **Identificação causal:** estudos de eventos, DiD ou instrumentos somente diante de variação plausivelmente exógena, com grupos comparáveis e testes de pré-tendências; se inviável, relatório descritivo com limites explícitos.
6. **Heterogeneidade:** seis eixos, esferas, períodos e casas, com correção para múltiplas comparações e sensibilidade a critérios de classificação.

## Dependências que impedem a estimação
- Completar coleta federal de discursos e proposições, identificando lacunas e falhas de API.
- Confirmar endpoints e disponibilidade de texto integral, identificação de orador e datas em assembleias e câmaras municipais.
- Coletar e harmonizar proposições, votações, normas e tramitações em cada casa.
- Anotar e validar amostras de discursos e posicionamentos nos seis eixos.
- Construir vínculos auditáveis entre pronunciamentos, propostas e normas.
- Definir contrafactuais defensáveis para cada teste causal.

## Entregas técnicas desta etapa
- scripts/coletar_historico.py: coleta incremental mensal, paginação, checkpoints, manifesto de completude, registro de falhas e retomada.
- tests/test_coleta_historico.py: testes determinísticos de paginação, duplicação e partição de períodos.
- .github/workflows/coleta-historica.yml: validação com chamadas reais às APIs federais e publicação de artefatos de auditoria.

**Princípio de divulgação:** publicar estimativas e interpretações somente após coleta, auditoria e execução efetiva dos modelos. O dashboard será tratado em etapa posterior.
