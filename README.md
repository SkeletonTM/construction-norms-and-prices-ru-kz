# Каталог нормативов и прайс-листов для строительства

Справочник по действующим нормам России и Казахстана и по прайс-листам Казахстана. Нормы: ГОСТ, ГОСТ Р, СП, СНиП, СНиП РК, СН РК, СП РК, НТП РК, РДС РК, СТ РК, СТО НОСТРОЙ, Приказ. Прайс-листы: коммерческие предложения поставщиков стройматериалов и официальные сметные цены. Один документ - одна YAML-карточка со статусом и ссылкой на первоисточник.

Каталог норм отвечает на вопросы "что действует" и "чем заменено". Тексты норм здесь не хранятся: открывайте первоисточник по ссылке из карточки. Статус ставится только по официальному источнику; сомнительный статус помечается как не проверенный, а не как действующий. Отдельный статус `не_введён` используется, когда реестр подтверждает, что документ принят, но не введён в действие в Казахстане.

Каталог прайс-листов хранит только реквизиты и прямые ссылки на PDF, XLS, DOC или страницу поставщика. Архивные цены помечены и не предназначены для текущих расчётов.

## Структура

```text
catalog/ru/       документы, действующие только в России
catalog/kz/       документы, действующие только в Казахстане
catalog/both/     межгосударственные документы, применяемые в обеих странах
prices/kz/        прайс-листы и сметы Казахстана: только ссылки на PDF, XLS, DOC и страницы поставщиков
docs/             методика ведения каталога и подборки по разделам
scripts/          проверка, сборка индекса, сверка статусов, поиск
_schema.md        описание полей карточки норматива
prices/_schema.md описание полей карточки прайс-листа
```

Каталог `catalog/README.md` и индекс `catalog/index.json` собираются из карточек командой `python3 scripts/build_index.py`. Вручную их не правят. Прайс-листы `prices/README.md` и `prices/index.json` собираются командой `python3 scripts/build_price_index.py`.

## Быстрый старт

```bash
python3 -m pip install -r requirements.txt
python3 scripts/find.py 60.13330
python3 scripts/find.py "отопление" --jurisdiction kz
python3 scripts/find.py --scope vk --jurisdiction ru
python3 scripts/validate.py
python3 scripts/validate_prices.py
python3 scripts/build_index.py
python3 scripts/build_price_index.py
```

По умолчанию поиск скрывает документы со статусами `заменён` и `не_проверено`. Флаг `--all` показывает все, а `--status не_проверено` - только непроверенные.

Проверка доступности ссылок: `python3 scripts/validate.py --links`. Ссылки на `docs.cntd.ru` не опрашиваются автоматически: сайт блокирует запросы из CI, поэтому они показываются как непроверенные, а не как мёртвые.

Сверка статусов с реестрами ничего не меняет в карточках, только печатает расхождения:

```bash
python3 scripts/check_status.py --jurisdiction kz
python3 scripts/check_status.py --id sp-60.13330.2020
```

Подробный регламент - в [docs/maintenance.md](docs/maintenance.md), готовые подборки по разделам - в [docs/topics.md](docs/topics.md).

## Прайс-листы и сметы Казахстана

[prices/README.md](prices/README.md) - каталог коммерческих и сметных прайс-листов: Dozor, SADI, ЖБИ, кровля, металлопрокат, трубы, электрика, отделка и другие. В карточке поставщик, дата, формат и прямая ссылка; PDF и таблицы в репозитории не хранятся. У каждого прайса есть выжимка по группам товаров в `prices/summaries/`; если структуру файла распознать не удалось, это указано прямо. Архивные прайсы помечены отдельно.

```bash
python3 scripts/validate_prices.py --links
python3 scripts/build_price_index.py
```

Рыночные ссылки и цены, на которых построен текущий КП, - в [docs/kp-price-references.md](docs/kp-price-references.md). Это не карточки прайс-листов: точечные товарные страницы в каталог не добавляются.

Схема карточки прайс-листа - в [prices/_schema.md](prices/_schema.md). Цены меняются: перед расчётом открывайте первоисточник и проверяйте дату.

## Как добавить документ

1. Возьмите статус из официального реестра, а не из поисковой выдачи.
2. Создайте YAML в нужном каталоге по [_schema.md](_schema.md).
3. Запустите `python3 scripts/validate.py` и `python3 scripts/build_index.py`.
4. Проверьте, что в `catalog/README.md` появилась верная строка.

Проверку документа по названию и правила работы с PR - в [AGENTS.md](AGENTS.md).

## Ограничения

