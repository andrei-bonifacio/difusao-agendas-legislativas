# Difusão de agendas legislativas no Brasil

Pesquisa aplicada de **processamento de linguagem natural (PLN), Ciência Política e Econometria** sobre como agendas e argumentos circulam entre instituições legislativas e se relacionam à **formulação, tramitação e aprovação de políticas públicas**. O período histórico-alvo é **2019–2025**.

**Escopo temático:** saúde; educação; segurança pública; tributação; políticas sociais; pautas morais e de costumes. **Não** há indicadores econômicos como resultados do projeto.

**Universo nacional obrigatório:** 26 assembleias legislativas estaduais + Câmara Legislativa do Distrito Federal + câmaras municipais das 26 capitais estaduais + Câmara dos Deputados + Senado = **55 casas**. Brasília não tem câmara municipal: a CLDF exerce competências distritais de natureza estadual e municipal. Inventariar uma instituição **não** significa coletar suas sessões.

**Dupla validação escrita/audiovisual:** identificar sessões e intervenções registradas em mais de uma fonte e mantê-las vinculadas sem contagem duplicada. Correspondências prováveis e gravações sem vinculação confirmada **não** entram como falas adicionais. A infraestrutura inicial está documentada em [Plano nacional e dupla validação](docs/plano_nacional_dupla_validacao.md), com sequência proposta de PRs #10–#21.


