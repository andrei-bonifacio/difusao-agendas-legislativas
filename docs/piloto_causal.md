# Piloto de Diferenças-em-Diferenças: enchentes de 2024 no Rio Grande do Sul

## Pergunta e alcance
As enchentes de 2024 se relacionam com uma mudança diferencial da frequência de manifestações de deputados federais do RS sobre assistência social, proteção de famílias e respostas a desastres, comparados a deputados de outros estados?

**Não estima efeito causal de discursos sobre leis ou implementação de políticas.** É um ensaio de infraestrutura e identificação, sem conclusão causal definitiva.

## Evento e datas
Chuvas iniciadas no fim de abril, com decreto de calamidade de 1 de maio de 2024.
Fonte oficial: https://www.gov.br/mds/pt-br/acoes-e-programas/calamidades-publicas-e-emergencias/operacao-rio-grande-do-sul

- Pré-evento: 26/02 a 21/04/2024 (8 semanas).
- Transição excluída: 22/04 a 05/05/2024 (2 semanas, pois as chuvas começaram em abril).
- Pós: 06/05 a 30/06/2024 (8 semanas).

## Amostra
12 IDs por estado da lista da 57ª legislatura, classificados por hash SHA-256 determinístico. Tratamento RS; comparações BA, CE, GO, MG, PA, PE, PR, RJ, SC, SP. O cadastro atual da legislatura **não comprova exercício em 2024**. A amostra é limitada e não representativa.

## Outcome
Observação deputado-semana. Y=1 quando ao menos uma fala na semana contém expressões de assistência, proteção social ou resposta a desastres; Y=0 nos demais casos, inclusive semanas sem discursos.

O classificador é um dicionário de expressões fixas, sem nomes geográficos (para evitar tautologia) e sem validação humana. O outcome depende de participação parlamentar e cobertura textual.

## Estimador e testes
DiD de médias = (média RS pós - média RS pré) - (média outros pós - média outros pré), em pontos percentuais.

Saídas:
- Diferenças semanais RS x demais UFs.
- Placebo temático: educação.
- Teste descritivo de pré-tendência: quatro semanas iniciais x quatro finais do pré.
- Sensibilidade leave-one-control-state-out.
- Pseudoplacebos tratando alternadamente outras UFs como expostas; não são testes formais de randomização.

Apenas uma UF é tratada; inferência convencional clusterizada no nível estadual seria frágil. Não são publicados p-valores nem intervalos causais.

Principais riscos: diferenças históricas de tendência, efeitos sobre o grupo controle, mudança na composição de deputados, seletividade de discursos, classificação lexical, outras respostas institucionais simultâneas.

## Executar
~~~bash
python -m pip install -e .
python -m pip install -r requirements-piloto.txt
python scripts/executar_piloto_causal.py --deputados-por-uf 12
streamlit run app/piloto_causal.py
~~~

Amostra: piloto/outputs/painel_deputado_semana.csv, resultado.json, parlamentares.csv, amostra_trechos.csv. Saídas são produzidas por um workflow específico e disponibilizadas como artefatos temporários; não use amostras simuladas como se fossem reais.

## Como avançar à pergunta central
Para inferir impacto do discurso sobre política pública, precisamos primeiro vincular discursos a proposições, votações e normas, obter dados estaduais e municipais e encontrar variação exógena na exposição ao discurso que não afete diretamente a decisão legislativa. O desastre não fornece essa exclusão por si só.