- Хранятся только реквизиты и ссылки, не тексты документов и не PDF прайс-листов.
- Дата последней сверки карточки - поле `updated` (нормы) или `checked` (прайс-листы). Если она старая, статус или цена могли измениться.
- Каталог покрывает инженерные разделы проектирования и смежные документы, не всю нормативную базу строительства.
- Прайс-листы - коммерческие предложения; цена и наличие меняются без обновления ссылки.

## Лицензия

Каталог и скрипты переданы в общественное достояние по [CC0 1.0 Universal](LICENSE). Тексты нормативных документов не хранятся и остаются собственностью правообладателей.

---

# Construction norms, price lists and estimates

A reference for current construction and engineering norms in Russia and Kazakhstan and for price lists from Kazakhstan. Norms: GOST, GOST R, SP, SNiP, SN RK, SP RK, NTP RK, ST RK. Price lists: supplier quotes for construction materials and official estimate prices. One document is one YAML card with its status and a link to the primary source.

The norms catalog answers "what is in force" and "what replaced it". It does not store the texts of the norms: open the source linked from the card. A status is set only from an official source; an unconfirmed status is marked as unchecked rather than as active. The separate `не_введён` status is used when the registry confirms that a standard was adopted but not brought into force in Kazakhstan.

The price-list catalog stores metadata and direct links to PDF, XLS, DOC or a supplier page only. Archived prices are marked and are not intended for current estimates.

## Layout

```text
catalog/ru/       documents applied only in Russia
catalog/kz/       documents applied only in Kazakhstan
catalog/both/     interstate documents applied in both countries
prices/kz/        Kazakhstan price lists and estimates: links to PDF, XLS, DOC and supplier pages only
docs/             maintenance rules and topic guides
scripts/          validation, index build, status check, search
_schema.md        norm card field reference
prices/_schema.md price-list card field reference
```

`catalog/README.md` and `catalog/index.json` are generated from the cards by `python3 scripts/build_index.py`. Do not edit them by hand. `prices/README.md` and `prices/index.json` are generated by `python3 scripts/build_price_index.py`.

## Quickstart

```bash
python3 -m pip install -r requirements.txt
python3 scripts/find.py 60.13330
python3 scripts/find.py 4.02-01 --jurisdiction kz
python3 scripts/find.py --scope vk --jurisdiction ru
python3 scripts/validate.py
python3 scripts/validate_prices.py
python3 scripts/build_index.py
python3 scripts/build_price_index.py
```

Search hides documents with `заменён` and `не_проверено` statuses by default. Add `--all` to include them, or `--status не_проверено` to list only unchecked cards.

Link check: `python3 scripts/validate.py --links`. Links to `docs.cntd.ru` are not probed: the site blocks CI requests, so they are reported as unchecked, not dead.

The status check never edits cards, it only prints discrepancies:

```bash
python3 scripts/check_status.py --jurisdiction kz
python3 scripts/check_status.py --id sp-60.13330.2020
```

See [docs/maintenance.md](docs/maintenance.md) for the maintenance rules and [docs/topics.md](docs/topics.md) for ready-made topic lists.

## Kazakhstan price lists

[prices/README.md](prices/README.md) catalogs supplier and estimate price lists: Dozor, SADI, concrete, roofing, steel, pipes, electrical, finishing and more. Each card stores the supplier, date, format and a direct link; PDFs and spreadsheets are not stored in the repository. Every list has a product-group summary in `prices/summaries/`; when the file structure could not be extracted, the summary says so. Archived price lists are marked separately.

```bash
python3 scripts/validate_prices.py --links
python3 scripts/build_price_index.py
```

See [prices/_schema.md](prices/_schema.md) for the card fields. Prices change: open the primary source and check its date before estimating.

## Adding a document

1. Take the status from an official registry, not from a search result.
2. Create a YAML card in the right directory following [_schema.md](_schema.md).
3. Run `python3 scripts/validate.py` and `python3 scripts/build_index.py`.
4. Check that the new row in `catalog/README.md` points to the right file.

See [AGENTS.md](AGENTS.md) for name-based status checks and PR rules.

## Limitations

- Only metadata and links are stored, not the texts of the norms or downloaded price-list files.
- `updated` (norms) or `checked` (price lists) is the date the card was last verified. If it is old, the status or the price may have changed.
- The catalog covers building engineering design and related documents, not the whole construction code base.
- Price lists are supplier quotes; prices and availability change without the URL changing.

## License

The catalog and scripts are dedicated to the public domain under [CC0 1.0 Universal](LICENSE). Normative document texts are not stored and remain the property of their publishers.
