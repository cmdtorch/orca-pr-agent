# Clarifications — build-web-interface

Depth: medium
Answer mode: chat

## Sources

- [desc] Developer description: "я сделал визуал в google stitch, но на контект особо не обращай внимания, надо под наше приложение создать экраны. можем через sdd kit сделать через вопросы мне"
- [D1] Design system "PR-Agent Ops" from the developer's Google Stitch project "PR Agent Analytics Dashboard" — `sources/D1.md`
- [U1] Screenshot: sign-in screen with a wrong password — `sources/ui/01-sign-in.png`
- [U2] Screenshot: overview, desktop — `sources/ui/02-overview.png`
- [U3] Screenshot: overview, phone — `sources/ui/02-overview-mobile.png`
- [U4] Screenshot: overview, light theme — `sources/ui/02-overview-light.png`
- [U5] Screenshot: queue, desktop — `sources/ui/03-queue.png`
- [U6] Screenshot: queue, phone — `sources/ui/03-queue-mobile.png`
- [U7] Screenshot: dialog to request a review — `sources/ui/04-request-review.png`
- [U8] Screenshot: list of reviews — `sources/ui/05-reviews.png`
- [U9] Screenshot: one review, done — `sources/ui/06-review-done.png`
- [U10] Screenshot: one review, failed — `sources/ui/07-review-failed.png`
- [U11] Screenshot: open pull requests — `sources/ui/08-pull-requests.png`
- [U12] Screenshot: list of repositories — `sources/ui/09-repositories.png`
- [U13] Screenshot: rules of one repository — `sources/ui/10-repository-rules.png`
- [U14] Screenshot: subscription limits — `sources/ui/11-subscription.png`
- [U15] Screenshot: log — `sources/ui/12-log.png`
- [U16] Screenshot: common settings — `sources/ui/13-settings.png`
- [U17] Screenshot: list of accounts — `sources/ui/14-accounts.png`
- [U18] Screenshot: dialog for a new account — `sources/ui/15-new-account.png`
- [U19] Screenshot: dialog for a new password of another account — `sources/ui/16-new-password.png`
- [U20] Screenshot: dialog for the own password — `sources/ui/17-change-password.png`
- [U21] Screenshot: overview while it loads — `sources/ui/18-overview-loading.png`
- [U22] Screenshot: overview without reviews — `sources/ui/19-overview-empty.png`
- [U23] Screenshot: overview after an error — `sources/ui/20-overview-error.png`
- [U24] Screenshot: queue while it loads — `sources/ui/21-queue-loading.png`
- [U25] Screenshot: empty queue — `sources/ui/22-queue-empty.png`
- [U26] Screenshot: queue while the limit is used up — `sources/ui/23-queue-limit.png`
- [U27] Screenshot: confirmation to cancel a review — `sources/ui/24-queue-cancel.png`
- [U28] Screenshot: list of reviews without a match — `sources/ui/25-reviews-empty.png`
- [U29] Screenshot: one review while it loads — `sources/ui/26-review-loading.png`
- [U30] Screenshot: no open pull requests — `sources/ui/27-pulls-empty.png`
- [U31] Screenshot: no repositories — `sources/ui/28-repositories-empty.png`
- [U32] Screenshot: confirmation to turn a repository off — `sources/ui/29-repositories-off.png`
- [U33] Screenshot: no limit data — `sources/ui/30-subscription-empty.png`
- [U34] Screenshot: used-up limit — `sources/ui/31-subscription-limit.png`
- [U35] Screenshot: log without a match — `sources/ui/32-log-empty.png`
- [U36] Screenshot: confirmation to block an account — `sources/ui/33-accounts-block.png`

## Main round

### Q1. Есть ли макеты интерфейса для этого изменения? (UI mockups)
Why this is asked: скриншоты макетов становятся источниками требований, и каждая кнопка на них получает решение.
- A. Да, я выгружу их как скриншоты
- B. Нет, макетов не будет
- C. Not yet defined
- X. Other (please specify)

[Answer]: X — визуал сделан в Google Stitch, но на его контент не обращать особого внимания: экраны под наше приложение надо создать (chat)

### Q2. Что должно получиться в конце этого изменения: только экраны в Google Stitch или ещё и работающий сайт?
Why this is asked: это решает, войдут ли в план код сайта, его тесты и установка, или только макеты.
- A. Экраны в Stitch, потом работающий сайт по ним
- B. Только экраны в Stitch; сайт будет отдельным изменением
- C. Not yet defined
- X. Other (please specify)

[Answer]: A

### Q3. Какие разделы сайта сделать?
Why this is asked: это решает, какие экраны и какие правила войдут в требования. Сервер готовит данные для девяти разделов: вход, сводка, очередь, список ревью с деталями, открытые pull request, репозитории с их правилами, общие настройки, журнал и аккаунты.
- A. Все девять разделов сразу
- B. Сначала вход, сводка, очередь и ревью; остальные позже
- C. Not yet defined
- X. Other (please specify)
Recommended: A — the server of the change productize-review-platform offers the data and actions of all nine sections, and there is no other page for them

