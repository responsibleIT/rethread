"""The topic library."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.tables import Topic
from app.schemas.api import TopicIn


class TopicRepository:
    def __init__(self, sessionmaker: async_sessionmaker):
        self._sessionmaker = sessionmaker

    async def list(self) -> list[Topic]:
        async with self._sessionmaker() as db:
            return list((await db.scalars(select(Topic).order_by(Topic.title))).all())

    async def get(self, topic_id: int) -> Topic | None:
        async with self._sessionmaker() as db:
            return await db.get(Topic, topic_id)

    async def create(self, data: TopicIn) -> Topic:
        async with self._sessionmaker() as db, db.begin():
            topic = Topic(**data.model_dump())
            db.add(topic)
        return topic

    async def update(self, topic_id: int, data: TopicIn) -> Topic | None:
        async with self._sessionmaker() as db, db.begin():
            topic = await db.get(Topic, topic_id)
            if topic is None:
                return None
            for key, value in data.model_dump().items():
                setattr(topic, key, value)
        return topic

    async def delete(self, topic_id: int) -> bool:
        async with self._sessionmaker() as db, db.begin():
            topic = await db.get(Topic, topic_id)
            if topic is None:
                return False
            await db.delete(topic)
        return True
