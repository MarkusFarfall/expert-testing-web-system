# Экспертиза КТПП (`expert-testing-web-system`)

Веб-платформа подготовки и аттестации экспертов. Поддерживает несколько независимых банков вопросов, тренировочный и экзаменационный режимы с таймером, историю попыток с разбором ошибок, выгрузку официальных ведомостей в PDF/Excel, панель администратора и отдельный Telegram-бот мониторинга.

🔗 **Живая версия:** [expert-testing-web-system.vercel.app]([https://expert-testing-web-system.vercel.app](https://markusfarfall.github.io/expert-testing-web-system/))

**Стек:** Next.js 16 · React 19 · TypeScript 5.9 · Tailwind CSS 4 · Deno 2 (Edge / HTTP API) · PostgreSQL · Drizzle ORM · Python 3 (Telegram-бот) · Playwright

---

## Основные возможности

| Модуль | Что реализовано |
|---|---|
| **Тестирование** | Независимые банки вопросов, общий и выборочный режимы по тематическим блокам, таймер, сохранение промежуточных ответов |
| **Снимки попыток** | Каждая начатая попытка фиксирует неизменяемый снимок вопросов — последующее обновление банка не искажает архивные результаты |
| **Отчётность и экспорт** | История прохождений, детальный разбор ошибок, клиентская и серверная генерация протоколов в PDF (`pdf-lib`, кириллические шрифты) и Excel (`exceljs`) |
| **Администрирование** | Управление тестами и блоками, пакетный импорт вопросов из Excel с валидацией, автоматические резервные копии банков и откат в один клик, сводная статистика |
| **Telegram-бот «Пульт КТПП»** | Служба на стандартной библиотеке Python + SQLite: выдача сводок и последних результатов по ролевой модели доступа, контроль доступности API и уведомления |
| **PWA и отказоустойчивость** | Установка на устройство, Service Worker для кэширования статики (без кэширования приватных ответов API), резервирование адреса API (fallback URL) |

---

## Архитектура и надёжность данных

```
Next.js 16 (статическая сборка, PWA)
   │  HTTPS: x-visitor-id / x-admin-token, идемпотентные повторы чтения и сохранения ответов
   ▼
Deno 2 API (supabase/functions/portal) ──► PostgreSQL (миграции, снимки попыток, бэкапы банков, rate limit)
   ▲
Python Telegram-бот (bot/bot.py + SQLite)
```

- **Разделение фронтенда и API:** интерфейс собирается в статический пакет (`output: "export"` в `next.config.ts`) и может размещаться на любом статическом хостинге (Vercel, GitHub Pages, Nginx), обращаясь к API на Deno (в облаке Supabase Edge Functions или как отдельный сервис на VDS).
- **Безопасная инициализация доступа:** поддерживается вход по серверному `ADMIN_PASSWORD` либо одноразовому коду первичной настройки `ADMIN_SETUP_TOKEN`. Конкурентные запросы при первом входе защищены на уровне транзакций PostgreSQL, а счётчики ограничения попыток входа обновляются атомарно в БД.
- **Контроль повторов в клиенте:** чтение и идемпотентное сохранение ответов автоматически переключаются на резервный адрес при сетевом сбое, тогда как неидемпотентные мутации (импорт, создание банков, восстановление копий) защищены от слепого дублирования.
- **Атомарный импорт из Excel:** файлы (`.xlsx` до 10 МБ, до 10 000 вопросов и 50 000 вариантов ответа) разбираются на клиенте и проходят повторную строгую валидацию на сервере; перед заменой действующий банк автоматически сохраняется в резервную копию.

---

## Структура проекта

```text
src/
  app/                        маршруты интерфейса (главная, тестирование, вопросы, результаты, документы, админка)
  components/                 компоненты экранов, админ-панели, статистики, UI-кит и PWA-обвязка
  lib/                        API-клиент с fallback-логикой, разбор Excel, генерация PDF/Excel-отчётов
supabase/
  migrations/                 SQL-схема PostgreSQL (банки, попытки, снимки, резервные копии, сессии) и правила работы с ней
  functions/portal/           боевой HTTP API на Deno 2 + Drizzle ORM + интеграционные тесты
    lib/store.ts              публичный вход слоя данных; реализация — в lib/store/ (exams, backups, questions, attempts, …)
bot/
  bot.py                      точка входа Telegram-бота мониторинга и администрирования (Python stdlib + SQLite)
  ktpp_bot/                   модули бота: конфигурация, хранилище, клиент API, интерфейс, логика, самопроверка
tests/                        модульные тесты API-клиента, регрессии бота и сценарии Playwright
.github/workflows/checks.yml  изолированный CI: линт, типизация, Playwright UI и тесты Deno + Postgres 17
```

---

## Локальный запуск

Требуется: Node.js 22+, Python 3.12+ (бот и его тесты); для API и его интеграционных тестов — Deno 2 и PostgreSQL 17 (с `psql`).

### 1. Фронтенд

```bash
npm ci
cp .env.example .env.local    # задайте NEXT_PUBLIC_API_BASE (например, http://127.0.0.1:8787)
npm run dev                   # http://localhost:3000
```

Сборка статического пакета в `out/`:

```bash
npm run build
```

Основные переменные сборки фронтенда:
- `NEXT_PUBLIC_API_BASE` — основной адрес API (например, `http://127.0.0.1:8787` локально или HTTPS-адрес в продакшене).
- `NEXT_PUBLIC_API_FALLBACKS` — список резервных URL через запятую (необязательно).
- `NEXT_PUBLIC_BASE_PATH` — базовый путь при публикации в подпапку (например, на GitHub Pages).

### 2. Сервер API (Deno 2 + PostgreSQL)

Примените SQL-миграции из `supabase/migrations/` к локальной базе PostgreSQL, задайте переменные окружения `DB_URL` и `ADMIN_PASSWORD` (или `ADMIN_SETUP_TOKEN`) и запустите локальный сервер на порту `8787`:

```bash
deno check --node-modules-dir=auto --config supabase/functions/portal/deno.json supabase/functions/portal/index.ts
deno run --node-modules-dir=auto --config supabase/functions/portal/deno.json --allow-env --allow-net supabase/functions/portal/local-server.ts
```

При первом обращении к пустой базе автоматически разворачивается демонстрационный банк (36 учебных вопросов в 6 тематических блоках).

### 3. Telegram-бот

Подробная настройка переменных (`TELEGRAM_TOKEN`, `PORTAL_URL`, `PORTAL_PASSWORD`, `OWNER_CHAT` / `OWNER_CODE`) и ролевой модели доступа описана в [`bot/README.md`](bot/README.md).

---

## Автоматическое тестирование

Проект покрыт несколькими уровнями изолированных проверок, не требующих боевой инфраструктуры:

```bash
# ESLint + Next.js typegen + TypeScript + unit-тесты клиента + 50 самопроверок и регрессий бота
npm run check

# Сквозные браузерные тесты Playwright (адаптивность 320–1440 px, навигация, сбои сети, админка)
npx playwright install --with-deps chromium
npm run build:test
npm run test:ui
```

Для интеграционной проверки API на реальном PostgreSQL используется отдельная тестовая база с обязательным суффиксом `_test` (защита от запуска на рабочей БД встроена в тестовый раннер):

```bash
export DB_URL='postgresql://postgres:postgres@127.0.0.1:5432/ktpp_test'
for migration in supabase/migrations/*.sql; do
  psql "$DB_URL" -v ON_ERROR_STOP=1 -f "$migration" || exit 1
done
ALLOW_TEST_DB_WRITES=yes deno run --node-modules-dir=auto \
  --config supabase/functions/portal/deno.json --allow-env --allow-net=127.0.0.1:5432 \
  supabase/functions/portal/tests/integration.ts
```

В GitHub Actions (`.github/workflows/checks.yml`) все проверки фронтенда, бота, Playwright и связки Deno + PostgreSQL 17 выполняются автоматически на каждый push и pull request.
