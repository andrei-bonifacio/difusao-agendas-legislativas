# Difusão de agendas legislativas

Pesquisa sobre a circulação de debates, argumentos e propostas de políticas públicas entre Câmara dos Deputados, Senado Federal, assembleias legislativas e câmaras municipais brasileiras.

**Estado:** estrutura inicial e piloto técnico. Não há resultados empíricos publicados.

## Eixos
Saúde; educação; segurança pública; tributação; políticas sociais; pautas morais e de costumes.

## Escopo e desenho
- Unidade textual: pronunciamento identificado com autor, casa, data, link e proveniência.
- Objetos institucionais: proposições, votações, normas e regulamentações.
- Indicadores futuros: atenção temática, posicionamento sobre medidas concretas, similaridade semântica, referências explícitas e defasagens entre casas.
- Análise futura: painéis temporais e estudos de tramitação, sem interpretar associação como causalidade.
- Classificador atual: **heurística exploratória de palavras-chave aplicada ao sumário**, não é análise de sentimento, nem inferência de posicionamento político.

## Execução local
Python 3.11+.

~~~bash
python -m pip install -e .
python scripts/coletar_camara.py --deputado-id 204532 --max-paginas 1
python -m unittest discover -s tests -v
python -m pip install -r requirements-app.txt
streamlit run app/app.py
~~~

Para coletar outros parlamentares: altere o ID. Os arquivos gerados são gravados em data/processed/ (não versionados). **O exemplo de ID serve somente para exercitar a API e não representa amostra válida de pesquisa.**

## Fontes e limitações
- Câmara dos Deputados: https://dadosabertos.camara.leg.br/swagger/api.html (GET /deputados/{id}/discursos).
- Senado Federal: https://www12.senado.leg.br/dados-abertos/legislativo/plenario/pronunciamentos-de-senadores .
- Assembleias e municípios: integração dependente de auditoria de cobertura e formato.
- A API da Câmara pode fornecer transcrições em Base64/RTF; esta versão **não converte transcrições** nem afirma que os sumários sejam discursos completos.
- A classificação automática deverá ser validada contra amostra anotada manualmente antes de qualquer conclusão substantiva.
- Não existem ainda cargas históricas completas, vínculos com proposições ou análises econométricas.

## Organização
- src/legis/coleta/: conectores.
- src/legis/nlp/: protótipos de classificação.
- config/: taxonomia e fontes.
- data/processed/: dados processados locais (ignorados pelo Git).
- app/: interface.
- tests/: testes automatizados.
- .github/workflows/: CI de testes; sem coleta periódica até validarmos cobertura.

## Próximos passos
1. Inventariar disponibilidade e cobertura das transcrições para cada casa.
2. Validar extração de texto integral e padronização de IDs de autores e sessões.
3. Construir corpus auditável com versões e deduplicação.
4. Anotar amostra balanceada pelos seis eixos; treinar e validar modelos.
5. Relacionar discursos a proposições e normas.
6. Estimar indicadores de difusão e desenvolver visualizações.
