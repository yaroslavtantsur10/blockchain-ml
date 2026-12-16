# PhotoChain

Фотобіржа з автоматичною категоризацією зображень на основі блокчейну та машинного навчання.

**Автор:** Танцур Ярослав Сергійович
**Група:** ПЗПІ-23-8
**Університет:** ХНУРЕ
**Варіант:** № 5

## Опис проєкту

PhotoChain призначений для автоматичного визначення категорій і тегів фотографій, оцінювання їхньої технічної якості, створення NFT та проведення операцій купівлі-продажу через смарт-контракти.

## Архітектура

- ImageNFT — створення та облік NFT стандарту ERC-721.
- Marketplace — продаж NFT, escrow та розподіл коштів.
- MLRegistry — реєстрація моделей, запитів і результатів аналізу.
- SQLite — позаблокчейнове зберігання зображень.
- Оракул — передавання результатів аналізу до блокчейну.
- ML-підсистема — класифікація, визначення тегів та оцінювання якості.
- Вебінтерфейс — взаємодія користувачів із системою.

## Поточний стан

### Лабораторна робота № 1

Виконано проєктування системи, аналіз предметної області, порівняння аналогів, формування вимог, вибір технологій, створення UML-діаграм та початковий аналіз набору даних.

### Лабораторна робота № 2

Реалізовано три смарт-контракти, керування ролями, аварійну зупинку, реєстрацію результатів аналізу, випуск NFT, продаж зображень та розподіл коштів.

Реалізовано SQLite-сховище та перевірку цілісності зображень за SHA-256.

Контракти протестовано локально, розгорнуто та верифіковано в тестовій мережі Sepolia.

На цьому етапі оракул використовує тестову модель stub-1.0.0. Навчання реальних ML-моделей, серверна частина та вебінтерфейс належать до наступних етапів проєкту.

## Технології

- Solidity 0.8.28.
- Hardhat 3.25.0.
- OpenZeppelin Contracts 5.6.1.
- ethers.js 6.17.0.
- Node.js 24.
- Python 3.11.
- SQLite.
- Slither 0.11.6.
- Ethereum Sepolia.

## Структура репозиторію

- docs/ — документація проєкту.
- docs/diagrams/ — UML-діаграми лабораторної роботи № 1.
- docs/diagrams/lr2/ — актуалізовані UML-діаграми.
- contracts/ — смарт-контракти.
- test/ — автоматичні тести.
- scripts/ — сценарії розгортання, тестування та демонстрації.
- oracle/ — тестовий ML-оракул.
- storage/ — SQLite-сховище та перевірка цілісності.
- tools/branch-coverage/ — середовище вимірювання покриття гілок.
- notebooks/ — Jupyter Notebook для аналізу даних.
- reports/eda/ — результати аналізу даних.
- reports/lr2/ — результати лабораторної роботи № 2.
- ml/ — каталог ML-компонентів.
- backend/ — каталог серверної частини.
- frontend/ — каталог вебінтерфейсу.
- requirements.txt — залежності Python.
- .env.example — шаблон змінних середовища.

## Підготовка середовища

Потрібні Python 3.11, Node.js 24 та Git.

Команди для Windows PowerShell:

