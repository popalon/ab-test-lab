# A/B Test Lab

**Русский** · [English](README.en.md)

![Дашборд Streamlit на синтетических данных](docs/assets/dashboard.png)

**Проверенная демонстрация** охватывает 10 000 синтетических наблюдений, SRM, размеры эффектов и доверительные интервалы. Результаты сохранены, экраны сняты в работающем Streamlit. [Галерея и происхождение результатов](docs/portfolio_demo.md).

Локальный инструмент для проверки, анализа и архивирования A/B-экспериментов с двумя группами. Сохранённые настройки и результаты помогают воспроизвести анализ и проверить интерпретацию.

![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)
![Version 1.0.0](https://img.shields.io/badge/version-1.0.0-2F855A)
![MIT License](https://img.shields.io/badge/license-MIT-blue)

## Задача

До расчёта эффекта аналитик проверяет качество данных и распределение участников по группам. Для последующего разбора нужны допущения, настройки и результаты. A/B Test Lab объединяет эти этапы в одном процессе. CLI и интерфейс используют общее статистическое ядро.

Оценки и диагностика зависят от явно заданных предпосылок. Одного p-value недостаточно для причинного вывода.

## Для кого

- Продуктовые аналитики и аналитики данных, которые проверяют эксперименты с двумя вариантами.
- Инженеры, которым нужны воспроизводимые результаты и типизированный API.
- Интервьюеры, оценивающие статистическое мышление и архитектуру.
- Студенты, изучающие автоматические проверки качества эксперимента.

## Возможности

- Детерминированный генератор синтетических данных и документированный входной контракт.
- Воспроизводимые сообщения об ошибках с уровнем критичности и строгим JSON.
- Прирост конверсии, z-тест, интервалы Уилсона и Ньюкомба, SRM, h Коэна и мощность для заранее заданного MDE.
- Критерий Уэлча для непрерывных метрик, аналитические и бутстреп-интервалы с заданным seed, g Хеджеса.
- Выручка на пользователя и выручка только среди совершивших конверсию.
- Реестр DuckDB для экспериментов, наборов данных, запусков, сведений об источниках и файлов результатов.
- Автономный HTML-отчёт из сохранённого JSON.
- Общие расчёты для Streamlit и CLI.
- Сборка wheel/sdist, Docker без прав root и CI на нескольких версиях Python.

## Порядок работы

1. Откройте или загрузите CSV.
2. Проверьте схему, варианты, период и контрольную сумму.
3. Проверьте структуру, метрики, распределение по вариантам и времени.
4. Выберите анализ конверсии или непрерывной метрики.
5. Запустите расчёт.
6. Сохраните JSON, сведения о запуске и автономный HTML-отчёт.
7. Изучите историю или сравните совместимые запуски.

## Quick start · Быстрый запуск

```bash
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e '.[dev,ui]'
.venv/bin/python -m streamlit run src/ab_test_lab/ui/app.py
```

Основные команды CLI

```bash
.venv/bin/python -m ab_test_lab generate-demo \
  --rows 10000 --baseline-conversion 0.12 --uplift 0.10 --seed 42 \
  --output data/demo/experiment.csv

.venv/bin/python -m ab_test_lab validate data/demo/experiment.csv \
  --variants control,treatment --control control \
  --allocation control=0.5,treatment=0.5

.venv/bin/python -m ab_test_lab analyze-conversion \
  data/demo/experiment.csv --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5
```

Полный перечень команд выводит `.venv/bin/python -m ab_test_lab --help`.

### Windows PowerShell

Нужен Python 3.12 или новее. Команды напрямую вызывают интерпретатор виртуального окружения. Политику выполнения PowerShell менять не требуется.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,ui]"
.\.venv\Scripts\python.exe -m streamlit run src/ab_test_lab/ui/app.py --server.address 127.0.0.1
```

## Docker quick start · Запуск в Docker

```bash
docker compose up --build
```

Откройте `http://localhost:8501`. Для остановки выполните `docker compose down`. Compose публикует демо только на `127.0.0.1`. Данные и отчёты монтируются из `./data` и `./reports`. Образ работает с UID 1000. Состояние доступно по `/_stcore/health`.

## Демонстрационные данные

В [`data/demo/experiment.csv`](data/demo/experiment.csv) содержатся 10 000 детерминированно сгенерированных пользователей. Набор соответствует [контракту данных](docs/data_contract.md). Результаты иллюстрируют работу системы на синтетическом примере. Реальный бизнес-эффект не измерялся.

## Пример анализа конверсии

```bash
.venv/bin/python -m ab_test_lab analyze-conversion \
  data/demo/experiment.csv --control control --treatment treatment \
  --alpha 0.05 --alternative two-sided \
  --allocation control=0.5,treatment=0.5 \
  --srm-alpha 0.01 --mde 0.012 --target-power 0.80 \
  --practical-threshold 0.005
```

| Показатель | Значение |
|---|---:|
| Конверсия в контрольной группе | 11,59% |
| Конверсия в тестовой группе | 13,06% |
| Абсолютный прирост | +1,47 п. п. |
| Относительный прирост | +12,72% |
| p-value | 0,0249 |
| SRM | проверка пройдена, p-value 0,7642 |
| Решение | `significant_positive` |

Статистическая значимость на синтетических данных не обосновывает запуск на всю аудиторию и не доказывает реальный причинный эффект.

## Пример непрерывной метрики

```bash
.venv/bin/python -m ab_test_lab analyze-continuous \
  data/demo/experiment.csv --metric revenue --mode revenue-per-user \
  --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5 \
  --practical-threshold 10 --bootstrap-iterations 5000 --bootstrap-seed 42
```

| Показатель | Значение |
|---|---:|
| Среднее в контрольной группе | 5,2331 |
| Среднее в тестовой группе | 5,3924 |
| Разность средних | +0,1594 |
| Относительный прирост | +3,05% |
| p-value критерия Уэлча | 0,6607 |
| Пропуски, учтённые как нули | 8 768 |
| Исключённые пользователи | 0 |
| Решение | `no_significant_difference` |

У пользователей без конверсии выручка учитывается как нулевая только внутри расчёта. Исходный DataFrame не меняется. Доли бутстреп-выборок отражают эмпирические частоты повторной выборки. Интерпретировать их как апостериорные вероятности нельзя.

## Реестр и сохранённые результаты

```bash
.venv/bin/python -m ab_test_lab run-conversion \
  data/demo/experiment.csv --experiment-id demo-checkout \
  --experiment-name "Demo Checkout Experiment" \
  --control control --treatment treatment \
  --allocation control=0.5,treatment=0.5 \
  --database data/ab_test_lab.duckdb \
  --json-output data/processed/registry_conversion.json \
  --html-output reports/demo_conversion.html

.venv/bin/python -m ab_test_lab history --database data/ab_test_lab.duckdb
.venv/bin/python -m ab_test_lab show-run RUN_ID \
  --database data/ab_test_lab.duckdb
.venv/bin/python -m ab_test_lab export-report RUN_ID \
  --database data/ab_test_lab.duckdb --output reports/exported_RUN_ID.html
.venv/bin/python -m ab_test_lab compare-runs RUN_ID_1 RUN_ID_2 \
  --database data/ab_test_lab.duckdb
```

В DuckDB хранятся метаданные, SHA-256, настройки, строгий JSON с результатом и сведения о происхождении данных. Строки CSV туда не копируются. Для экспорта HTML не нужны исходный CSV и повторный расчёт.

## Architecture · Архитектура

```mermaid
flowchart LR
    User[Analyst] --> CLI[Typer CLI]
    User --> UI[Streamlit UI]
    UI --> Service[UI service]
    CLI --> Core[Validation and analysis core]
    Service --> Core
    CLI --> Registry[Registry orchestration]
    Service --> Registry
    Registry --> DB[(DuckDB metadata and results)]
    Registry --> Artifacts[JSON and HTML]
```

Слой представления обращается к прикладным сервисам. Они используют модули валидации, анализа, хранения и отчётности. Хранилище не импортирует Streamlit. Интерфейс не запускает процессы CLI. [Схема зависимостей](docs/architecture.md).

## Statistical methodology · Статистическая методика

- **Проверка данных** охватывает схему, идентификаторы, бинарные значения, время, размер и распределение групп, применимость метрики и пропуски.
- **Z-тест конверсии** использует объединённую оценку дисперсии при нулевой гипотезе о равенстве долей.
- **Интервалы Уилсона и Ньюкомба** оценивают доли в группах и разность «тест минус контроль».
- **SRM** проверяет согласие фактического распределения с планом по критерию χ².
- **Мощность** рассчитывается заранее для заданного MDE. Наблюдаемая мощность после эксперимента не используется как доказательство.
- **Критерий Уэлча** сравнивает средние без допущения о равных дисперсиях.
- **Бутстреп** даёт процентильные интервалы с фиксированным seed. Поправка BCa не применяется.
- **g Хеджеса** сохраняет знак стандартизированного эффекта и учитывает поправку для малой выборки.
- **Выручка на пользователя** сохраняет всех назначенных участников в знаменателе за счёт нулей внутри расчёта.
- **Выручка среди конвертировавшихся** подвержена смещению отбора, если воздействие меняет состав этой группы.
- **Практическая значимость** задаётся абсолютным порогом пользователя отдельно от статистической.

Подробнее о [конверсии](docs/statistical_methodology.md) и [непрерывных метриках](docs/continuous_methodology.md).

## Воспроизводимость и происхождение данных

- Генератор и бутстреп получают явные локальные seed.
- SHA-256 вычисляется по точным байтам CSV.
- Для запуска сохраняются конфигурация, зависимости, Python, платформа, время и при наличии полный идентификатор Git-коммита.
- Суффикс `-dirty` означает незакоммиченные изменения вне игнорируемых файлов. Для воспроизведения такого запуска одного коммита недостаточно.
- Из сохранённого JSON можно повторно экспортировать HTML без пересчёта.

## Структура проекта

```text
src/ab_test_lab/
├── analysis/       statistical engines
├── data/           generator and schemas
├── domain/         experiment contracts
├── reports/        HTML rendering and packaged template
├── storage/        DuckDB, fingerprints, provenance
├── ui/             Streamlit presentation and service boundary
└── validation/     data-quality checks and reports
tests/              unit, integration, UI, storage, release tests
docs/               methodology, architecture, deployment, portfolio docs
scripts/            wheel, Docker, and release checks
```

## Тесты и качество

Автотесты охватывают граничные статистические случаи, валидацию, хранение, сведения о запуске, отчёты, интерфейс, упаковку и правила выпуска.

```bash
make quality
make package
make package-check
make wheel-smoke
make release-check
```

Вместе с pytest запускаются Ruff и строгий mypy. В тестах используются временные базы DuckDB и детерминированные фикстуры. Основной локальный реестр остаётся нетронутым.

## Docker и CI

Образ Python 3.14 запускается без root, содержит доступные для записи рабочие каталоги и проверку состояния по HTTP. GitHub Actions тестирует Python 3.12, 3.13 и 3.14, проверяет сборки и базовый запуск Docker. CI имеет доступ к репозиторию только на чтение, использует официальные Actions без публикации и секретов.

## Privacy · Конфиденциальность и хранение

CSV, DuckDB, JSON и HTML остаются локально или в подключённых томах. Реестр не копирует строки CSV. Git игнорирует результаты запусков. Секреты не нужны. Не открывайте Streamlit в интернет без аутентификации, защиты транспорта, обратного прокси и дополнительных мер безопасности.

## Скриншоты

Экраны сняты при работе с синтетическим набором.

![Настройка анализа конверсии](docs/assets/new-analysis.png)

![Результаты анализа конверсии](docs/assets/conversion-result.png)

![Выручка на пользователя](docs/assets/continuous-result.png)

![История запусков](docs/assets/run-history.png)

![Сравнение запусков анализа конверсии](docs/assets/compare-runs.png)

[Порядок проверки снимков](docs/screenshots_checklist.md).

## Limitations · Ограничения

- Локальная работа одного пользователя без аутентификации и гарантий многопользовательского режима.
- Ровно две независимые группы и одна метрика за анализ.
- Отсутствуют CUPED, последовательные тесты, поправки на множественные сравнения, метрики отношений, кластерно-устойчивые оценки и расчёт мощности непрерывных метрик.
- Тяжёлые хвосты выручки могут ухудшить применимость критерия Уэлча и процентильного бутстрепа. Выбросы показываются и не удаляются автоматически.
- Анализ только конвертировавшихся подвержен смещению отбора.
- DuckDB служит локальным реестром без функций серверной БД и озера исходных данных.
- Корректность вывода зависит от дизайна и правил остановки, которые приложение не может подтвердить.
- Docker предназначен для локального запуска. Публичное развёртывание требует отдельной защиты.

## Документация

- [Контракт данных](docs/data_contract.md)
- [Методика анализа конверсии](docs/statistical_methodology.md)
- [Непрерывные метрики](docs/continuous_methodology.md)
- [Хранение и отчёты](docs/storage_and_reports.md)
- [Интерфейс Streamlit](docs/streamlit_ui.md)
- [Архитектура](docs/architecture.md)
- [Аналитический кейс](docs/portfolio_case_study.md)
- [Демонстрация](docs/demo_walkthrough.md)
- [Развёртывание](docs/deployment.md)
- [Проверки перед выпуском](docs/release_checklist.md)
- [Участие в разработке](CONTRIBUTING.md)
- [Безопасность](SECURITY.md)
- [История изменений](CHANGELOG.md)

## Планы

- Публичный репозиторий и GitHub Actions уже настроены.
- Рассматривать снижение дисперсии, политику множественных проверок, последовательный дизайн и мощность непрерывных метрик только с явными предпосылками и тестами.
- Оценивать серверное хранилище при реальной потребности в многопользовательской работе.

## License · Лицензия

Проект распространяется по [лицензии MIT](LICENSE).

## Интерпретация и надёжность экспорта

Перед интерпретацией разреженных данных, повторных наблюдений или мощности изучите [статистические ограничения](docs/statistical_limits.md). [Согласованность артефактов](docs/artifact_consistency.md) описывает сохранность результатов при сбоях экспорта и границы атомарности операций с файлами и БД.