[Answer]: A

### Q4. В визуале из Stitch есть элементы, для которых наш сервер не даёт данных. Какие из них нужны в продукте? (select all that apply)
Why this is asked: каждый выбранный элемент требует доработки сервера; невыбранные элементы останутся вне этого изменения.
- A. Доля замечаний, которые разработчики приняли
- B. Расход токенов модели и его цена
- C. Кнопка «Экспортировать CSV»
- D. Кнопка «Перезапустить сбои», которая повторяет все неудачные ревью сразу
- E. None
- X. Other (please specify)
Recommended: E — the developer said to pay little attention to the content of the visual, and the server has none of this data

[Answer]: B, X — Так как по подписке будет работать то хочу видеть состояние подписки на данный момент, лимиты какие пройдены какие остались недельная дневная и та же история лимита на каждую недею, то есть каждая неделя сколько % лимита была потрачена должна сохраняться

### Q5. На каком языке будет интерфейс?
Why this is asked: это решает все тексты на экранах. Сервер отвечает на английском, поэтому русский интерфейс должен переводить его ошибки, например «The repository is off».
- A. Только русский
- B. Только английский
- C. Русский и английский с переключателем
- D. Not yet defined
- X. Other (please specify)
Recommended: A — the design system from Stitch sets Russian as the language of the texts

[Answer]: B

### Q6. Какие темы оформления нужны?
Why this is asked: это решает, рисовать ли каждый экран в одном или в двух вариантах цвета. Визуал в Stitch тёмный, но в дизайн-системе есть и светлые цвета.
- A. Только тёмная
- B. Тёмная и светлая с переключателем
- C. Not yet defined
- X. Other (please specify)

[Answer]: B

### Q7. Должен ли сайт быть удобным на телефоне?
Why this is asked: это решает, нужны ли отдельные мобильные варианты экранов и правила для узкого экрана.
- A. Нет, только компьютер
- B. Да, все разделы работают на телефоне
- C. На телефоне нужны только просмотр и действия с очередью
- D. Not yet defined
- X. Other (please specify)
Recommended: B — the design system from Stitch says that on phones the grids fold into 1–2 columns and the menu slides out

[Answer]: B

### Q8. Нужны ли автоматические тесты, которые проходят по сайту в браузере, и с каким сервером?
Why this is asked: это решает, будет ли после разработки этап E2E. E2E проверяет только то, что сайт и настоящий сервер работают вместе; всё остальное проверяют тесты ниже интерфейса.
- A. Да, с настоящим сервером и пустой тестовой базой
- B. Да, с подставными ответами сервера
- C. Нет, для этого изменения не нужны
- D. Not yet defined
- X. Other (please specify)
Recommended: A — in the change productize-review-platform the developer chose browser tests with the real server and moved them to the new interface

[Answer]: A

### Q9. Вы хотите видеть дневной и недельный лимит подписки. У подписки Claude нет дневного лимита: есть окно на 5 часов и лимит на неделю. Что показывать? (follow-up to Q4)
Why this is asked: это решает, какие лимиты показывает экран подписки и что сервер сохраняет в историю.
- A. Окно на 5 часов и неделю: процент сейчас и время сброса; в истории процент каждой недели
- B. То же, и ещё расход недельного лимита по дням
- C. Только неделю и её историю
- D. Not yet defined
- X. Other (please specify)

[Answer]: A

### Q10. Вы выбрали «Расход токенов модели и его цена» и описали лимиты подписки. Нужен ли, кроме лимитов, расход токенов по каждому ревью? (follow-up to Q4)
Why this is asked: это решает, сохраняет ли сервер токены каждого ревью. При подписке цена в долларах — только оценка, а не счёт.
- A. Нет, нужны только лимиты подписки
- B. Да, токены каждого ревью и их сумма за период, без цены
- C. Да, токены и примерная цена в долларах
- D. Not yet defined
- X. Other (please specify)

[Answer]: B

### Q11. Подходят ли экраны макета: вход, сводка, очередь, ревью, открытые pull request, репозитории с правилами, подписка, журнал, настройки и аккаунты? (follow-up to Q3)
Why this is asked: после согласия каждая кнопка, каждое поле и каждое состояние на этих экранах входит в изменение.
- A. Да, экраны подходят
- B. Нет, их надо изменить
- C. Not yet defined
- X. Other (please specify)

[Answer]: A — «экраны подходят» (chat)

### Q12. На макете нет пустых экранов, загрузки и ошибок. Как сайт их показывает?
Why this is asked: это решает вид каждого раздела, когда данных нет, когда они ещё не пришли и когда сервер ответил ошибкой.
- A. Коротким текстом на месте данных; при ошибке есть кнопка «Try again», а уже показанные данные остаются на экране
- B. Всплывающим сообщением в углу; место данных остаётся пустым
- C. Not yet defined
- X. Other (please specify)

[Answer]: X — сделай тогда такие экраны: пустые, когда нет данных; ошибка с «попробовать снова»; загрузка скелетон

