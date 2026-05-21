# Telegram Autoresponder Bot

Бот-автоответчик для Telegram Business. Автоматически отвечает клиентам от имени владельца аккаунта, пока вы заняты.

## Требования

- Docker + Docker Compose
- Telegram Premium с активным **Telegram Business**
- Бот, созданный через [@BotFather](https://t.me/BotFather)

## Быстрый старт

**1. Клонируй репозиторий**
```bash
git clone <repo-url>
cd autoresponder-bot
```

**2. Настрой переменные окружения**
```bash
cp .env.example .env
```
Открой `.env` и вставь токен бота:
```
BOT_TOKEN=токен_от_BotFather
COOLDOWN_HOURS=8
```

**3. Создай файл состояния**
```bash
echo '{}' > state.json
```

**4. Запусти**
```bash
docker compose up -d
```

**5. Подключи бота в Telegram**

Настройки Telegram → Telegram Business → Чат-боты → выбери своего бота → включи разрешение **отвечать на сообщения**.

## Управление

```bash
# Логи
docker compose logs -f

# Остановить
docker compose down

# Применить изменения в .env (например, поменял COOLDOWN_HOURS)
docker compose up -d

# Применить изменения в bot.py
docker compose up -d --build
```

## Настройки

| Переменная | По умолчанию | Описание |
|---|---|---|
| `BOT_TOKEN` | — | Токен бота от @BotFather |
| `COOLDOWN_HOURS` | `8` | Пауза между ответами одному чату (часов). `0` = без ограничений |

## Как работает

- Бот получает сообщения клиентов через [Telegram Business API](https://core.telegram.org/bots/api#businessconnection)
- Отвечает от имени владельца аккаунта
- 7 шаблонов ответа ротируются по кругу — клиент не получит одинаковое сообщение дважды подряд
- Кулдаун не даёт спамить одному чату
