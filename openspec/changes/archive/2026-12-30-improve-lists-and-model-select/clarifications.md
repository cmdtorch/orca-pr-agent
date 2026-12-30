# Clarifications — improve-lists-and-model-select

Depth: medium
Answer mode: chat

## Sources

- [desc] Developer description: "а не лучше бы было на странице reviews в панели несколько ревью если в одином пр было то внутри показать это?" Then, about the proposal of one row per pull request with the last review, the findings of the previous and the last review, the number of reviews and the sum of tokens, the history of the reviews inside, and the filters by state and period on the last review: "да, делаем полный вариант. Так же доп замечания: - списки на разных страницах надо сделать с пагинацией - добавить на азных страницах всякие search и sort для списков - в настройках сделать выбор модели через select"
- [U1] Screenshot: list of reviews, desktop — `sources/ui/01-reviews.png`
- [U2] Screenshot: the last review of a pull request with the history — `sources/ui/02-review-history.png`
- [U3] Screenshot: an earlier review of a pull request — `sources/ui/03-review-earlier.png`
- [U4] Screenshot: open pull requests — `sources/ui/04-pull-requests.png`
- [U5] Screenshot: list of repositories — `sources/ui/05-repositories.png`
- [U6] Screenshot: log — `sources/ui/06-log.png`
- [U7] Screenshot: list of accounts — `sources/ui/07-accounts.png`
- [U8] Screenshot: common settings with the choice of the model — `sources/ui/08-settings-model.png`
- [U9] Screenshot: queue — `sources/ui/09-queue.png`
- [U10] Screenshot: overview — `sources/ui/10-overview.png`
- [U11] Screenshot: subscription — `sources/ui/11-subscription.png`
- [U12] Screenshot: list of reviews without a match — `sources/ui/12-reviews-empty.png`
- [U13] Screenshot: list of reviews, phone — `sources/ui/13-reviews-mobile.png`
- [U14] Screenshot: the last review of a pull request with the history, phone — `sources/ui/14-review-history-mobile.png`

## Main round

### Q1. Есть ли макеты интерфейса для этого изменения? (UI mockups)
Why this is asked: скриншоты макетов становятся источниками требований, и каждая кнопка на них получает решение.
- A. Да, я выгружу их как скриншоты
- B. Нет, макетов не будет
- C. Not yet defined
- X. Other (please specify)

[Answer]: X — макетов нет, ты сам нарисуй их в claude design там где мы все и делали, у нас там уже создан дизайн (chat)

### Q2. Подходит ли нарисованный макет: одна строка на PR в списке ревью, история ревью внутри, поиск, фильтры, сортировка и страницы в списках, выбор модели из списка? Список ожидающих ревью в очереди не сортируется, кнопок страниц нет там, где всё помещается на одну страницу, на телефоне есть поле «Sort by» с направлением. (follow-up to Q1)
Why this is asked: это решает, входят ли в изменение все новые элементы макета.
- A. Да, макет подходит
- B. Нет, его надо изменить
- C. Not yet defined
- X. Other (please specify)

[Answer]: A — ок, макет подходит, давай дальше (chat)

### Q3. Какие модели предлагать в списке «Model» в настройках? Сейчас это поле для текста, и в нём можно написать любое имя модели.
Why this is asked: это решает, какие значения есть в списке и можно ли задать точную версию модели.
- A. Только opus, sonnet и haiku, как на макете
- B. opus, sonnet, haiku и fable
- C. opus, sonnet, haiku, fable и пункт «Other», который открывает поле для точного имени модели
- D. Not yet defined
- X. Other (please specify)

[Answer]: C

### Q4. В этом чате мы обсуждали и другие улучшения. Какие из них включить в это изменение? (select all that apply)
Why this is asked: это задаёт границу изменения; всё, что не выбрано, в него не войдёт.
- A. Никакие: только списки и выбор модели
- B. Разбивка токенов по попыткам: новые, из кэша, ответ, и самый большой размер контекста
- C. Ручной запуск ревью комментарием `/review` в PR
- D. Право «Issues: read and write» в инструкции по установке, без которого бот не ставит реакции
- X. Other (please specify)

[Answer]: A

### Q5. Нужны ли этому изменению автоматические тесты, которые нажимают кнопки в браузере, и с каким сервером?
Why this is asked: E2E проверяет только то, что интерфейс и настоящий сервер работают вместе; остальное проверяют тесты ниже интерфейса. Ответ решает, будет ли этап E2E после реализации.
- A. Да, с настоящим сервером, запущенным локально на пустой тестовой базе
- B. Да, с заглушками вместо ответов сервера
- C. Нет, не нужны
- D. Not yet defined
- X. Other (please specify)
Recommended: A — the existing browser tests in `e2e/` already start the real server on an empty database

[Answer]: A

## Technical round

### Q6. Что показывать в строке PR, если в него только влили основную ветку? Бот тогда не делает новое ревью: он отмечает, что изменений нет, и прошлая оценка остаётся верной.
Why this is asked: это решает, что стоит в колонках оценки, риска и замечаний, когда последняя запись о ревью не имеет своей оценки. Например, PR с оценкой «Ready» после такого слияния может потерять её в списке.
- A. Прошлую оценку, риск и замечания, потому что они ещё верны
- B. Прочерки, как у ревью, которое упало или ещё идёт
- C. Not yet defined
- X. Other (please specify)
Recommended: A — the list of open pull requests in the code already treats the earlier review as valid for the new commit after such a merge

[Answer]: A

### Q7. Пользуется ли кто-то списком ревью через API напрямую, без нашего интерфейса, например своим скриптом?
Why this is asked: список станет группироваться по PR. Ответ решает, заменить ли прежний вызов API или оставить его рядом с новым.
- A. Нет, прежний вызов можно заменить
- B. Да, прежний вызов должен остаться и работать как раньше
- C. Not yet defined
- X. Other (please specify)

[Answer]: A
