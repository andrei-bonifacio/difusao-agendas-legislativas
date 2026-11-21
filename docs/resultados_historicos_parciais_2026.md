# Resultados históricos observacionais — coleta parcial 2019–2025

Atualização: 20 de novembro de 2026. Esta nota descreve **resultados de uma análise histórica nova**, não o piloto de enchentes do RS.

## Fontes realmente coletadas
- Senado: 15.729 pronunciamentos, 15.039 integrais, fev/2019–jan/2023, via corpus derivado do Senado e verificado por SHA-256.
- ALMG: 9.154 resumos oficiais de pronunciamentos, 2019–2025. **Não são transcrições integrais.**
- Câmara Municipal de São Paulo: 7.659 projetos normativos (PL, PDL, PR, PLO, PLC), 2019–2025, de 190.917 registros de documentos diversos retornados pelo serviço anual. Desses projetos, 1.477 têm registro de encerramento cujo motivo é PROMULGADO.
- Câmara dos Deputados: **a série completa depende da execução do runner auditável** deste repositório; esta nota não a coletou. A exportação de proposições ALMG também falhou (sem registros recuperados).

## Resultados econométricos já reproduzidos
- **192 séries temporais estimáveis** em uma grade de 576: 12 pares ordenados entre Câmara dos Deputados, Senado, ALMG e proposições da CMSP; seis eixos × quatro atrasos (0–3 meses) × duas especificações (nível com tendência/sazonalidade/HAC e primeiras diferenças/HAC).
- **38** modelos com p<0,05; **9** após correção BH de 192 testes; os 183 não significativos após correção **permanecem registrados**.
- **36 regressões logit** sobre associação entre tema e promulgação municipal, ajustando pelo ano de apresentação e tipo; sensibilidade a coortes 2019–2023 e PL; erros-padrão HC1.
- **18 modelos de duração de Cox** para tempo até promulgação, com rejeições/retiradas censuradas por causa específica e projetos sem encerramento censurados em 2025-12-31; controles de ano/tipo.
- **384 especificações temporais adicionais não estimáveis**, explicitadas como falta de séries, **não como β=0**.

## Exemplos de resultados após correção de hipóteses
Associações mensais Senado→ALMG na saúde, nas defasagens 0 a 3, e Senado→proposições CMSP em educação (1 mês) e segurança pública (mudança contemporânea). Há também sinais na direção inversa, o que ressalta possíveis choques comuns.

## Interpretação e limites
**Não há identificação causal demonstrada do efeito do discurso sobre adoção de políticas.** Coeficientes são associações condicionais; a classificação por dicionários ainda não foi validada por humanos, e as fontes têm granularidade desigual. Um campo de nome 'dataNorma' da CMSP aparece em projetos não promulgados e **não deve ser usado para definir aprovação**: utilizar o motivo oficial de encerramento.

## Repositório e reprodução
O ponto de entrada único é:

~~~bash
python scripts/rodar_analises_multinivel.py --dados data/multinivel --saida resultados/multinivel
~~~

Ele grava `TODAS_AS_630_ESPECIFICACOES.csv`, `MANIFESTO_REPRODUCAO.json` com sha256 de cada insumo, `resumo.json` e `RELATORIO_INTEGRAL.md` com uma seção por especificação. A grade é derivada: 12 pares ordenados entre quatro instituições × 6 eixos × 4 defasagens × 2 modelos = 576; logit 6 eixos × 3 amostras × 2 controles de tipo = 36; Cox 6 eixos × 3 amostras = 18; total 630. As extrações históricas ficam em artefatos do GitHub Actions (retenção temporária). O relatório externo de **26 páginas** não foi regenerado byte a byte; o Markdown do repositório é a referência reproduzível.

Esta branch permanece como **rascunho técnico** enquanto as fontes adicionais e as validações metodológicas não forem concluídas. Não fundir este PR como pesquisa completa.
