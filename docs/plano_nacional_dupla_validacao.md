# Plano nacional 2019–2025: fontes escritas, gravações e não duplicação

**Situação: planejamento e infraestrutura inicial, NÃO coleta nacional concluída.**
Abrangência-alvo: Câmara dos Deputados, Senado, 26 assembleias legislativas,
Câmara Legislativa do DF e câmaras municipais das 26 capitais estaduais:
**55 instituições, 53 subnacionais**. Brasília não possui câmara municipal,
e a CLDF exerce competências estaduais e municipais.

## Roteiro de pull requests (ordem proposta)

| PR | Entrega | Critério de aceite |
| --- | --- | --- |
| #10 | Inventário de 53 casas e base para dupla validação | IDs únicos, pareamento conservador, teste de não duplicação |
| #11 | Extração de registros escritos e taquigrafia | Proveniência, paginação, recortes de 2019–2025 e cobertura auditável |
| #12 | Inventário de gravações e metadados audiovisuais | URLs de mídia, sessão, direitos e alternativas de acesso registrados |
| #13 | ASR, diarização, alinhamento e revisão de trechos | Métricas por casa, falas com revisão e lacunas preservadas |
| #14 | Corpus federal íntegro | Câmara e Senado 2019–2025 com manifesto por mês/documento |
| #15 | Expansão às 27 casas estaduais/distrital | Dados ou motivo comprovado de indisponibilidade por casa/ano |
| #16 | Expansão às 26 câmaras das capitais | Dados ou motivo comprovado de indisponibilidade por câmara/ano |
| #17 | Vínculo entre falas, projetos, votações e normas | IDs legislativos e status verificáveis sem equivalências falsas |
| #18 | Classificadores e análise discursiva | Taxonomia de seis eixos validada; avaliação de stance/argumentos |
| #19 | Estudos econométricos e robustez | Especificações, nulos, falhas e diagnósticos integralmente reportados |
| #20 | Relatório metodológico e resultados | Todos os resultados com limitações e versões de corpus |
| #21 | Dashboard nacional | Apenas após a validação das análises |

A ordem de PRs não é uma afirmação de que todas as fontes estarão disponíveis.
A indisponibilidade deve ser demonstrada e documentada, nunca preenchida com zeros.
Nenhuma conclusão nacional pode decorrer apenas de dois casos estaduais/municipais.

## 1. Universo institucional

O arquivo [config/instituicoes_nacionais.json](../config/instituicoes_nacionais.json)
contém as **26 unidades estaduais**, com uma assembleia e uma câmara da capital
cada, mais a **CLDF**. Fonte escrita ou vídeo com URL nula significa **a localizar**,
não inexistência da fonte. URLs indicadas são pontos de partida institucionais;
a presença de um link não prova download, transcrição ou cobertura histórica.

A situação institucional do inventário começa como "nao_auditada" para evitar
atribuir cobertura a casas antes de medir: (i) anos e meses encontrados,
(ii) tipos de documentos, (iii) qualidade/integralidade, (iv) sessões ausentes,
(v) permissões e estabilidade do acesso, (vi) comparação escrita/audiovisual.

A CLDF só é contada **uma vez**; avaliações de suas competências estaduais e
municipais podem ser separadas analiticamente, não duplicadas como instituições.

## 2. Unidade de análise e modelo de identidade

A estrutura deve preservar três níveis:

- **Sessão**: evento legislativo da casa, com tipo, data e identificação oficial.
- **Intervenção**: fala individual, inclusive apartes, perguntas e respostas.
- **Fonte**: documento, gravação, legenda ou transcrição referente à sessão/fala.

No inventário de fontes, use os seguintes campos por linha JSONL:

~~~json
{
  "id_fonte": "cms_sp_ata_001",
  "casa_id": "cmsp",
  "modalidade": "escrita",
  "data_sessao": "2024-09-12",
  "tipo_sessao": "plenaria",
  "numero_sessao": 34,
  "legislatura": "18",
  "url_fonte": "https://www5.camara.sp.gov.br/atividade-legislativa/registro-parlamentar/"
}
~~~

Uma segunda fonte audiovisual com metadados compatíveis recebe apenas o estado
**candidato_por_metadados**. A data ou o nome do orador **não** demonstram
a identidade de duas falas. Sessões sem número de sessão explícito ficam sem
pareamento automático; revisão pode construir chaves mais robustas posteriormente.

