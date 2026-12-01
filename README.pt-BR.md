# Fitness Coaching Analytics

[![CI](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/rafael-hall/fitness-coaching-analytics/actions/workflows/ci.yml)
· [English](README.md) · **Português**

Projeto completo de dados para um serviço (fictício) de **consultoria online
de musculação**. O aluno se cadastra e envia um formulário inicial; o
treinador libera o acesso por um período, prescreve programas de treino e
responde os feedbacks; os alunos seguem os programas no app e registram cada
série. Este repositório transforma a exportação bruta desse app em tabelas
testadas e documentadas que respondem a perguntas de negócio:

- Onde os alunos novos se perdem antes do primeiro treino? (**funil de entrada**)
- Os alunos treinam o que foi planejado? (**aderência semanal**)
- Estão ficando mais fortes? (**progressão de carga por exercício**)
- Quem desiste, por quê, e dá para prever? (**coortes de retenção, motivo do churn, renovações**)
- Quais exercícios aparecem junto com dor, ou são trocados? (**taxa de dor, substituições**)
- O treinador está dando conta? (**painel diário do treinador, fila de espera, tempo de resposta**)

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
| ![Churn pela aderência inicial](docs/img/churn_by_early_adherence.png) | ![Renovação pela frequência](docs/img/renewal_by_engagement.png) |
| **Quem faz metade ou menos dos treinos do primeiro mês desiste em 86% dos casos**, contra 46% no quartil mais assíduo: um contato na 4ª semana é a ação de retenção mais barata. | **A renovação acompanha a frequência.** 80% renovam depois de 9 ou mais treinos nos últimos 28 dias do período; ninguém renova sem treinar. |
| ![Funil de entrada](docs/img/onboarding_funnel.png) | ![Tempo de resposta do treinador](docs/img/coach_response_time.png) |
| **85% dos cadastros chegam ao primeiro treino.** A maior perda é antes do formulário inicial; indicação converte mais (89%), anúncio pago e busca orgânica menos (79%). | **As respostas ficam mais lentas conforme o negócio cresce**: de 21 h para 29 h nos feedbacks comuns e de 5 h para 13 h nos relatos de dor, enquanto os alunos ativos foram de 28 para 213 por mês. |
| ![Retenção, janeiro x outros meses](docs/img/retention_january_vs_rest.png) | ![Ganho de força por nível](docs/img/strength_gain_by_level.png) |
| **Quem entra em janeiro desiste mais rápido.** No 6º mês, 23% ainda treinam, contra 39% das outras coortes. | **Iniciantes ganham ~33% de 1RM estimado em 24 semanas**, intermediários ~9% e avançados ~2%: o retorno decrescente esperado. |
| ![Risco relativo de dor](docs/img/pain_relative_risk.png) | |
| **A dor na articulação que o exercício exige é 3,0 a 4,4 vezes mais frequente** nos treinos com esse exercício: uma lista de revisão para o treinador (correlação, não diagnóstico). | |

**Trocas de exercício:** 6% das séries são feitas num exercício alternativo.
Sobe para 14% em barras e máquinas no horário de pico (contra 4% fora dele)
e para 36% nas três semanas depois de uma dor na articulação que o exercício
exige.

**Campanhas de banner:** um banner de desafio de treino na aba de treinos
aumenta os treinos por aluno ativo em cerca de 3,5% em relação às semanas
anteriores, contra 0,3% dos banners na aba de cursos (o controle): um efeito
líquido de cerca de 3 pontos. Um "antes e depois" simples esconde isso: as
duas campanhas que encostam nas festas de fim de ano mostram −39% e +22% só
pela sazonalidade, por isso são marcadas e deixadas de fora.

**Qualidade dos dados**, medida contra o gabarito dos erros injetados:
**100%** das 2.734 séries duplicadas removidas e **99,5%** dos 443 erros de
digitação de carga (42,5 kg digitado como 425) encontrados e corrigidos,
**sem nenhum falso positivo**.

---

## Arquitetura

```mermaid
flowchart LR
    G["Simulador Python<br/>(semente fixa)"] -->|CSV exportado<br/>+ erros injetados| L["Carga<br/>raw.* (tudo texto)"]
    L --> S["dbt staging<br/>tipos · nomes · duplicatas"]
    S --> I["dbt intermediate<br/>checagem de carga · atividade · calendário"]
    I --> M["dbt marts<br/>dimensões · fatos · análises"]
    M --> C["Gráficos<br/>+ consultas de análise"]
```

| Camada | Onde | O que faz |
|---|---|---|
| Modelo de origem | [`sql/source_schema.sql`](sql/source_schema.sql) | O esquema operacional do app: chaves, chaves estrangeiras e regras de validação. A saída do gerador é testada contra ele. |
| Gerar | [`src/fitness_analytics/simulate.py`](src/fitness_analytics/simulate.py) | Alunos do cadastro ao último treino, com comportamento realista (abaixo). |
| Sujar | [`anomalies.py`](src/fitness_analytics/anomalies.py) | Injeta duplicatas de sincronização e erros de vírgula, e grava um gabarito do que injetou. |
| Extrair e carregar | [`load.py`](src/fitness_analytics/load.py) | Carrega cada CSV em `raw.*` como texto, sem mexer. |
| Transformar | [`transform/`](transform/) | dbt: `staging` → `intermediate` → `marts`, com 208 testes de dados e testes unitários. |
| Analisar | [`transform/analyses/`](transform/analyses/) · [`reports/`](reports/make_charts.py) | Perguntas de negócio em SQL e os gráficos acima. |

### Modelo de dados de origem

```mermaid
erDiagram
    students ||--o{ intake_submissions : envia
    students ||--o{ coaching_access : "recebe acesso"
    students ||--o{ programs : "recebe"
    programs ||--|{ workouts : "A, B, C... (+ extra)"
    workouts ||--|{ workout_exercises : prescreve
    workout_exercises ||--o{ workout_exercise_alternatives : "pode trocar por"
    exercises ||--o{ workout_exercises : "usado em"
    students ||--o{ sessions : realiza
    workouts ||--o{ sessions : "realizado como"
    sessions ||--o{ set_logs : registra
    workout_exercises ||--o{ set_logs : "série de"
    sessions ||--o| session_feedback : "opcional, respondido pelo treinador"
    in_app_banners
```

### Marts

| Modelo | Grão | Responde |
|---|---|---|
| `dim_students` | aluno | datas da entrada, espera pelo primeiro programa, situação (por que saiu), tempo de casa, aderência no primeiro mês |
| `dim_exercises` | exercício | atributos da biblioteca, articulação exigida |
| `fct_sessions` | treino | volume, duração, conclusão, treino extra, séries registradas, esforço (RPE), dor |
| `fct_set_logs` | série | exercício realmente feito, carga limpa, repetições, 1RM estimado (Epley) |
| `fct_feedback` | feedback | precisa de atenção, horas até ler, responder e resolver, situação |
| `mart_onboarding_funnel` | canal × etapa | cadastro → formulário → acesso → programa → primeiro treino: conversão e dias entre as etapas |
| `mart_weekly_adherence` | aluno × semana | treinos feitos / previstos (sequência ou dias fixos, só com acesso válido) |
| `mart_exercise_progression` | aluno × exercício × semana | melhor 1RM estimado vs. a primeira semana |
| `mart_cohort_retention` | coorte × mês | parcela da coorte que treinou no mês N |
| `mart_access_renewals` | período de acesso | renovado, não renovado, mantido aberto, encerrado; treinos nos últimos 28 dias |
| `mart_exercise_substitution` | exercício | taxa de troca geral, no horário de pico e depois de dor; substituto mais comum |
| `mart_pain_rate_monthly` | mês | taxa de dor, com a taxa de feedback ao lado |
| `mart_exercise_pain_rate` | exercício | risco relativo de dor na articulação exigida |
| `mart_coach_daily_snapshot` | dia | a tela inicial do treinador em cada dia: alunos ativos, esperando o treinador, programas que terminam em 7 dias, treinos da semana, cadastros e formulários recentes |
| `mart_coach_queue` | aluno | quem espera acesso, o primeiro programa ou um novo, de quem espera há mais tempo |
| `mart_coach_response_monthly` | mês | feedbacks que precisam de atenção, respostas, mediana de horas até responder (dor primeiro), pendentes |
| `mart_banner_campaigns` | banner | treinos por aluno ativo por semana durante a campanha vs. antes; banners da aba de cursos como controle; janelas nas festas marcadas |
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

- **Entrada.** Cadastro → formulário inicial (quem vem de anúncio pago
  desiste mais) → acesso liberado pelo treinador → primeiro programa. O
  treinador nunca é instantâneo, não trabalha aos domingos e fica mais lento
  conforme o negócio cresce.
- **Acesso e renovação.** O acesso é liberado por 1 a 12 meses. No fim, o
  aluno renova com uma probabilidade que cresce com o quanto ele treinou nas
  semanas anteriores; alguns renovam com atraso, e o treinador às vezes mantém
  o acesso aberto depois de vencer ou encerra antes.
- **Programas.** De 4 a 12 semanas, em sequência (A → B → C) ou em dias fixos
  da semana, às vezes com um treino extra fora do plano. Cada exercício pode
  ter até duas alternativas.
- **Força.** Cada aluno × exercício tem uma carga máxima (1RM) oculta que
  cresce a cada treino, com retorno decrescente até um teto que depende do
  nível, e cai depois de pausas de mais de 2 semanas. As repetições de cada
  série vêm da fórmula de Epley invertida, mais fadiga e ruído.
- **Escolha de carga.** O aluno usa *progressão dupla*: sobe o menor
  incremento possível quando todas as séries chegam ao topo da faixa de
  repetições, e reduz quando a primeira série não chega ao mínimo. As cargas
  são múltiplos reais de anilhas e halteres.
- **Trocas.** O aluno troca um exercício por uma das alternativas quando as
  barras e máquinas estão ocupadas no horário de pico, e muito mais quando a
  articulação que ele exige anda dolorida.
- **Aderência e churn.** Cada aluno tem uma disciplina oculta. A frequência
  cai com o tempo, nas festas de fim de ano e depois de dor; o risco semanal
  de desistir sobe com semanas fracas e dor, e depende do canal de aquisição
  e do mês de entrada.
- **Campanhas de banner.** De tempos em tempos o treinador põe um banner de
  texto por uma ou duas semanas: um desafio na aba de treinos aumenta um
  pouco a frequência; um banner na aba de cursos, não.
- **Registro opcional.** Dá para finalizar o treino sem registrar nenhuma
  série, deixar a carga em zero e relatar dor sem dizer onde.
- **Feedback.** Opcional, pulado cada vez mais com o tempo. O treinador lê e
  responde os feedbacks com dor ou com recado (dor primeiro) e fecha o resto
  numa rodada semanal.
- **Dados sujos.** Cerca de 1% das séries é reenviado por uma "nova
  tentativa de sincronização" e 0,2% das cargas perde a vírgula. Os ids vão
  para `data/export/_anomalies.json`.

---

## Decisões

- **DuckDB em vez de um servidor Postgres.** O banco inteiro é um arquivo:
  qualquer pessoa clona e roda em um minuto, e o CI não precisa de
  contêiner. O SQL segue o padrão ANSI e o esquema de origem roda no
  Postgres sem mudança.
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
  Carga zero significa "não informada", e não 0 kg. Os limites são `vars` do dbt.
- **Analisar o exercício realmente feito.** Quando a série foi feita numa
  alternativa, as análises de força e de dor usam a alternativa; a análise de
  trocas usa o prescrito.
- **Um calendário dos treinos previstos.** O previsto vem de um calendário
  aluno × dia: a sequência é proporcional (treinos por semana / 7), dias fixos
  contam 1 nos seus dias, treino extra nunca é previsto, e dias sem acesso
  válido (o intervalo entre dois períodos de acesso) não contam como falta. O
  calendário vai até o fim dos dados, então quem desiste dentro do primeiro
  mês é medido sobre os 28 dias completos.
- **Churn com motivo.** O aluno é considerado perdido depois de 28 dias sem
  treinar (configurável). Os dados de acesso dizem por quê: parou de treinar
  ainda com acesso, o acesso não foi renovado ou o treinador encerrou.
  Alunos recentes são "censurados": não contam como retidos nem como perdidos.
- **Taxas com o denominador certo.** A taxa de dor usa só treinos com feedback
  (o feedback é opcional) e mostra a taxa de feedback ao lado; o funil deixa
  de fora cadastros com menos de 30 dias; feedback ainda sem resposta no fim
  dos dados fica como "pendente", e não é descartado.

## Testes

| Tipo | Onde | Exemplos |
|---|---|---|
| Testes genéricos do dbt | `models/**/_*.yml` | unique, not_null, relationships, accepted_values, `between` e `unique_combination` próprios |
| Testes específicos do dbt | [`transform/tests/`](transform/tests/) | nenhum treino antes do cadastro nem sem acesso válido, programas e períodos de acesso sem sobreposição, etapas da entrada em ordem, trocas só para alternativas listadas, um banner por aba de cada vez, treinos de dias fixos nos seus dias, volume que fecha entre as tabelas fato |
| Testes unitários do dbt | `_app__models.yml`, `_int__models.yml` | a deduplicação mantém a primeira cópia; 425 → 42,5, 4000 → excluído, 0 → não informado |
| Contrato da origem | [`tests/test_source_schema.py`](tests/test_source_schema.py) | os dados gerados respeitam todas as regras; duplicatas, cargas absurdas e feedback inválido as violam |
| Gerador | [`tests/test_generator.py`](tests/test_generator.py) | determinismo, ordem da entrada, acesso válido, dias fixos, horários do treinador, a carga sobe para quem continua treinando |
| Ponta a ponta | [`tests/test_pipeline.py`](tests/test_pipeline.py) | pipeline completo; acerto da limpeza ≥ 95% e falsos positivos ≤ 5% contra o gabarito |

## O que eu faria em produção

- Modelos incrementais para `set_logs` (a maior tabela) e particionamento por data.
- Checagem de atualização das fontes e alertas quando um teste falhar.
- Orquestração (Airflow ou Dagster), com um ativo por camada.
- Postgres ou um data warehouse na nuvem como destino, e uma camada
  semântica ou um modelo de BI (Power BI) sobre os marts.
- Análise de sobrevivência (Kaplan-Meier) no lugar de taxas simples de
  churn, para tratar a censura, e um escore de risco de churn a partir da
  aderência do primeiro mês.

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
