# UI Inventory

## Screenshots

| Tag | File | Fingerprint |
|---|---|---|
| U1 | 01-reviews.png | 678bbbac9f36ae675ae63f83fd27cb71c0d0cf250e9acda0def70e6dfa7ae8f1 |
| U2 | 02-review-history.png | 3c4be9b45687b91da90209225c737455a6b1de8f9b2b2f00a2dab99e5b34808d |
| U3 | 03-review-earlier.png | 7335602e43c5c371f529b385e7640ae6d9b6ac2355baa29ea8b243fdfb004dff |
| U4 | 04-pull-requests.png | df8f423b2adfc58c46d2a8db12a3b4f63d3acb1be23d19607c1a36f499a8a509 |
| U5 | 05-repositories.png | 1cf812ef0618e8cc945f5300e2be5c96b61ef25a714ca25000a7950a0441b550 |
| U6 | 06-log.png | 9a80430bb7b1247c1d37b7564f7424e7caa0449e6fab1e635a58fcdd29fadfea |
| U7 | 07-accounts.png | d2cc1dc6382e9b0448e98134ca1df155ea98906c06a463c862639a5136b20e39 |
| U8 | 08-settings-model.png | 1b6538184045d4a4c25b1230712d36bc00d00ee7fa8cf87c686d8a056596957c |
| U9 | 09-queue.png | 12131714a6e4de15cf0d1fb156476c484a8c4f0f33de81595483c958657d9841 |
| U10 | 10-overview.png | 4fd2fedc9a1b3445cffc358be7ae22da0a2fc8671e9de6a8e5b51613747443a9 |
| U11 | 11-subscription.png | cca910e1686e8d98c3450909ba75bedcedf8dee74921d5438a2929919e60a7bc |
| U12 | 12-reviews-empty.png | c96ae634aeca1c840b10cbde37a8243f1a36ad545a2e5ab67c9521d0c356c328 |
| U13 | 13-reviews-mobile.png | 214d8598b02a27d996fe69a932a42992d100a8a08223bc9efd02c65770c46190 |
| U14 | 14-review-history-mobile.png | 00f10aa139d9b392eb1c9f8b732d82fb2035ace518d2bb4b1a11488b7fc5c3ba |

## Screen: reviews

Screenshots: U1 (desktop), U13 (phone), U12 (empty)

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | desktop, phone, empty | existing | — | — |
| theme-button | button | desktop, phone, empty | existing | — | — |
| own-login-button | button | desktop, phone, empty | existing | — | — |
| sign-out-button | button | desktop, phone, empty | existing | — | — |
| search-field | field | desktop, phone, empty | in scope | [desc][Q2] | list-controls :: Search over all pages |
| repository-filter | field | desktop, phone, empty | in scope | [desc][Q2] | review-pages :: Filter the reviews |
| author-filter | field | desktop, phone, empty | in scope | [desc][Q2] | review-pages :: Filter the reviews |
| state-filter | field | desktop, phone, empty | in scope | [desc][Q2] | review-pages :: Filter the reviews |
| from-date | field | desktop, phone, empty | in scope | [desc][Q2] | review-pages :: Period with one day |
| to-date | field | desktop, phone, empty | in scope | [desc][Q2] | review-pages :: Period with one day |
| sort-headers | button | desktop | in scope | [desc][Q2] | list-controls :: Columns of the reviews; list-controls :: Sort by a number |
| sort-field | field | phone | in scope | [desc][Q2] | list-controls :: Sort on a phone |
| sort-direction-button | button | phone | in scope | [desc][Q2] | list-controls :: Sort on a phone |
| review-link | link | desktop, phone | in scope | [desc][Q2] | review-pages :: Open the last review |
| previous-button | button | desktop, phone | in scope | [desc][Q2] | review-pages :: Next page of reviews |
| next-button | button | desktop, phone | in scope | [desc][Q2] | review-pages :: Next page of reviews |
| empty-state | state | empty | in scope | [desc][Q2] | review-pages :: No review matches |
| clear-filters-button | button | empty | in scope | [desc][Q2] | review-pages :: Clear the filters of reviews |
| wrong-period-state | state | desktop, phone | existing | — | — |
| loading-state | state | desktop, phone | existing | — | — |
| error-state | state | desktop, phone | existing | — | — |
| try-again-button | button | desktop, phone | existing | — | — |

