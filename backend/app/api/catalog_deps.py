from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession


async def get_catalog_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.mysql_sessions() as session:
        yield session


CatalogSession = Annotated[AsyncSession, Depends(get_catalog_session)]
DatasetVersion = Annotated[str | None, Query(min_length=1, max_length=128)]
