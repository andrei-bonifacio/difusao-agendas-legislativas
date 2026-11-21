# PR #11 — Extração de registros escritos oficiais (2019–2025)

**Escopo: infraestrutura multi-institucional e sondagem documental, não corpus
nacional concluído.** O universo continua sendo 26 assembleias estaduais,
CLDF e as câmaras das 26 capitais, além de Câmara e Senado em fluxos próprios.
O PR #10 introduziu o inventário das 53 casas subnacionais e a dupla validação;
esta etapa inicia a coleta efetiva de **documentos escritos**, preservando seus
originais para confronto futuro com gravações.

## 1. Fontes e situações verificadas

- **ALMG — discursos individuais integrais (HTML):**
  https://www.almg.gov.br/atividade-parlamentar/plenario/pronunciamentos
  e exemplo oficial:
  https://www.almg.gov.br/pronunciamentos/deputado-leleco-pimentel/2024-02-20/49285
  A página permite extrair o texto completo depois do cabeçalho "Palavras do
  deputado", sem interpretar o **resumo** como transcrição.
- **ALMG — Diário do Legislativo (PDF):**
  https://diariolegislativo.almg.gov.br/2024/L20240222.pdf
  Uma edição reúne atas, discursos, tramitações e propostas. **Não** deve ser
  contabilizada como intervenção individual nem como evidência de que o ano
  inteiro foi obtido. Esse PDF serve para testar documentos multipágina.
- **ALESP — catálogo anual de sessões plenárias:** https://www.al.sp.gov.br/alesp/sessoes-plenarias/
  com páginas para 2019–2025. O parser específico do detalhamento e sua
  paginação ainda precisam de adaptação e prova com páginas reais.
- **CMSP — registro taquigráfico:**
  https://www.camara.sp.gov.br/atividade-legislativa/registro-parlamentar/
  e registros das sessões:
  https://www5.camara.sp.gov.br/atividade-legislativa/sessao-plenaria/registro-das-sessoes/
  Há possibilidade de consulta/download; parser da sessão e segmentação dos
  oradores ainda **não foram validados**.

As **demais 50 casas** continuam com a política de domínios vazia,
precisando de auditoria específica de portal e formato. Isso **não**
significa indisponibilidade documental, apenas fonte ainda não habilitada.

## 2. Política de origem e qualidade

- `config/fontes_escritas_nacionais.json` acompanha as **53 casas**.
  Domínios precisam de identificação institucional explícita para permitir
  extração; um domínio não auditado provoca erro e não importa qualquer dado.
- URLs devem ser HTTPS, com caminho documental válido. Não basta fornecer a
  página inicial de uma casa.
- Para HTML da ALMG, o conteúdo começa após marcador do pronunciamento e
  interrompe antes do rodapé. Se não for possível localizar o marcador
  ou o corpo, o script sinaliza erro, sem recorrer ao resumo.
- Outros documentos HTML exigem **seletor CSS específico** previamente
  inspecionado, nunca a seleção genérica do `body` ou `main`.
- PDFs são extraídos com pypdf, preservando a edição bruta. PDF digitalizado
  sem texto é sinalizado como necessitando OCR; **não** se inventa transcrição.
- O documento gerado é sempre um **registro fonte**, e não uma observação
  econométrica ou uma fala contabilizada. Identificação de orador, apartes,
  vinculação com vídeo e segmentação virão após validação.

## 3. Como executar

Instalação e testes:

~~~bash
python -m pip install -e .
python -m unittest discover -s tests -v
~~~

Sondagem limitada ao pronunciamento oficial individual da ALMG:

~~~bash
python scripts/coletar_registros_escritos.py \
  --entrada config/amostra_documentos_escritos.jsonl \
  --limite 1 --saida data/registros_escritos_piloto
~~~

Sondagem dos dois formatos (HTML e PDF oficial da ALMG):

~~~bash
python scripts/coletar_registros_escritos.py \
  --entrada config/amostra_documentos_escritos.jsonl \
  --saida data/registros_escritos_piloto
~~~

Para outras casas, fornecer JSONL com linhas como:

~~~json
{
  "casa_id": "alesp",
  "url_fonte": "https://www.al.sp.gov.br/alesp/sessoes-plenarias/",
  "formato": "html",
  "seletor_css": "#seletor-VALIDADO-de-um-documento-de-sessao",
  "data_documento": "2024-02-20"
}
~~~