```powershell
git clone https://github.com/yaroslavtantsur10/blockchain-ml.git
cd blockchain-ml

npm ci

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Набір даних

Intel Image Classification:

https://www.kaggle.com/datasets/puneet6060/intel-image-classification

Архів набору даних необхідно розпакувати в каталог data/raw/.

Набір містить 24 335 зображень. Початковий аналіз охопив 14 034 навчальні зображення шести категорій.

Для повторного виконання аналізу:

```powershell
.\.venv\Scripts\python.exe -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=900 notebooks/01_dataset_eda.ipynb
```

Початкові файли набору даних не включено до репозиторію.

## Компіляція та тестування

```powershell
npm run compile
npm test
npm run coverage
```

Результати тестування:

| Показник | Результат |
|---|---:|
| Успішні автоматичні тести | 117 |
| Покриття рядків | 100 % |
| Покриття операторів | 100 % |
| Покриття функцій | 100 % |
| Покриття гілок | 96,53 % |

Покриття гілок виміряно в окремому середовищі Hardhat 2 із solidity-coverage.

Результати збережено в каталозі reports/lr2/coverage/final/.

Для відтворення покриття гілок у середовищі Hardhat 2 з кореня репозиторію:

```powershell
Copy-Item contracts tools/branch-coverage/ -Recurse -Force
Push-Location tools/branch-coverage
npm ci
npx hardhat coverage
Pop-Location
```

Окреме середовище містить адаптовані тести, конфігурацію та зафіксовані версії залежностей. Допоміжний контракт WithdrawalProbe виключено з розрахунку покриття основних контрактів.

## Локальна демонстрація

Перевірка тестового ML-оракула:

```powershell
npx hardhat run scripts/oracle-demo.js
```

Перевірка цілісності зображення:

```powershell
.\.venv\Scripts\python.exe storage/integrity_demo.py
```

Для виконання цих сценаріїв необхідний файл:

data/raw/seg_pred/seg_pred/10004.jpg

## Безпека

Реалізовано:

- DEFAULT_ADMIN_ROLE, ORACLE_ROLE та PAUSER_ROLE.
- Керування адресою оракула.
- Захист від повторного входу.
- Перевірку станів оголошення.
- Контроль прав доступу.
- Фіксацію комісії під час створення оголошення.
- Окреме виведення коштів.
- Перевірку цілісності зображень за SHA-256.

Підсумковий статичний аналіз Slither:

| Контракт | Зауваження |
|---|---:|
| MLRegistry | 0 |
| ImageNFT | 0 |
| Marketplace | 5 |

Зауваження Marketplace стосуються використання block.timestamp та низькорівневого виклику під час виведення коштів.

Результати аналізу не є гарантією відсутності всіх вразливостей.

## Оптимізація газу

Оптимізовано розміщення полів структур Decision та Listing у сховищі контрактів.

| Операція | До оптимізації | Після оптимізації | Економія |
|---|---:|---:|---:|
| submitDecision | 175971 | 154120 | 12,42 % |
| createListing | 183769 | 161695 | 12,01 % |
| mint | 254851 | 252737 | 0,83 % |
| buy | 123040 | 121051 | 1,62 % |
| cancelListing | 71436 | 69453 | 2,78 % |
| expireListing | 54259 | 52276 | 3,65 % |

Витрати газу повного сценарію продажу зменшено з 928880 до 880852 одиниць, тобто на 5,17 %.

Наведені значення отримано в локальному середовищі Hardhat.

Для повторного вимірювання поточної реалізації:

```powershell
$env:GAS_PHASE = "after"
npx hardhat run scripts/gas-benchmark.js
.\.venv\Scripts\python.exe scripts/gas-chart.py
.\.venv\Scripts\python.exe scripts/gas-cost.py
```

Початкові вимірювання збережено в reports/lr2/gas/before.json та before.csv.

Коміт початкових вимірювань: c6f3e1f.

## Розгортання в Sepolia

Chain ID: 11155111.

Усі три контракти верифіковано в Etherscan зі статусом Exact Match.

| Контракт | Адреса |
|---|---|
| MLRegistry | [0x31Aad3417e26CfD8ebD5E81149d7c7B4eE6cC822](https://sepolia.etherscan.io/address/0x31Aad3417e26CfD8ebD5E81149d7c7B4eE6cC822#code) |
| ImageNFT | [0x8B3D322FEb67dB339DbA5040316FA7f4498c143a](https://sepolia.etherscan.io/address/0x8B3D322FEb67dB339DbA5040316FA7f4498c143a#code) |
| Marketplace | [0x7C2dCD2E96488A2282c974f70ac1c6Df32be4D74](https://sepolia.etherscan.io/address/0x7C2dCD2E96488A2282c974f70ac1c6Df32be4D74#code) |

Для нового розгортання необхідно створити локальний файл .env на основі .env.example та заповнити змінні SEPOLIA_RPC_URL, SEPOLIA_PRIVATE_KEY і ETHERSCAN_API_KEY.

```powershell
Copy-Item .env.example .env
notepad .env
```

Після налаштування:

```powershell
npx hardhat run scripts/check-sepolia.js --network sepolia
npx hardhat run scripts/deploy-sepolia.js --network sepolia
```

Повторне розгортання не потрібне для перегляду наявних контрактів.

Перед новим розгортанням необхідно зберегти попередні звіти окремо та перевірити обмеження сценаріїв щодо повторного запуску.

## Демонстраційний сценарій Sepolia

Виконано дев'ять підтверджених транзакцій.

| Показник | Результат |
|---|---|
| Зображення | 10004.jpg |
| Версія тестової моделі | stub-1.0.0 |
| Категорія | forest |
| Теги | water, vegetation |
| Тестова оцінка якості | 85/100 |
| Тестова впевненість | 92 % |
| Token ID | 1 |
| Listing ID | 1 |
| Ціна | 0,001 ETH |
| Дохід автора | 0,00095 ETH |
| Комісія платформи | 0,00005 ETH |

Основні транзакції:

- [Запис рішення оракула](https://sepolia.etherscan.io/tx/0x1d21d869f9ee235ade91f6ee1ec880bcc4c58b1f7dd07ebe83f7628afb021c39).
- [Випуск NFT](https://sepolia.etherscan.io/tx/0x3485ac15feeba2dfd10ad373c05c5016b506b598f8dec5cb1a2c488de54274fc).
- [Створення оголошення](https://sepolia.etherscan.io/tx/0xa053c011e3cd390e3ee877800fee690c21f60e76c52a695f16f7d510f1363750).
- [Купівля NFT](https://sepolia.etherscan.io/tx/0x34048448fcde215e16aed9bc294b8bc739c09c62165b4ff8f48a227eb9e88aa7).
- [Виведення коштів автора](https://sepolia.etherscan.io/tx/0x7b94a61a69f5b7c0d7d96789cbc26c85f997361fa0b6ff7a10c8316181bce470).
- [Виведення комісії платформи](https://sepolia.etherscan.io/tx/0xac51edaa6c127127dcb15adcd48e1286b00938315e84254e14a1100d11376261).

Перевірено пошук оголошення за тегом water, зміну власника NFT та розподіл коштів.

Повторну купівлю відхилено з помилкою ListingNotActive під час eth_call.

Повний перелік транзакцій збережено у файлі [sepolia-demo.json](reports/lr2/demo/sepolia-demo.json).

Сценарії підготовки демонстраційних облікових записів та виконання нового продажу:

```powershell
node scripts/prepare-demo-accounts.js
node scripts/check-demo-balances.js
node scripts/fund-demo-accounts.js
npx hardhat run scripts/sepolia-demo.js --network sepolia
```

Ці сценарії використовують тестові ETH та не призначені для повторного запуску поверх завершеної демонстрації без підготовки нового стану.

## Перевірка цілісності в Sepolia

```powershell
node scripts/sepolia-integrity.js
```

Хеш зображення отримується з розгорнутого контракту ImageNFT та порівнюється з SHA-256 даних у SQLite.

| Стан зображення | Результат |
|---|---|
| Оригінальне | True |
| Модифіковане | False |
| Відновлене | True |

Результати збережено у файлі [sepolia-integrity.json](reports/lr2/demo/sepolia-integrity.json).

## Проєктна документація

### Лабораторна робота № 1

- [Концепція](docs/concept.md)
- [Огляд досліджень](docs/research.md)
- [Порівняння аналогів](docs/analogs.md)
- [Вимоги](docs/requirements.md)
- [Вибір технологій](docs/technology.md)
- [Архітектура](docs/architecture.md)
- [UML-діаграми](docs/diagrams/)
- [ML-пайплайн](docs/ml_pipeline.md)
- [Ризики та план реалізації](docs/project_plan.md)

### Лабораторна робота № 2

- [Зміни відносно ЛР № 1](docs/lr2_changes.md)
- [Документація контрактів](docs/lr2_contracts.md)
- [Актуалізовані UML-діаграми](docs/diagrams/lr2/)
- [Підсумкове тестування](docs/lr2_final_testing.md)
- [Аналіз безпеки](docs/lr2_security.md)
- [Чек-лист безпеки](docs/lr2_security_checklist.md)
- [Оптимізація газу](docs/lr2_gas.md)

Для повторного створення актуалізованих діаграм:

```powershell
.\.venv\Scripts\python.exe docs/diagrams/lr2/render_diagrams.py
```

## Обмеження реалізації

- Оракул використовує тестові результати замість реальної ML-моделі.
- Хеш зображення підтверджує цілісність, але не авторське право.
- Під час повторного продажу кошти отримує поточний продавець.
- Пряме передавання NFT до Marketplace поза createListing може призвести до блокування токена.
- У демонстрації адміністратор, оракул та платформа використовують одну адресу. Автор і покупець мають окремі адреси.
- Причину розбіжності між локальними та мережевими вимірюваннями газу остаточно не встановлено.

Приватні ключі, локальні бази даних, файли набору даних та змінні середовища не включаються до репозиторію.

## Використання ШІ

ChatGPT використовувався як допоміжний інструмент для пошуку інформації, підготовки документації, діаграм та програмного коду. Виконання команд, тестування, розгортання контрактів і перевірку результатів здійснено в локальному середовищі.