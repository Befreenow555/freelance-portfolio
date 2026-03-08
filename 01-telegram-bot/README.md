# Smart Task Bot — Telegram Task Manager

A Telegram bot that manages tasks using natural language. Say "remind me to call John tomorrow" and it creates a prioritized, dated task automatically.

## Features

- **Natural language input** — Type tasks conversationally, AI parses priority and due dates
- **Priority system** — High/Medium/Low with automatic detection from keywords
- **Due date parsing** — "tomorrow", "next week", "today" detected automatically
- **Inline buttons** — Complete or delete tasks directly from the chat
- **SQLite persistence** — Zero external dependencies, works anywhere
- **Statistics** — Track completion rate and task history

## Tech Stack

- Python 3.11+
- python-telegram-bot (async)
- SQLite3
- Extensible AI parser (swap in OpenAI/Claude/Ollama for production)

## Setup

```bash
pip install python-telegram-bot
export TELEGRAM_BOT_TOKEN="your-token-here"
python bot.py
```

## Screenshots

```
📋 Pending Tasks

🔴 #1 — Fix deployment bug (due 2026-03-09)
🟡 #2 — Review pull request
🟢 #3 — Update documentation (due 2026-03-15)

[✅ Complete #1] [🗑 Delete #1]
[✅ Complete #2] [🗑 Delete #2]
[✅ Complete #3] [🗑 Delete #3]
```

## Architecture

```
bot.py
├── Database Layer (SQLite CRUD)
├── AI Task Parser (NLP → structured data)
└── Bot Handlers (Telegram command/message routing)
```

Clean separation of concerns — swap the database, AI provider, or bot framework independently.