**Esse JSON é somente um modelo de esquema, não um exemplo pronto para rodar.**
É preciso substituir por URL de um documento de sessão real e pelo seletor
efetivamente verificado. A URL de catálogo por si só não é transcrição.

### Descoberta inicial de pronunciamentos ALMG

Existe um utilitário **separado da extração** para navegar resultados escritos
por intervalo e página, usando os filtros do portal. Ele produz um JSONL de
**URLs candidatas** (não falas nem corpus completo):

~~~bash
python scripts/descobrir_pronunciamentos_almg.py \
  --inicio 2024-02-20 --fim 2024-02-20 --max-paginas 2 \
  --saida data/descoberta_almg

python scripts/coletar_registros_escritos.py \
  --entrada data/descoberta_almg/documentos_candidatos.jsonl \
  --saida data/registros_escritos_piloto
~~~

O arquivo `manifesto_descoberta.json` distingue última página observada,
limite de paginação, repetição, ausência de links e erros. Uma página sem
botão de continuação não prova retrospectivamente a completude do intervalo.
**Os parâmetros e o comportamento real do formulário devem ser validados**
antes de uma coleta integral de 2019–2025. Sem validação da cobertura
independente, nenhum mês recebe status de completo.

### Arquivos gerados

| Arquivo | Interpretação |
| --- | --- |
| `documentos_escritos.jsonl` | Metadados + texto com origem e método |
| `fontes_para_pareamento.jsonl` | Catálogo escrito para pareamento de sessões do PR #10; datas não verificadas ficam vazias |
| `brutos/<sha256>.html/.pdf` | Conteúdo original, sem perda por limpeza |
| `auditoria_documentos.jsonl` | Sucesso ou erro **por URL** |
| `cobertura_53_casas_2019_2025.csv` | Todas as 371 células casa–ano; amostra ≠ ano completo |
| `resumo.json` | Totais de documentos efetivos, erros e **zero falas individualizadas** nesta etapa |

Os arquivos brutos devem ter armazenamento persistente fora do GitHub, pois
artefatos de Actions têm prazo de retenção. Falha de acesso nunca significa
zero discurso. Uma gravação e um PDF do mesmo evento não são tratados como
intervenções diferentes; a conciliação de sessões do PR #10 entra depois.

## 4. Falhas de rede no GitHub Actions (21/11/2026)

A tentativa de sondagem de um pronunciamento oficial da ALMG retornou
`URLError: <urlopen error [Errno 101] Network is unreachable>` no runner
do GitHub Actions. A URL continua identificada como página oficial; a
falha é de **conectividade da execução**, não comprova ausência de
pronunciamento nem erro do texto na fonte.

O workflow passa a distinguir **duas verificações independentes**:
- `validar-parsers-e-cobertura`: testes offline e matriz das 53 casas ×
  7 anos; obrigatória e sem acesso à rede.
- `sondagem-externa-almg`: tentativa de consultar a página da ALMG com
  timeout curto, seguida de diagnóstico auditável. Se a rede estiver
  inacessível, o job emite aviso explícito, registra **zero documentos
  extraídos** e **não aprova a coleta externa**.

O coletor distingue `rede_indisponivel` de `extracao_ou_fonte` no
`auditoria_documentos.jsonl`. O programa retorna exit code **3** quando
todas as tentativas falham por rede, **2** para outros erros e **0**
quando a lista fornecida foi processada sem falhas. A distinção é de
**diagnóstico**, nunca de cobertura.

Exemplo de sondagem sem múltiplos timeouts:

~~~bash
python scripts/coletar_registros_escritos.py \
  --entrada config/amostra_documentos_escritos.jsonl --limite 1 \
  --tentativas 1 --timeout 15 --saida data/registros_escritos_piloto
~~~

Para concluir a validação real, é necessário executar o coletor em um
ambiente com conectividade ao portal e conferir o manifesto com
`documentos_extraidos=1`, o HTML bruto, o texto e o SHA-256. Um check
verde nos **testes offline** não é prova de extração real.

## 5. Próximas implementações

O PR #12 catalogará as gravações; o PR #13 cuidará de ASR e diarização de
lacunas. Os PRs #15 e #16 auditarão e adaptarão os índices HTML/PDF de todas
as instituições subnacionais; não se extrapolará o êxito do parser ALMG para
outros portais sem inspeção. O PR #17 vinculará os documentos revisados às
intervenções e aos dados legislativos já coletados.

**Amostras de documentação não são denominadores para modelos de difusão.**
A publicação de estimativas depende de cobertura temporal/institucional
demonstrada e unidades textuais comparáveis.