## Screen: review-details

Screenshots: U2 (last), U3 (earlier), U14 (phone)

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | last, earlier, phone | existing | — | — |
| theme-button | button | last, earlier, phone | existing | — | — |
| own-login-button | button | last, earlier, phone | existing | — | — |
| sign-out-button | button | last, earlier, phone | existing | — | — |
| history-links | link | last, earlier, phone | in scope | [desc][Q2] | review-pages :: History of a pull request; review-pages :: Open an earlier review |
| earlier-review-state | state | earlier | in scope | [desc][Q2] | review-pages :: Earlier review says so |
| last-review-link | link | earlier | in scope | [desc][Q2] | review-pages :: Earlier review says so |
| back-link | link | last, earlier, phone | existing | — | — |
| github-link | link | last, earlier, phone | existing | — | — |
| repeat-button | button | last, earlier, phone | existing | — | — |
| failed-attempt-state | state | last, phone | existing | — | — |
| unconfirmed-finding-state | state | last, phone | existing | — | — |
| missing-review-state | state | last, earlier, phone | existing | — | — |
| loading-state | state | last, earlier, phone | existing | — | — |
| error-state | state | last, earlier, phone | existing | — | — |
| try-again-button | button | last, earlier, phone | existing | — | — |

## Screen: pull-requests

Screenshots: U4

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| search-field | field | — | in scope | [desc][Q2] | review-pages :: Search the open pull requests |
| repository-filter | field | — | in scope | [desc][Q2] | review-pages :: Filter the open pull requests |
| author-filter | field | — | in scope | [desc][Q2] | review-pages :: Filter the open pull requests |
| state-filter | field | — | in scope | [desc][Q2] | review-pages :: Filter the open pull requests; review-pages :: States of the filter |
| sort-headers | button | — | in scope | [desc][Q2] | list-controls :: Sort the open pull requests |
| phone-sort-controls | field | — | in scope | [desc][Q2] | list-controls :: Sort another list on a phone |
| previous-button | button | — | in scope | [desc][Q2] | list-controls :: List with two pages |
| next-button | button | — | in scope | [desc][Q2] | list-controls :: List with two pages |
| no-match-state | state | — | in scope | [desc][Q2] | list-controls :: Nothing matches |
| clear-filters-button | button | — | in scope | [desc][Q2] | list-controls :: Clear the search |
| review-link | link | — | existing | — | — |
| github-link | link | — | existing | — | — |
| request-review-button | button | — | existing | — | — |
| unreviewed-commit-state | state | — | existing | — | — |
| empty-state | state | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |

## Screen: repositories

Screenshots: U5

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| search-field | field | — | in scope | [desc][Q2] | management-pages :: Search a repository |
| state-filter | field | — | in scope | [desc][Q2] | management-pages :: Repositories that are off |
| sort-headers | button | — | in scope | [desc][Q2] | list-controls :: Sort the repositories |
| phone-sort-controls | field | — | in scope | [desc][Q2] | list-controls :: Sort another list on a phone |
| page-buttons | button | — | in scope | [desc][Q2] | list-controls :: Pages of the repositories and accounts |
| no-match-state | state | — | in scope | [desc][Q2] | list-controls :: Nothing matches |
| clear-filters-button | button | — | in scope | [desc][Q2] | list-controls :: Clear the search |
| review-switch | toggle | — | existing | — | — |
| server-off-state | state | — | existing | — | — |
| rules-button | button | — | existing | — | — |
| empty-state | state | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |

## Screen: log

Screenshots: U6

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| search-field | field | — | in scope | [desc][Q2] | management-pages :: Search the log |
| sort-headers | button | — | in scope | [desc][Q2] | list-controls :: Sort the log |
| phone-sort-controls | field | — | in scope | [desc][Q2] | list-controls :: Sort another list on a phone |
| repository-filter | field | — | existing | — | — |
| from-date | field | — | existing | — | — |
| to-date | field | — | existing | — | — |
| only-problems-toggle | toggle | — | existing | — | — |
| previous-button | button | — | existing | — | — |
| next-button | button | — | existing | — | — |
| empty-state | state | — | existing | — | — |
| clear-filters-button | button | — | in scope | [desc][Q2] | management-pages :: Search the log without a result |
| wrong-period-state | state | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |

