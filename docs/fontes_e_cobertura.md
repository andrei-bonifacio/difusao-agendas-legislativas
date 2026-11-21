# Fontes, cobertura e limites do corpus

Inventário documental: 20/11/2026. **Fonte documentada não significa extração histórica concluída.**

| Instituição | Fonte oficial | Integração atual | Limitação |
| --- | --- | --- | --- |
| Câmara dos Deputados | https://dadosabertos.camara.leg.br/swagger/api.html | Coleta auditável por deputado, por mês, e runner histórico 2019–2025; conversão de RTF/Base64 | Cobertura declarada por mês (`completa`/`parcial`/`amostra`); o corpus integral depende de executar o runner |
| Senado Federal | https://legis.senado.leg.br/dadosabertos/api-docs/swagger-ui/index.html | Coleta por intervalo de datas e texto integral opcional | Validar estrutura da resposta real antes de execução em massa |
| Assembleia Legislativa de MG | https://dadosabertos.almg.gov.br/documentacao/index | Inventariada; integração de CSV previamente preparado | API exige ao menos 1 segundo entre requisições, duas simultâneas no máximo |
| Assembleia Legislativa de SP | https://transparencia.al.sp.gov.br/atividade-parlamentar/atuacao-parlamentar/sessoes-plenarias | Inventariada; integração de CSV previamente preparado | Sem extrator automático validado |
| Câmara Municipal de São Paulo | https://www.camara.sp.gov.br/atividade-legislativa/registro-parlamentar/ | Inventariada; integração de CSV previamente preparado | Transcrições por sessão exigem segmentação dos oradores |
| Outras câmaras municipais e assembleias | Portais a inventariar | Não integradas | Formato e direitos de acesso variáveis |

## Esquema mínimo do corpus

- id_registro: hash determinístico.
- fonte, esfera, casa, uf, municipio: origem institucional/geográfica.
- id_orador, nome_orador, partido: orador e filiação, quando disponíveis.
- data_hora, tipo_registro, id_evento: metadados da fala.
- resumo, texto, qualidade_texto: distingue resumo de transcrição.
- url_fonte, id_externo, extra: auditoria e proveniência.

Filiação partidária contemporânea **não** deve ser usada para preencher automaticamente a filiação histórica do orador. Campo nulo significa não verificado.

## Comandos de referência

~~~bash
python -m pip install -e .
python scripts/coletar_corpus.py camara --ids 204532 --inicio 2025-01-01 --fim 2025-01-31 --max-paginas 1
python scripts/coletar_corpus.py senado --inicio 2025-03-10 --fim 2025-03-10 --limite 10 --texto-integral
python scripts/coletar_corpus.py auditar
~~~

CSV oficial de assembleia ou câmara municipal: colunas data_hora, url_fonte e texto ou resumo; adicionais possíveis: id_externo, id_orador, nome_orador, partido, uf, municipio, tipo_registro, id_evento. Exemplo de uso:

~~~bash
python scripts/coletar_corpus.py importar-csv --entrada /caminho/arquivo.csv --fonte cms_sp --casa camara_municipal_sp --esfera municipal
~~~

**Não importar registros sem URL oficial ou proveniência verificável.** Dados importados recebem rótulo de texto ainda não auditado.

## Convenções metodológicas

1. Não usar resumo como se fosse texto integral.
2. Separar análise de sentimento de detecção de posicionamento.
3. Deduplicar registros por ID estável e reter versão com texto mais completo.
4. Medir separadamente cobertura, faltantes, qualidade e evolução da cobertura por casa.
5. Não interpretar associação temporal entre casas como prova de influência.
6. Documentar competência legislativa específica por eixo antes de comparar leis de diferentes esferas.
7. Preservar links e IDs de origem para revisão humana.

## Referências

- FAQ Câmara (Base64, RTF Windows-1252): https://dadosabertos.camara.leg.br/faq/faq-home.html
- API Senado: https://legis.senado.leg.br/dadosabertos/api-docs/swagger-ui/index.html
- Regras ALMG: https://dadosabertos.almg.gov.br/documentacao/index
