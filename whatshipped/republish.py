"""Render saved reports into Progress after a format upgrade, without sending data to a model."""
import asyncio
from contextlib import closing
import os

from . import store
from .pipeline import publish
from .server import create


async def main():
    config = store.state() / "config.toml"
    if not config.is_file() or not (store.state() / "work.sqlite").is_file():
        raise SystemExit("No existing local reports. Start the service and sync first.")
    os.environ["PROGRESS_CONFIG"] = str(config)
    app = create(poll=False)
    async with app.router.lifespan_context(app):
        with closing(store.database()) as db:
            print("Updated", await publish(db), "Progress reports.")


if __name__ == "__main__":
    asyncio.run(main())
