# Реалізація смарт-контрактів PhotoChain

## MLRegistry

Контракт зберігає версії моделей, запити на аналіз
зображень та результати роботи оракула.

| Функція | Хто викликає | Зміна стану | Подія | Основні помилки |
|---|---|---|---|---|
| registerModel | Адміністратор | Реєстрація моделі | ModelRegistered | InvalidModel, ModelAlreadyRegistered |
| requestAnalysis | Автор | Створення запиту | AnalysisRequested | InvalidImageHash |
| submitDecision | Оракул | Запис рішення та оновлення запиту | DecisionRecorded | UnknownRequest, DecisionAlreadyRecorded, InvalidImageHash, UnknownModel, InvalidQuality, InvalidConfidence, InvalidTags |
| getDecision | Будь-хто | Немає | Немає | UnknownDecision |
| setOracle | Адміністратор | Заміна оракула | OracleChanged, події ролей | InvalidAddress |
| grantRole | Адміністратор ролі | Надання ролі | RoleGranted | OracleRoleManagedSeparately |
| revokeRole | Адміністратор ролі | Відкликання ролі | RoleRevoked | OracleRoleManagedSeparately |
| renounceRole | Власник ролі | Відмова від ролі | RoleRevoked | OracleRoleManagedSeparately |
| pause | PAUSER_ROLE | Зупинка запису | Paused | EnforcedPause |
| unpause | PAUSER_ROLE | Відновлення запису | Unpaused | ExpectedPause |

## ImageNFT

Контракт реалізує колекцію ERC-721 PhotoChain Images
із символом PHOTO. Кожен токен пов'язаний із хешем
зображення та зареєстрованим рішенням оракула.

| Функція | Хто викликає | Зміна стану | Подія | Основні помилки |
|---|---|---|---|---|
| mint | Автор запиту | Створення NFT | ImageMinted, Transfer, MetadataUpdate | InvalidDecision, ImageAlreadyMinted, UnauthorizedAuthor, InvalidURI |
| getImageHash | Будь-хто | Немає | Немає | ERC721NonexistentToken |
| approve | Власник або уповноважений оператор | Дозвіл на передавання | Approval | ERC721InvalidApprover, ERC721NonexistentToken |
| setApprovalForAll | Власник | Дозвіл оператору | ApprovalForAll | ERC721InvalidOperator |
| transferFrom | Власник або уповноважена адреса | Зміна власника | Transfer | Помилки ERC-721 |
| safeTransferFrom | Власник або уповноважена адреса | Безпечна зміна власника | Transfer | Помилки ERC-721 |
| ownerOf | Будь-хто | Немає | Немає | ERC721NonexistentToken |
| tokenURI | Будь-хто | Немає | Немає | ERC721NonexistentToken |
| supportsInterface | Будь-хто | Немає | Немає | Немає |
| pause | PAUSER_ROLE | Зупинка випуску NFT | Paused | EnforcedPause |
| unpause | PAUSER_ROLE | Відновлення випуску NFT | Unpaused | ExpectedPause |

## Marketplace

Контракт керує оголошеннями, тимчасовим зберіганням
NFT, продажем та розподілом коштів.

| Функція | Хто викликає | Зміна стану | Подія | Основні помилки |
|---|---|---|---|---|
| createListing | Власник NFT | None -> Active | ListingCreated, Transfer | InvalidPrice, InvalidExpiration, ListingAlreadyExists, NotTokenOwner |
| buy | Покупець | Active -> Sold | ListingSold, Transfer | ListingNotActive, ListingExpiredError, SelfPurchase, IncorrectPayment |
| cancelListing | Продавець | Active -> Cancelled | ListingCancelled, Transfer | ListingNotActive, NotSeller, ListingExpiredError |
| expireListing | Будь-хто | Active -> Expired | ListingExpired, Transfer | ListingNotActive, ListingNotExpired |
| withdraw | Отримувач коштів | Обнулення внутрішнього балансу | FundsWithdrawn | NothingToWithdraw, TransferFailed |
| setFee | Адміністратор | Зміна комісії майбутніх оголошень | FeeUpdated | InvalidFee |
| pause | PAUSER_ROLE | Зупинка створення оголошень та покупок | Paused | EnforcedPause |
| unpause | PAUSER_ROLE | Відновлення торгівлі | Unpaused | ExpectedPause |

У таблицях наведено основні функції системи.
Автоматичні getter-функції та успадковані службові
методи OpenZeppelin окремо не деталізовано.

Для функцій з обмеженням доступу також можливі
помилки AccessControl. Для функцій whenNotPaused
можлива помилка EnforcedPause. Для функцій
nonReentrant можлива ReentrancyGuardReentrantCall.

## Ролі та повноваження

- DEFAULT_ADMIN_ROLE: керування ролями, моделями,
  адресою оракула та комісією.
- ORACLE_ROLE: запис результатів аналізу.
- PAUSER_ROLE: аварійна зупинка та відновлення операцій.
- Автор: створення запиту та випуск NFT.
- Продавець: створення та скасування оголошення.
- Покупець: придбання NFT.
- Платформа: отримання комісії.

Автор, продавець і покупець є функціональними
ролями користувачів, а не окремими ролями AccessControl.

## Розподіл коштів

Комісія розраховується в базисних пунктах.

platformFee = floor(price * feeSnapshot / 10000)

sellerAmount = price - platformFee

За початкової комісії 500 базисних пунктів
продавець отримує 95 %, а платформа 5 %
з урахуванням округлення до цілих wei.

Комісія фіксується під час створення оголошення.
Виведення коштів здійснюється окремими транзакціями.

## Обмеження реалізації

- Оракул використовує тестові, а не прогнозовані ML-моделлю результати.
- Хеш зображення підтверджує цілісність даних, але не авторське право.
- Під час повторного продажу кошти отримує поточний продавець, а не обов'язково первинний автор.
- Пряме передавання NFT до Marketplace поза createListing може призвести до блокування токена.
- У демонстрації Sepolia адміністратор, оракул і платформа використовують одну адресу. Автор і покупець мають окремі адреси.
- Причину розбіжності між локальними та мережевими вимірюваннями газу остаточно не встановлено.