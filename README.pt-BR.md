# Fitness Coaching Analytics

[![CI](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml)
· [English](README.md) · **Português**

Projeto completo de dados para um serviço (fictício) de **consultoria online
de musculação**. Um treinador prescreve programas de treino, os alunos seguem
no app e registram cada série. Este repositório transforma a exportação bruta
desse app em tabelas testadas e documentadas que respondem a perguntas de
negócio:

- Os alunos treinam o que foi planejado? (**aderência semanal**)
- Estão ficando mais fortes? (**progressão de carga por exercício**)
- Quem desiste, e dá para prever? (**coortes de retenção e churn**)
- Quais exercícios aparecem junto com relatos de dor? (**taxa de dor**)

Todos os dados são **sintéticos**, gerados por um simulador em Python com
semente fixa. Nenhuma pessoa, empresa ou app real está representado.

**Ferramentas:** Python 3.12 · DuckDB · dbt Core · pytest · ruff · GitHub Actions · matplotlib

---

## Resultados

Os números vêm da execução padrão (600 alunos, jan/2025 a jun/2026). Como os
dados são simulados, os *achados* refletem premissas do gerador. O que o
projeto mostra é que o pipeline **recupera** esses padrões a partir de dados
brutos com problemas, com testes comprovando cada etapa.

| | |
|---|---|
| ![Churn pela aderência inicial](docs/img/churn_by_early_adherence.png) | ![Retenção, janeiro x outros meses](docs/img/retention_january_vs_rest.png) |
| **Quem falta a mais da metade dos treinos do primeiro mês desiste em 88% dos casos**, contra 34% no quartil mais assíduo: um contato na 4ª semana é a ação de retenção mais barata. | **Quem entra em janeiro desiste mais rápido.** No 6º mês, 23% ainda treinam, contra 52% das outras coortes. |
| ![Ganho de força por nível](docs/img/strength_gain_by_level.png) | ![Risco relativo de dor](docs/img/pain_relative_risk.png) |
| **Iniciantes ganham ~32% de 1RM estimado em 24 semanas**, intermediários ~7% e avançados ~2%: o retorno decrescente esperado. | **A dor na articulação que o exercício exige é 2,4 a 4,5 vezes mais frequente** nos treinos com esse exercício: uma lista de revisão para o treinador (correlação, não diagnóstico). |

**Qualidade dos dados**, medida contra o gabarito dos erros injetados:
**100%** das 3.979 séries duplicadas removidas e **100%** dos 672 erros de
digitação de carga (42,5 kg digitado como 425) encontrados e corrigidos,
**sem nenhum falso positivo**.

---

## Arquitetura

```mermaid
flowchart LR
    G["Simulador Python<br/>(semente fixa)"] -->|CSV exportado<br/>+ erros injetados| L["Carga<br/>raw.* (tudo texto)"]
    L --> S["dbt staging<br/>tipos · nomes · duplicatas"]
    S --> I["dbt intermediate<br/>checagem de carga · atividade · semanas"]
    I --> M["dbt marts<br/>dimensões · fatos · análises"]
    M --> C["Gráficos<br/>+ consultas de análise"]
```

| Camada | Onde | O que faz |
|---|---|---|
| Modelo de origem | [`sql/source_schema.sql`](sql/source_schema.sql) | O esquema operacional do app: chaves, chaves estrangeiras e regras de validação. A saída do gerador é testada contra ele. |
| Gerar | [`src/fitness_analytics/simulate.py`](src/fitness_analytics/simulate.py) | Alunos, programas, treinos, séries e feedback, com comportamento realista (abaixo). |
| Sujar | [`anomalies.py`](src/fitness_analytics/anomalies.py) | Injeta duplicatas de sincronização e erros de vírgula, e grava um gabarito do que injetou. |
| Extrair e carregar | [`load.py`](src/fitness_analytics/load.py) | Carrega cada CSV em `raw.*` como texto, sem mexer. |
| Transformar | [`transform/`](transform/) | dbt: `staging` → `intermediate` → `marts`, com 131 testes de dados e testes unitários. |
| Analisar | [`transform/analyses/`](transform/analyses/) · [`reports/`](reports/make_charts.py) | Perguntas de negócio em SQL e os gráficos acima. |

### Modelo de dados de origem

```mermaid
erDiagram
    students ||--o{ programs : "recebe"
    programs ||--|{ workouts : "A, B, C..."
    workouts ||--|{ workout_exercises : prescreve
    exercises ||--o{ workout_exercises : "usado em"
    students ||--o{ sessions : realiza
    workouts ||--o{ sessions : "realizado como"
    sessions ||--o{ set_logs : registra
    workout_exercises ||--o{ set_logs : "série de"
    sessions ||--o| session_feedback : "opcional"
```

### Marts

| Modelo | Grão | Responde |
|---|---|---|
| `dim_students` | aluno | coorte, churn, tempo de casa, aderência nos primeiros 28 dias |
| `dim_exercises` | exercício | atributos da biblioteca, articulação exigida |
| `fct_sessions` | treino | volume, duração, conclusão, esforço percebido (RPE), dor |
| `fct_set_logs` | série | carga limpa, repetições, 1RM estimado (Epley) |
| `mart_weekly_adherence` | aluno × semana | treinos feitos / previstos (proporcional) |
| `mart_exercise_progression` | aluno × exercício × semana | melhor 1RM estimado vs. a primeira semana |
| `mart_cohort_retention` | coorte × mês | parcela da coorte que treinou no mês N |
| `mart_pain_rate_monthly` | mês | taxa de dor, com a taxa de feedback ao lado |
| `mart_exercise_pain_rate` | exercício | risco relativo de dor na articulação exigida |
| `mart_data_quality` | verificação | o que estava errado nos dados brutos e o que foi feito |

---

## Como rodar

Requisito: Python 3.11 ou mais novo. Sem servidor de banco: o DuckDB é um arquivo.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install --no-deps -e .

python -m fitness_analytics.pipeline      # gera → carrega → dbt build (~1 min)
python reports/make_charts.py             # refaz docs/img/*.png
pytest                                    # testes unitários e de ponta a ponta
```

Opções: `--students 100` para rodar mais rápido, `--seed 7` para outra
população sintética. O banco fica em `data/warehouse.duckdb`: dá para abrir
com o DuckDB CLI, o DBeaver ou o Power BI (ODBC). Para ver a documentação do
dbt: `cd transform && dbt docs generate && dbt docs serve`.

---

## Como os dados são simulados

O gerador ([`simulate.py`](src/fitness_analytics/simulate.py)) simula semana a
semana a partir de um único `random.Random(seed)`, então a mesma semente
sempre gera exatamente os mesmos dados (um teste confere isso).

- **Força.** Cada aluno × exercício tem uma carga máxima (1RM) oculta que
  cresce a cada treino, com retorno decrescente até um teto que depende do
  nível, e cai depois de pausas de mais de 2 semanas. As repetições de cada
  série vêm da fórmula de Epley invertida, mais fadiga e ruído.
- **Escolha de carga.** O aluno usa *progressão dupla*: sobe o menor
  incremento possível quando todas as séries chegam ao topo da faixa de
  repetições, e reduz quando a primeira série não chega ao mínimo. As cargas
  são múltiplos reais de anilhas e halteres.
- **Aderência.** Cada aluno tem uma disciplina oculta. A frequência semanal
  cai com o tempo, nas festas de fim de ano e depois de dor.
- **Churn.** Um risco semanal de desistência que sobe com semanas fracas,
  dor e pouca disciplina, e depende do canal de aquisição (indicação fica
  mais, anúncio pago desiste mais) e do mês de entrada.
- **Feedback.** Opcional, pulado cada vez mais com o tempo. A dor é mais
  provável para quem tem histórico de lesão e em treinos com exercícios que
  exigem uma articulação.
- **Dados sujos.** Cerca de 1% das séries é reenviado por uma "nova
  tentativa de sincronização" e 0,2% das cargas perde a vírgula. Os ids vão
  para `data/export/_anomalies.json`.

---

## Decisões

- **DuckDB em vez de um servidor Postgres.** O banco inteiro é um arquivo:
  qualquer pessoa clona e roda em um minuto, e o CI não precisa de
  contêiner. O SQL segue o padrão ANSI e o esquema de origem roda no
  Postgres quase sem mudança.
- **dbt nas transformações.** Linhagem, documentação e testes ficam junto do
  SQL. As camadas seguem a convenção do dbt: `staging` (1 para 1 com as
  fontes, tipado), `intermediate` (lógica reutilizável) e `marts` (voltado ao
  negócio).
- **ELT com camada bruta só de texto.** A carga nunca falha por um valor
  ruim. A tipagem acontece no staging, onde é versionada e testada.
- **Duplicatas pela chave natural.** Uma série é (treino, exercício
  prescrito, número da série). Vale a primeira cópia recebida. Um teste na
  fonte documenta o problema bruto como *aviso*, em vez de escondê-lo.
- **Corrigir erro de digitação só quando a correção é inequívoca.** Uma carga
  acima de 3× a mediana do aluno naquele exercício é discrepante. Ela é
  dividida por 10 se isso a traz de volta à faixa normal; senão, é excluída.
  Os limites são `vars` do dbt.
- **Churn comportamental.** A exportação não tem dados de cobrança, então o
  aluno é considerado perdido depois de 28 dias sem treinar (configurável).
  Alunos recentes são "censurados": não contam como retidos nem como perdidos.
- **Aderência justa com o aluno.** Os treinos previstos são proporcionais
  quando o programa começa no meio da semana. Treino extra é limitado a 100%
  para não esconder semanas perdidas. A janela de aderência de quem desistiu
  termina no último treino, para o churn não ser contado duas vezes. A
  aderência inicial usa sempre os 28 primeiros dias completos, o que evita um
  viés: quem treina uma semana e some apareceria com 100% de aderência.
- **Taxa de dor só sobre treinos com feedback**, com a taxa de feedback ao
  lado, porque o feedback é opcional.

## Testes

| Tipo | Onde | Exemplos |
|---|---|---|
| Testes genéricos do dbt | `models/**/_*.yml` | unique, not_null, relationships, accepted_values, `between` e `unique_combination` próprios |
| Testes específicos do dbt | [`transform/tests/`](transform/tests/) | nenhum treino antes do cadastro, programas sem sobreposição, treinos dentro do período do programa, volume que fecha entre as tabelas fato |
| Testes unitários do dbt | `_app__models.yml`, `_int__models.yml` | a deduplicação mantém a primeira cópia; 425 → 42,5 e 4000 → excluído |
| Contrato da origem | [`tests/test_source_schema.py`](tests/test_source_schema.py) | os dados gerados respeitam todas as regras; duplicatas as violam |
| Gerador | [`tests/test_generator.py`](tests/test_generator.py) | determinismo, invariantes, a carga sobe para quem continua treinando |
| Ponta a ponta | [`tests/test_pipeline.py`](tests/test_pipeline.py) | pipeline completo; acerto da limpeza ≥ 95% e falsos positivos ≤ 5% contra o gabarito |

## O que eu faria em produção

- Modelos incrementais para `set_logs` (a maior tabela) e particionamento por data.
- Checagem de atualização das fontes e alertas quando um teste falhar.
- Orquestração (Airflow ou Dagster), com um ativo por camada.
- Postgres ou um data warehouse na nuvem como destino, e uma camada
  semântica ou um modelo de BI (Power BI) sobre os marts.
- Análise de sobrevivência (Kaplan-Meier) no lugar de taxas simples de
  churn, para tratar a censura.

## Estrutura

```
sql/source_schema.sql        esquema operacional (o contrato)
src/fitness_analytics/       gerador, anomalias, exportação, carga, pipeline
transform/                   projeto dbt (modelos, testes, macros, análises)
reports/make_charts.py       gráficos deste README
tests/                       testes com pytest
.github/workflows/ci.yml     lint + testes + pipeline completo a cada push
```

## Licença

MIT. Os dados são sintéticos.
