# Resultados econométricos consolidados — estudo-piloto de 2024

**20 de novembro de 2026.** Fonte: pronunciamentos federais do corpus do piloto. **Não há inferência causal conclusiva.** A pergunta sobre transmissão entre casas e sobre adoção de políticas públicas ainda não é identificável com este conjunto de dados.

## Dados e desenho

132 deputados federais de 11 UFs, 2.112 observações deputado-semana; 1.221 discursos em 16 semanas utilizadas, 169 classificados por dicionário sobre assistência/resposta a desastres, 92 classificados em educação. Pré: 26/02–21/04/2024; transição excluída: 22/04–05/05; pós: 06/05–30/06. RS é o grupo exposto; BA, CE, GO, MG, PA, PE, PR, RJ, SC e SP compõem os controles (12 deputados por UF).

### Modelos com efeitos fixos de deputado e semana

| Variável | RS pré | RS pós | Outros pré | Outros pós | DiD | SE cluster UF* | SE cluster deputado* |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ao menos uma fala temática/semana | 10,417 | 21,875 | 2,083 | 6,354 | +7,187 | 0,869 | 4,266 |
| Falas temáticas/semana | 0,115 | 0,510 | 0,025 | 0,089 | +0,332 | 0,014 | 0,190 |
| Falas totais/semana | 1,917 | 1,333 | 0,443 | 0,504 | -0,645 | 0,037 | 0,316 |
| Houve alguma fala/semana | 44,792 | 33,333 | 20,833 | 24,375 | -15,000 | 0,977 | 6,446 |
| Ao menos uma fala de educação/semana | 5,208 | 5,208 | 3,125 | 3,333 | -0,208 | 0,765 | 2,305 |
| Falas de educação/semana | 0,062 | 0,052 | 0,045 | 0,040 | -0,005 | 0,013 | 0,031 |
| Fração temática na semana (zero se inativo) | 2,719 | 12,759 | 1,011 | 4,136 | +6,915 | 0,552 | 3,150 |

Resultados binários e fração em pontos percentuais; contagens em discursos por deputado-semana. SE em unidades correspondentes. *Erros-padrão apenas computacionais, não apropriados para inferência causal com **uma única UF tratada**. Não foram reportados valores-p.*

## Interpretações dos principais resultados

**Atenção temática (+7,19 p.p.).** A frequência de deputado-semanas com ao menos uma fala temática aumentou de 10,42% para 21,88% no RS, e de 2,08% para 6,35% nos controles. Isso configura uma mudança relativa na agenda registrada no corpus, sem prova de causalidade.

**Contagem (+0,332).** A quantidade de discursos temáticos também aumentou relativamente, sugerindo que a diferença não decorre apenas de um número maior de pessoas mencionando o assunto.

**Atividade geral (−0,645 discursos e −15,00 p.p.).** O número total de falas e a probabilidade semanal de pronunciamento caíram relativamente no RS. É indispensável considerar esta redução ao interpretar as mudanças na composição temática. No RS, 11 de 184 discursos pré-evento e 49 de 128 pós-evento foram classificados como temáticos; a proporção agregada subiu de aproximadamente 5,98% para 38,28%.

**Placebo de educação (−0,21 p.p.).** O resultado é pequeno para um tema distinto, mas isso não exclui outros choques e nem confirma a validade do contrafactual.

## Pré-tendências, dinâmica e seleção

O contraste entre últimas e primeiras quatro semanas pré-evento é **−7,08 p.p.**, indicando trajetória prévia instável. Entre as primeiras e últimas quatro semanas pós-evento a diferença relativa muda em **+9,79 p.p.**. A amostra contém 1.603 deputado-semanas sem falas (75,90%); somente 94 deputados têm algum discurso nas 16 semanas utilizadas. Selecionar semanas com alguma fala produz um contraste de **+26,30 p.p.**, mas esta análise condiciona a uma variável afetável pelo choque e é apenas descritiva.

## Sensibilidade

Quando o controle contém apenas SC e PR, a estimativa cai para **+4,69 p.p.**; incluindo SP, é **+5,90 p.p.**. Retirar uma UF controle de cada vez mantém o sinal positivo, entre **+6,83 e +7,75 p.p.**. Com a reatribuição meramente descritiva da UF tratada entre 11 UFs, RS tem a maior estimativa e a fração de reatribuições tão extremas é **1/11 = 9,09%**. Como tratamento não é aleatório, esse número não é um valor-p causal.

## O que ainda falta para o plano completo

A cobertura ainda é federal e se restringe a uma janela de 2024. Não existem, neste corpus, discursos estaduais e municipais harmonizados, nem vínculos validados com proposições, votações, leis ou regulamentações. Os seis eixos planejados — saúde, educação, segurança pública, tributação, políticas sociais e costumes — não foram todos analisados econometricamente. É necessário coletar e padronizar esses resultados e buscar identificação para inferir o efeito dos debates na adoção de políticas.

## Reproducibilidade

Base geradora: `painel_deputado_semana.csv` do workflow GitHub Actions do piloto de enchentes. As tabelas completas e os resultados numéricos estão no relatório PDF/DOCX e pacote de análise disponibilizado na conversa. O código usa pandas e statsmodels e reproduz sete variáveis dependentes, tendências semanais, placebos e sensibilidade por UF. Nenhuma estimativa derivou de dados simulados.