### Q13. Какие действия должны спрашивать подтверждение перед выполнением? (select all that apply)
Why this is asked: на макете эти действия срабатывают сразу; ответ решает, где появится окно «Вы уверены?».
- A. Отмена ревью, которое ждёт или выполняется
- B. Выключение репозитория: оно отменяет его ожидающие ревью
- C. Блокировка аккаунта: человек сразу теряет доступ
- D. None
- X. Other (please specify)
Recommended: B, C — the server cancels all waiting reviews of a repository that is turned off and ends the sessions of a blocked account at once; a cancelled review can be repeated with one button

[Answer]: A, B, C

### Q14. Что делает продукт, когда лимит подписки почти закончился или закончился? (follow-up to Q4)
Why this is asked: это решает, только ли показывает сайт лимиты или они влияют на очередь. Без паузы каждое ревью при пустом лимите трижды завершится ошибкой и получит состояние failed.
- A. Только показывает проценты
- B. Показывает предупреждение на всех экранах, начиная с 80%; очередь работает как обычно
- C. Показывает предупреждение с 80%, а при 100% очередь ждёт сброса лимита и потом продолжает сама
- D. Not yet defined
- X. Other (please specify)

[Answer]: X — Просто показывает. Когда лимит достигнут, то PR-ы ждут в очереди, и приложение ждёт окончания лимита, чтобы продолжить делать PR-ы из очереди. Когда упёрлись в лимит, всем, кто в очереди, добавить ещё реакцию о том, что ревью опаздывает

### Q15. Вы думали, что бот ставит реакцию «глаза», когда PR попадает в очередь. Сейчас он ставит её позже, когда ревью начинается. Когда ставить «глаза»? (follow-up to Q14)
Why this is asked: это решает, видит ли автор PR сразу, что бот его заметил, особенно когда ревью долго ждёт.
- A. Сразу, когда PR попадает в очередь
- B. Как сейчас, когда ревью начинается
- C. Not yet defined
- X. Other (please specify)

[Answer]: X — Давай 3 вида реакций: когда в очереди, в процессе, задержка из-за лимита

### Q16. Как показать в GitHub, что ревью опаздывает из-за лимита? GitHub разрешает только восемь реакций: 👍 👎 😄 😕 ❤️ 🎉 🚀 👀. Часов среди них нет. (follow-up to Q14)
Why this is asked: это решает, что бот ставит на каждый PR в очереди, когда лимит закончился, и поймёт ли автор причину.
- A. Реакция 😕 и текст в статусе коммита: ревью ждёт лимит, с временем сброса
- B. Только реакция 😕
- C. Только текст в статусе коммита
- D. Not yet defined
- X. Other (please specify)

[Answer]: X — ⏳ + текст об этом и когда продолжится

### Q17. Вы хотите три реакции: PR в очереди, ревью идёт, задержка из-за лимита. Какие из восьми реакций GitHub взять? (follow-up to Q15)
Why this is asked: это решает, какую реакцию бот ставит в каждом из трёх состояний. При смене состояния бот убирает прежнюю реакцию.
- A. В очереди 👀, ревью идёт 🚀, задержка 😕
- B. В очереди 👍, ревью идёт 👀, задержка 😕
- C. Not yet defined
- X. Other (please specify)

[Answer]: X — глаза в очереди, ракета идёт, задержка ⏳; если нет ⏳, покажи, какие ещё есть

### Q18. Вы хотите текст «⏳ ревью опаздывает и продолжится тогда-то». GitHub не принимает ⏳ как реакцию, но принимает в тексте. Где показать этот текст? (follow-up to Q16)
Why this is asked: это решает, получат ли участники PR уведомление и где они увидят причину задержки.
- A. В комментарии к PR; бот удаляет комментарий, когда ревью начинается
- B. В статусе коммита, рядом с проверками PR; уведомления нет
- C. И в комментарии, и в статусе
- D. Not yet defined
- X. Other (please specify)

[Answer]: C — и в статусе, и в комментарии

### Q19. Реакции ⏳ в GitHub нет. Для очереди вы взяли 👀, для идущего ревью 🚀. Какую из оставшихся реакций взять для задержки из-за лимита: 👍 👎 😄 😕 ❤️ 🎉? (follow-up to Q17)
Why this is asked: это решает, будет ли у бота третья реакция и какая. Знак ⏳ в любом случае будет в комментарии и в статусе.
- A. 😕
- B. 👎
- C. Без третьей реакции: остаётся 👀, а задержку показывают комментарий и статус с ⏳
- D. Not yet defined
- X. Other (please specify)

[Answer]: C

## Technical round

### Q20. На чём строить сайт?
Why this is asked: это новая зависимость; от неё зависят установка продукта, тесты и разбивка задач.
- A. React и TypeScript со сборкой Vite: сайт — это готовые файлы, их отдаёт нынешний сервер, новый контейнер не нужен
- B. Next.js (React и TypeScript): сайту нужен свой контейнер с Node.js
- C. Not yet defined
- X. Other (please specify)
Recommended: A — in the design of the server only one container opens one local port, and all pages need a sign-in, so ready files fit without one more service

[Answer]: A