> **Estado do projeto (20/11/2026): em desenvolvimento, com cobertura ainda parcial.** O [PR #6](https://github.com/andrei-bonifacio/difusao-agendas-legislativas/pull/6) já foi incorporado à `main`; esta etapa acrescenta a coleta oficial de proposições federais sem criar outro pipeline. O projeto **não concluiu** a coleta de todas as casas, não validou modelos supervisionados de sentimento/posicionamento e **não identificou causalmente** efeitos dos discursos sobre leis ou programas. Não confundir os resultados do piloto RS/2024 com os resultados da pesquisa multinível.

## 1. Pergunta de pesquisa

Como temas, posicionamentos e argumentos políticos se disseminam entre a **Câmara dos Deputados, o Senado, as assembleias legislativas e as câmaras municipais**, e em que medida essa circulação está associada a **proposições, decisões e normas de políticas públicas**?

O desenho separa três níveis de evidência: (i) prevalência temática e mudanças discursivas; (ii) associação temporal entre casas e eventos legislativos; (iii) inferência causal, **somente** com um desenho de identificação defensável e dados adequados. Os modelos atuais pertencem sobretudo às duas primeiras categorias.

## 2. Fontes e cobertura

| Fonte | Conteúdo implementado | Período-alvo / observações |
| --- | --- | --- |
| Câmara dos Deputados | API oficial; discursos por parlamentar com auditoria por deputado, dados de deputados e **proposições por mês** | Proposições com paginação e deduplicação; discursos com cobertura `completa`/`parcial`/`amostra`; o corpus integral depende do runner 2019–2025 |
| Senado Federal | API oficial e importação opcional de corpus derivado com SHA-256 | Corpus derivado disponível para 2019–jan./2023; não representa todo 2019–2025 |
| Assembleia Legislativa de Minas Gerais (ALMG) | Pesquisa oficial de pronunciamentos | Coleta mensal de **resumos/metadados**, não transcrições integrais |
| Proposições da ALMG | Tentativa de exportação CSV anual | Fonte retornou **sem conteúdo/HTTP 204** nas auditorias; não declarar número zero de projetos |
| Câmara Municipal de São Paulo (SPLegis) | Projetos normativos e registros de encerramento | API anual 2019–2025; **encerramento não implica promulgação** |
| Outras assembleias e câmaras municipais | Inventário / expansão pendente | Não afirmar cobertura nacional ou difusão territorial completa |

Os dados das diferentes casas **não são homogêneos**: uma transcrição integral não equivale a um resumo de pronunciamento, e uma ementa não equivale ao texto de um debate. Os comparativos devem levar em conta a natureza do documento, a cobertura temporal, a existência de autores identificados e as competências legais de cada esfera.

**Bloqueios de acesso documentados:** consulta ao catálogo ParlaIbero-BR no Harvard Dataverse retornou HTTP 403; tentativa de exportação anual de proposições da ALMG retornou HTTP 204/sem conteúdo. As rotinas de auditoria registram esses problemas sem imputar dados fictícios. Consulte [inventário de fontes](docs/fontes_e_cobertura.md) e [ADR 0001](docs/adr/0001-arquitetura-rastreabilidade-e-relato-integral.md).

## 3. Como o projeto está organizado

~~~text
.
├── .github/workflows/          # Testes, sondagens e execução histórica via Actions
├── config/                     # Eixos e fontes, ainda a harmonizar com código analítico
├── docs/
│   ├── adr/                    # Decisões de arquitetura e metodologia
│   ├── fontes_e_cobertura.md
│   └── piloto_causal.md        # Estudo anterior, distinto da pesquisa principal
├── src/legis/
│   ├── coleta/                 # Clientes e conectores de APIs
│   ├── corpus_multinivel.py    # Fontes e padronização por instituição
│   ├── especificacoes.py       # Fonte única da grade de 630
│   ├── analise_publicacao.py   # Promulgação municipal, logit e Cox
│   ├── normalizacao.py
│   └── analise_multinivel.py   # Relações temporais e classificação lexical
├── scripts/
│   ├── coleta_multinivel.py
│   ├── coletar_camara_historica.py
│   ├── coletar_serie_historica.py  # inclui camara_proposicoes
│   ├── importar_senado_2019_2023.py
│   ├── importar_proposicoes_almg.py
│   └── rodar_analises_multinivel.py
├── tests/                      # Testes unitários (os existentes)
├── piloto/                     # Prova de conceito RS/2024, NÃO é a pesquisa principal
├── app/                        # Interfaces exploratórias anteriores (não são painel final)
├── data/                       # Dados locais fora do versionamento Git
└── pyproject.toml
~~~

## 4. Instalação e testes

É necessário **Python 3.11 ou superior**, acesso à internet para coletas e acesso aos portais oficiais. No Windows, usar Anaconda Prompt, PowerShell ou terminal configurado com Python.

~~~bash
git clone https://github.com/andrei-bonifacio/difusao-agendas-legislativas.git
cd difusao-agendas-legislativas
git switch main
python -m pip install -e .
python -m unittest discover -s tests -v
~~~

Para análise dos arquivos coletados:

~~~bash
python -m pip install pandas numpy statsmodels pyarrow
~~~

Os scripts históricos podem transferir muitos dados e levar tempo; comece sempre por um recorte limitado e confira as restrições de cada fonte.

## 5. Exemplos de execução

### Uma sondagem de um mês (sem iniciar coleta integral)

~~~bash
python scripts/coleta_multinivel.py --ano 2025 --mes 3 --fontes senado almg camara --max-deputados 4
~~~

A fonte Câmara usa `coletar_mes_camara`: grava `camara.jsonl`,
`camara_auditoria.json` e `manifesto.json` em `data/multinivel/2025/03/`. Cada
deputado da legislatura recebe um registro de auditoria com status
`ok_com_discursos`, `ok_sem_discursos` ou `erro`. O manifesto declara
`cobertura_camara` como `completa`, `parcial` ou `amostra`; com
`--max-deputados 4` a cobertura é `amostra`, não uma alegação de lista
completa. A execução do Senado nessa rotina **não** solicita o texto integral.


### Proposições da Câmara dos Deputados (coletor integrado)

A consulta utiliza **o mesmo núcleo** `src/legis/corpus_multinivel.py` que as outras fontes, sem incorporar `scripts/coletar_historico.py` do PR #5.

~~~bash
# Um mês de proposições federais (API oficial)
python scripts/coleta_multinivel.py --ano 2025 --mes 3 --fontes camara_proposicoes

# Histórico de proposições federais por meses, de 2019 a 2025
python scripts/coletar_serie_historica.py --fonte camara_proposicoes --inicio 2019 --fim 2025
~~~

A execução histórica de `camara_proposicoes` escreve os mesmos arquivos JSONL e manifestos por `ano/mês`, e acrescenta **checkpoint por SHA-256** e escrita atômica. Meses concluídos e verificados são ignorados em reexecuções. Uma página cheia com IDs repetidos ou o esgotamento do limite de páginas interrompem a coleta **sem declarar cobertura completa**. Ementa é registrada como **ementa**, não como texto integral. Não se deve confundir essas proposições com pronunciamentos da Câmara.

O PR #5 foi substituído por esta integração; seus scripts independentes não devem ser executados em paralelo com o pipeline multinível.

### Coletas históricas específicas

~~~bash
# 2019–2025: resumos de pronunciamentos da ALMG
python scripts/coletar_serie_historica.py --fonte almg --inicio 2019 --fim 2025

# 2019–2025: projetos normativos da Câmara Municipal de São Paulo
python scripts/coletar_serie_historica.py --fonte cmsp_projetos --inicio 2019 --fim 2025

# 2019–2025: encerramentos municipais, a interpretar pelo motivo
python scripts/coletar_serie_historica.py --fonte cmsp_encerrados --inicio 2019 --fim 2025

# 2019–jan./2023: corpus derivado do Senado, conferindo SHA-256
python scripts/importar_senado_2019_2023.py

# Tentativa de exportação ALMG; erros/falta de resposta são registrados
python scripts/importar_proposicoes_almg.py --inicio 2019 --fim 2025
~~~

### Câmara dos Deputados auditada, mês a mês

~~~bash
# 2019-01 a 2025-12; para cada mês grava discursos, auditoria e manifesto
python scripts/coletar_camara_historica.py --inicio 2019-01 --fim 2025-12 \
    --falhar-se-incompleto
~~~

O runner percorre os meses em ordem, retoma meses já completos e reescreve
`data/multinivel/cobertura_camara.csv` depois de cada mês. A tabela tem as
colunas `ano,mes,esperados,com_discursos,sem_discursos,erros,discursos,textos_integrais,completo,status`.
Um mês com falha continua no acervo; nada é apagado e nenhum erro vira zero.
Com um acervo já baixado, `--tabela-somente` reconstrói a tabela sem consultar
a rede.

**Atenção:** coletas históricas diferentes não devem sobrescrever dados de uma mesma fonte sem reconciliação e verificação de integridade. O fluxo ainda precisa de aperfeiçoamentos para execução incremental robusta, consolidação e armazenamento durável.

### Gerar a grade de 630 especificações e o relatório integral

~~~bash
python scripts/rodar_analises_multinivel.py --dados data/multinivel --saida resultados/multinivel
~~~

Arquivos produzidos:

| Arquivo | Conteúdo |
| --- | --- |
| `cobertura_fontes.csv` | Cobertura e qualidade dos períodos/fonte encontrados nos manifestos |
| `atencao_instituicoes_temas.csv` | Indicadores de atenção temática por casa e mês elegível |
| `TODAS_AS_630_ESPECIFICACOES.csv` | **Todas as 630 especificações**, inclusive não significativas ou não estimáveis |
| `MANIFESTO_REPRODUCAO.json` | sha256 de cada insumo, commit quando disponível, versões e grade declarada |
| `resumo.json` | Contagens por bloco e por status |
| `RELATORIO_INTEGRAL.md` | Uma seção por especificação, com o motivo das não estimáveis |

A grade é derivada, não escrita à mão. Quatro instituições com série própria
(Câmara dos Deputados, Senado, ALMG e proposições da CMSP) formam 4 × 3 = 12
pares ordenados origem-destino. O bloco temporal é 12 pares × 6 eixos × 4
defasagens × 2 modelos = **576**. O logit é 6 eixos × 3 amostras × 2 controles
de tipo = **36**. O Cox é 6 eixos × 3 amostras = **18**. Total: **630**. A nota
entregue relata 192 modelos temporais estimáveis e 384 não estimáveis;
192 + 384 = 576.

**630 não significa 630 estimativas válidas.** Cada linha indica seu `status` e,
quando aplicável, coeficiente, erro-padrão, intervalo de confiança, p-valor,
q-valor de Benjamini–Hochberg, observações e motivo da não estimação. Com um
diretório de dados vazio, o script ainda grava as 630 linhas com
`status="nao_estimavel"` e `motivo="Insumo ausente"`. O comando termina com erro
se a contagem por bloco divergir de 576/36/18.

A série mensal da CMSP usa a data de apresentação de cada projeto, não a pasta
do manifesto anual. As datas do corpus passam por `legis.datas`, que distingue
`dd/mm/aaaa` de ISO antes de converter. Projeto sem encerramento entra no Cox
censurado em 2025-12-31 e, no logit, conta como não promulgado até essa data.
Ajuste sem convergência e desenho com colinearidade ficam como não estimáveis,
com o motivo escrito.

**Compromisso editorial:** nenhum modelo é eliminado por resultado não significativo, sinal inesperado ou falha de identificação. “Não estimável” **não é** “estimado como zero”. A classificação lexical atual ainda requer validação humana; as regressões são **associativas, não prova de causalidade**.

## 6. GitHub Actions, artefatos e reprodução

Em **Actions**, o workflow [Pesquisa histórica 2019–2025](.github/workflows/pesquisa-historica.yml) executa jobs separados para as fontes configuradas e cria tabelas/modelos quando dados estão disponíveis. Há workflows de teste, auditoria de fontes e coletas-piloto. Algumas integrações podem permanecer **indisponíveis**; veja os manifestos e a conclusão do job correspondente.

Os arquivos brutos, grandes corpus e artefatos de análise **não são versionados integralmente no Git**. Os artefatos de Actions têm **retenção temporária** (30 dias em parte dos workflows). Baixe-os ou arquive-os de forma persistente, preservando manifestos, versões do código, datas e links de origem. A escolha da infraestrutura definitiva de armazenamento ainda está pendente.

## 7. Limitações metodológicas

- A relação entre agenda discursiva e tramitação não deve ser confundida com efeito causal sobre aprovação ou execução de políticas.
- A unidade de análise e a natureza textual variam por fonte; fontes sem transcrição integral não podem ser tratadas como se tivessem.
- A taxonomia atual é heurística; sentimento, *stance detection*, similaridade semântica e redes de citações ainda exigem validação, e parte dessas etapas não foi implementada.
- A cobertura estadual e municipal está incompleta, assim como a ligação individualizada entre discursos, proposições, votos e normas.
- O relatório deve preservar **inclusive resultados sem significância**, intervalos que cruzam zero e diagnósticos desfavoráveis.

O método e seus trade-offs estão registrados em [ADR 0001 — Arquitetura, rastreabilidade e relato integral](docs/adr/0001-arquitetura-rastreabilidade-e-relato-integral.md).

## Plano nacional e rastreabilidade

A partir do PR #10, o universo dos 53 legislativos subnacionais está inventariado em `config/instituicoes_nacionais.json`. O script `scripts/auditar_dupla_validacao.py` gera o catálogo e concilia arquivos locais de sessões e intervenções. **Ele não faz download de vídeos, não transcreve sessões e não confirma cobertura dos 53 legislativos.**

~~~bash
python scripts/auditar_dupla_validacao.py --saida resultados/auditoria_nacional
~~~

Veja o [roteiro completo e esquema de dupla validação](docs/plano_nacional_dupla_validacao.md).

## Extração oficial escrita — PR #11

O módulo `src/legis/registros_escritos.py` implementa extração de
pronunciamentos HTML da ALMG, documentos HTML com seletores auditados e
PDFs oficiais. O coletor `scripts/coletar_registros_escritos.py` conserva
os documentos originais, gera manifestos por URL e uma matriz de 53
casas × 7 anos, **sem atribuir cobertura de ano completo a uma amostra**.
O texto é tratado como documento-fonte; a segmentação de intervenções,
revisão de apartes e comparação com vídeo ficam para etapas futuras.

~~~bash
python scripts/coletar_registros_escritos.py --entrada config/amostra_documentos_escritos.jsonl --limite 1 --saida data/registros_escritos_piloto
~~~

Veja os limites e detalhes de fontes em [Extração de registros escritos](docs/extração_registros_escritos.md).
O escopo nacional de 55 casas continua obrigatório, mas somente os
domínios de ALMG, ALESP e CMSP estão inicialmente identificados; isso
**não** significa coleta dessas três séries históricas por completo.

## 8. Próximos passos

1. Completar e auditar a cobertura histórica federal e expandir a estadual/municipal, sem mesclar fontes incompatíveis.
2. Construir vínculos verificáveis entre pronunciamentos, proposições, votações, aprovações e normas.
3. Harmonizar a taxonomia dos seis eixos e validar o PLN com amostra anotada.
4. Reexecutar análises documentadas com tratamentos adequados à cobertura, robustez e identificação.
5. Consolidar um **relatório econométrico integral**, inclusive com estimativas não significativas ou impossíveis de estimar.
6. **Somente depois** definir visualizações e dashboard da pesquisa completa.

---

**Escopo e honestidade científica:** este repositório é um trabalho em evolução. O conteúdo histórico disponível permite análises parciais de associação; não há ainda evidência causal consolidada de que a difusão de discursos entre os três níveis do Legislativo tenha produzido mudanças em políticas públicas.
