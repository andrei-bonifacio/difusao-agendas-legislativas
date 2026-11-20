# Resultados históricos observacionais — coleta parcial 2019–2025

Atualização: 20 de novembro de 2026. Esta nota descreve **resultados de uma análise histórica nova**, não o piloto de enchentes do RS.

## Fontes realmente coletadas
- Senado: 15.729 pronunciamentos, 15.039 integrais, fev/2019–jan/2023, via corpus derivado do Senado e verificado por SHA-256.
- ALMG: 9.154 resumos oficiais de pronunciamentos, 2019–2025. **Não são transcrições integrais.**
- Câmara Municipal de São Paulo: 7.659 projetos normativos (PL, PDL, PR, PLO, PLC), 2019–2025, de 190.917 registros de documentos diversos retornados pelo serviço anual. Desses projetos, 1.477 têm registro de encerramento cujo motivo é PROMULGADO.
- Câmara dos Deputados: **a série completa permanece ausente**, assim como falas integrais da ALMG, transcrições municipais e outros Legislativos. A exportação de proposições ALMG também falhou (sem registros recuperados).

## Resultados econométricos já reproduzidos
- **192 séries temporais**: 2 direções Senado↔ALMG e 2 direções Senado↔propostas CMSP; seis eixos × quatro atrasos (0–3 meses) × duas especificações (nível com tendência/sazonalidade/HAC e primeiras diferenças/HAC).
- **38** modelos com p<0,05; **9** após correção BH de 192 testes; os 183 não significativos após correção **permanecem registrados**.
- **36 regressões logit** sobre associação entre tema e promulgação municipal, ajustando pelo ano de apresentação e tipo; sensibilidade a coortes 2019–2023 e PL; erros-padrão HC1.
- **18 modelos de duração de Cox** para tempo até promulgação, com rejeições/retiradas censuradas por causa específica; controles de ano/tipo.
- **384 especificações temporais adicionais não estimáveis**, explicitadas como falta de séries, **não como β=0**.

## Exemplos de resultados após correção de hipóteses
Associações mensais Senado→ALMG na saúde, nas defasagens 0 a 3, e Senado→proposições CMSP em educação (1 mês) e segurança pública (mudança contemporânea). Há também sinais na direção inversa, o que ressalta possíveis choques comuns.

## Interpretação e limites
**Não há identificação causal demonstrada do efeito do discurso sobre adoção de políticas.** Coeficientes são associações condicionais; a classificação por dicionários ainda não foi validada por humanos, e as fontes têm granularidade desigual. Um campo de nome 'dataNorma' da CMSP aparece em projetos não promulgados e **não deve ser usado para definir aprovação**: utilizar o motivo oficial de encerramento.

## Repositório e reprodução
Os scripts de coleta ficam em `scripts/coleta_multinivel.py`, `scripts/coletar_serie_historica.py`, `scripts/importar_senado_2019_2023.py` e outros. As extrações históricas estão em artefatos do GitHub Actions (retenção temporária). O relatório PDF/DOCX de **26 páginas**, com tabelas de todas as 630 especificações (192 + 36 + 18 + 384), e o pacote de resultados sem arredondamento foram gerados e entregues nesta conversa.

Esta branch permanece como **rascunho técnico** enquanto as fontes adicionais e as validações metodológicas não forem concluídas. Não fundir este PR como pesquisa completa.
