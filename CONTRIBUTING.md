# Как участвовать

Перед PR запустите `python3 scripts/validate.py`. Если меняли формат ответа в SKILL.md или образцы в `evals/`, запустите и `python3 scripts/check_answer.py evals/sample_q02.md evals/sample_q10.md`. PR с ошибками не принимается. Проверка в GitHub Actions запускается автоматически.

## Проверить карточку (самое полезное)

1. Откройте источник по ссылке из `doctrine/sources.yaml` и найдите место по `locator`.
2. Проверьте три вещи: цитата совпадает дословно; страница или раздел верны; пересказ в `position` передает позицию без усиления и без ослабления.
3. Если все верно: `status: verified`, `verified_by: <ваше имя или GitHub-логин>`, `verified_at: <дата>`.
4. Если пересказ спорный: `status: disputed-paraphrase` и объяснение в `notes`.

## Добавить источник

Запись в `doctrine/sources.yaml`. Обязательны `id`, `authors`, `title`. Для каждой ссылки укажите `host` (кто разместил файл: `publisher`, `author`, `university`, `aggregator`, `unknown`) и `access` (`open`, `free-view`, `captcha`, `closed`, `not-checked`). Предпочитайте ссылки на легальные копии: сайт издателя, автора или вуза.

Формат `id`: `{автор}-{год}-{краткое-название}`, латиницей.

## Добавить карточку

Файл `doctrine/cards/<блок>/<id>.yaml`, имя файла совпадает с `id`.

Формат `id`: `{автор}-{год}-{тема}-{номер}`. Номер статьи в `id` не ставится: нормы перенумеровываются.

```yaml
id: klimkin-2019-otv-osnovnoy-01
source_id: klimkin-2019-vestnik-izpi
evidence: primary              # primary | author-compilation | secondary-quote | secondary-paraphrase
reported_in: null              # для вторичных: {source_id, page/section/anchor}
locator: {page: 116, section: null, anchor: null}
norms_at_source:               # как норма указана у автора
  - {act: gk-op, article: "94", point: "3", edition: "ред. 2019"}
concepts: [otvetstvennost-osnovnoy-organizatsii]
position_type: critique        # interpretation | critique | de-lege-ferenda | definition | practice-review | legislative-history
thesis: "Короткий тезис до 12 слов"
position: >
  Пересказ своими словами, 2–4 предложения.
quote: {text: "до 15 слов дословно", page: 116}
relations: {disputes: [], agrees_with: []}   # только если автор спорит или соглашается явно
court_position: []
lang: ru
status: draft
quote_checked_against_source: true
created_by: <кто>
verified_by: null
verified_at: null
notes: null
```

Правила:
- Одна карточка: одна позиция одного автора.
- Цитата до 15 слов, одна на карточку.
- Не выносите в карточки все тезисы короткой статьи: карточки не должны заменять чтение работы (п. 6 ст. 16 Закона РК «Об авторском праве и смежных правах»). Берите позиции, нужные для карты понятий.
- Позицию, известную только по чужому изложению, помечайте `secondary-*` и указывайте `reported_in`.
- Длинное тире в файлах не используется: «–» или перестройка фразы.

## Добавить понятие

Запись в `concepts/vocabulary.yaml`. Код транслитом через дефис, без номеров статей. Существующие коды не переименовываются: на них ссылаются карточки.

## Добавить строку соответствия

Для каждой нормы из `norms_at_source` нужна строка в `crosswalks/crosswalk.csv`. Если не сверяли, ставьте `status: unknown`: навык предупредит пользователя. Если по сноске на adilet видно, что статья менялась после публикации источника, но не сверено, затронут ли нужный пункт, ставьте `article-amended`. После сверки пункта: `unchanged`, `amended` (изменен именно этот пункт), `moved` или `repealed`, описание изменения, дата и источник.

## Обновить снимки НПА

См. `tools/snapshot_npa.py`. Снимки обновляются с компьютера мейнтейнера: adilet отдает текст только браузеру с JavaScript.
