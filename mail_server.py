# mail_server.py
import asyncio

from db import init_db
from minilog import mini_log
from smtp_server import start_smtp
from pop3_server import start_pop3
from utils import load_config


async def main():
    config = load_config()

    mini_log("Log SMTP → log/app.log", level="ALWAYS")
    mini_log("Log POP3 → log/app.log", level="ALWAYS")

    init_db()

    await asyncio.gather(
        start_smtp(host=config['smtp']['host'], port=int(config['smtp']['port'])),
        start_pop3(host=config['pop3']['host'], port=int(config['pop3']['port'])),
    )


if __name__ == "__main__":
    asyncio.run(main())