## Screen: accounts

Screenshots: U7

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| search-field | field | — | in scope | [desc][Q2] | management-pages :: Search an account |
| state-filter | field | — | in scope | [desc][Q2] | management-pages :: Blocked accounts |
| sort-headers | button | — | in scope | [desc][Q2] | list-controls :: Sort the accounts |
| phone-sort-controls | field | — | in scope | [desc][Q2] | list-controls :: Sort another list on a phone |
| page-buttons | button | — | in scope | [desc][Q2] | list-controls :: Pages of the repositories and accounts |
| no-match-state | state | — | in scope | [desc][Q2] | list-controls :: Nothing matches |
| clear-filters-button | button | — | in scope | [desc][Q2] | list-controls :: Clear the search |
| new-account-button | button | — | existing | — | — |
| change-password-button | button | — | existing | — | — |
| new-password-button | button | — | existing | — | — |
| block-button | button | — | existing | — | — |
| unblock-button | button | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |

## Screen: settings

Screenshots: U8

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| model-field | field | — | in scope | [desc][Q3] | management-pages :: Choose the model |
| other-model-field | field | — | in scope | [Q3] | management-pages :: Field for the exact name; management-pages :: Exact name of a model; management-pages :: Model that is not in the choice |
| wrong-model-state | state | — | in scope | [Q3] | management-pages :: Wrong model on the page |
| number-fields | field | — | existing | — | — |
| text-fields | field | — | existing | — | — |
| effort-field | field | — | existing | — | — |
| remove-button | button | — | existing | — | — |
| save-button | button | — | existing | — | — |
| read-only-approval | state | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |

## Screen: queue

Screenshots: U9

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| failed-sort-headers | button | — | in scope | [desc][Q2] | list-controls :: Sort the failed reviews |
| phone-sort-controls | field | — | in scope | [desc][Q2] | list-controls :: Sort another list on a phone |
| page-buttons | button | — | in scope | [desc][Q2] | list-controls :: List of the waiting reviews with two pages; list-controls :: Pages of the failed reviews |
| request-review-button | button | — | existing | — | — |
| review-link | link | — | existing | — | — |
| cancel-running-button | button | — | existing | — | — |
| move-front-button | button | — | existing | — | — |
| cancel-waiting-button | button | — | existing | — | — |
| open-failed-button | button | — | existing | — | — |
| repeat-failed-button | button | — | existing | — | — |
| empty-state | state | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |

## Screen: overview

Screenshots: U10

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| group-sort-headers | button | — | in scope | [desc][Q2] | list-controls :: Sort the groups of the overview |
| phone-sort-controls | field | — | in scope | [desc][Q2] | list-controls :: Sort another list on a phone |
| page-buttons | button | — | in scope | [desc][Q2] | list-controls :: Pages of the groups |
| repository-filter | field | — | existing | — | — |
| period-choice | menu | — | existing | — | — |
| limit-link | link | — | existing | — | — |
| empty-state | state | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |

## Screen: subscription

Screenshots: U11

| Element | Type | Variants | Decision | Source | Scenarios |
|---|---|---|---|---|---|
| section-navigation | menu | — | existing | — | — |
| theme-button | button | — | existing | — | — |
| own-login-button | button | — | existing | — | — |
| sign-out-button | button | — | existing | — | — |
| token-sort-headers | button | — | in scope | [desc][Q2] | list-controls :: Row with the sum |
| phone-sort-controls | field | — | in scope | [desc][Q2] | list-controls :: Sort another list on a phone |
| page-buttons | button | — | in scope | [desc][Q2] | list-controls :: Row with the sum on two pages |
| five-hour-limit | state | — | existing | — | — |
| week-limit | state | — | existing | — | — |
| missing-limits-state | state | — | existing | — | — |
| loading-state | state | — | existing | — | — |
| error-state | state | — | existing | — | — |
| try-again-button | button | — | existing | — | — |
