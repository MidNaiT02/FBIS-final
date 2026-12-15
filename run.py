import asyncio
import sys

import uvicorn
from app import app  # импортируем ваше приложение

if __name__ == "__main__":
    # WindowsSelectorEventLoopPolicy is only available on Windows.
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    uvicorn.run(app, host="127.0.0.1", port=8000)