## 3. Reconciliação de intervenções

Cada intervenção em JSONL precisa de: casa_id, id_sessao, modalidade,
id_fonte, id_registro_fonte, url_fonte, texto, qualidade_texto e, quando houver,
id_orador, id_intervencao_oficial e/ou id_reconciliacao + vinculo_verificado.

Exemplo: uma nota taquigráfica revisada e um segmento de vídeo da mesma fala,
**depois de verificação efetiva**, compartilham id_reconciliacao e
vinculo_verificado=true. Só então viram uma observação com **duas fontes**.
A versão oficial revisada prevalece como texto para a análise padrão;
a variante automática continua rastreável em sua fonte de origem.
Quando dois registros divergem em id_orador, a união é bloqueada.

**Regras conservadoras já implementadas:**

1. O mesmo identificador oficial de intervenção na mesma sessão pode ser
   consolidado entre fontes escritas, se não houver conflito de oradores.
2. Vídeos, legendas e ASR **sem vínculo confirmado** não geram nova observação
   analítica. São preservados para análise posterior.
3. O vínculo manual entre fontes usa chave de reconciliação explícita; não se
   presume identidade por similaridade semântica ou proximidade temporal.
4. Registros faltantes, sem origem ou em conflito permanecem auditáveis, mas
   não se transformam em contagens artificiais de discursos.
5. Vídeo integral pode conter intervenções omitidas no texto; só passam a
   observações ao serem individualizadas e conferidas.
6. O código atual **não altera automaticamente** as 432 especificações
   históricas; a integração do corpus validado às séries será tratada no PR #17.

## 4. Execução do inventário e da dupla validação

~~~bash
python -m unittest discover -s tests -v

# Gera o inventário de 53 casas; sem downloads ou transcrições
python scripts/auditar_dupla_validacao.py --saida resultados/auditoria_nacional

# Depois de obter JSONL de sessões e intervenções efetivamente coletadas
python scripts/auditar_dupla_validacao.py \
    --fontes data/minhas_fontes.jsonl \
    --intervencoes data/minhas_intervencoes.jsonl \
    --saida resultados/auditoria_nacional
~~~

Saídas: inventario_53_casas.csv, sessoes_candidatas.jsonl,
intervencoes_conciliadas.jsonl, resumo.json. O resumo separa total de casas
**planejadas** do total de documentos/falas **efetivamente fornecidos**.

## 5. Prioridades de extração e permissões

Priorizar a **transcrição oficial da sessão** quando existente e completa;
em seguida, usar áudio/vídeo institucional para encontrar apartes omitidos,
validar locutores e complementar lacunas. Nunca iniciar uma transcrição massiva
antes de comparar com registros escritos.

A Câmara Municipal de São Paulo mantém registros taquigráficos de sessões
e audiências:
https://www5.camara.sp.gov.br/atividade-legislativa/registro-parlamentar/

A ALMG dispõe de material institucional e API:
https://dadosabertos.almg.gov.br/documentacao/index

A ALESP publica acesso a sessões:
https://transparencia.al.sp.gov.br/atividade-parlamentar/atuacao-parlamentar/sessoes-plenarias

Não inferir disponibilidade de transcrições completas para os 53 legislativos
sem verificação individual. Para o YouTube, listar vídeos/canais via API
não equivale a poder baixar legendas: a API oficial exige permissões apropriadas
sobre a faixa. Dar preferência a acervos institucionais com licença/acesso
compatível e a arquivos fornecidos diretamente pelas casas. Respeitar termos
de acesso, privacidade, limites e direitos de terceiros.

## 6. Critérios da cobertura nacional

A cobertura será medida por **instituição × ano × tipo de documento**.
Cada célula terá um estado: coletado_auditado, parcialmente_coletado,
nao_disponivel_comprovado, erro_de_acesso ou pendente_de_coleta.

O projeto manterá tanto uma **base nacional de disponibilidade** (53 casas)
quanto um **painel analítico elegível**, possivelmente menor, sem imputar
zero onde não há dado. Os resultados devem apresentar viés de cobertura,
diferenças institucionais e de competências legislativas, além da
sensibilidade dos achados à qualidade textual e à ausência de documentos.
