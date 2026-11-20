# Difusão de agendas legislativas

Pesquisa sobre circulação de debates, argumentos e propostas de políticas públicas entre Câmara dos Deputados, Senado, assembleias e câmaras municipais brasileiras.

**Estado atual: infraestrutura e coletores-piloto federais. Não há resultados empíricos validados de PLN ou causalidade.**

## Seis eixos

Saúde; educação; segurança pública; tributação; políticas sociais; pautas morais e de costumes.

## Ambiente

Python 3.11+. Para instalar a biblioteca e executar os testes:

~~~bash
python -m pip install -e .
python -m unittest discover -s tests -v
~~~

## Coletar e padronizar (pilotos)

Atenção: cada comando faz requisições reais às APIs públicas (é necessária conexão à internet). Limites explícitos evitam sobrecarga. A saída fica em data/processed/corpus.jsonl, fora do Git.

~~~bash
# Câmara Federal: período e número de deputados/páginas limitados
python scripts/coletar_corpus.py camara --inicio 2025-01-01 --fim 2025-01-31 --limite-deputados 5 --max-paginas 1

# Senado: amostra pequena de um dia, com transcrição quando disponível
python scripts/coletar_corpus.py senado --inicio 2025-03-12 --fim 2025-03-12 --limite 10 --texto-integral

# Verificar duplicatas, faltantes e proporção de textos completos
python scripts/coletar_corpus.py auditar
~~~

Os registros são padronizados com origem institucional, autor (quando fornecido), data, texto, qualidade, URL e ID determinístico. Novas coletas são deduplicadas.

O coletor da Câmara pode decodificar Base64/RTF para texto, mas não inventa transcrições onde houver somente resumo. O coletor do Senado usa o endpoint por período e, opcionalmente, o endpoint do texto integral.

## Ingestão de outras casas

Para integrar registros oficiais de assembleias e câmaras municipais, ainda sem API automatizada validada:

~~~bash
python scripts/coletar_corpus.py importar-csv --entrada dados_locais.csv --fonte cms_sp --casa camara_municipal_sp --esfera municipal
~~~

CSV obrigatório: data_hora, url_fonte e texto ou resumo. Opcionalmente: nome_orador, id_orador, id_externo, uf, municipio, partido, tipo_registro, id_evento. Dados importados precisam ser auditados.

## Dashboard

~~~bash
python -m pip install -r requirements-app.txt
streamlit run app/app.py
~~~

O dashboard só mostra o corpus local existente, com indicadores de qualidade e consultas às fontes. Os seis eixos ainda não dispõem de modelos supervisionados validados; existe somente uma taxonomia heurística preliminar em config/eixos.json.

## GitHub Actions

- Testes: execução em pushes e pull requests.
- Coleta piloto: execução automática num pull request que altere o pipeline, além de execução manual; coleta **somente amostras federais limitadas** e disponibiliza JSONL e auditoria como artefatos privados por 7 dias.
- Coleta histórica total não está ativada até que os endpoints e a cobertura sejam auditados.

## Fontes e método

Confira docs/fontes_e_cobertura.md para instituições, limites legais/técnicos, dicionário de dados e recomendações de auditoria. A fonte deve ser verificável; contagens não devem ser comparadas entre casas com cobertura desigual.

## Próximas etapas

1. Confirmar os coletores com respostas reais dos portais, corrigindo eventuais diferenças de esquema.
2. Auditar cobertura temporal e executar coleta histórica por lotes com armazenamento externo.
3. Criar extração e segmentação automatizada das sessões das assembleias e câmaras municipais.
4. Vincular pronunciamentos a proposições, tramitação, leis e regulamentações.
5. Produzir anotações humanas e validar modelos de tema, sentimento e posicionamento.
6. Construir indicadores comparáveis de difusão, redes, dinâmica temporal e políticas públicas.
