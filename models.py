# models.py
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Tuple

from pydantic import BaseModel, Field


class Article(BaseModel):
    id: int
    name: str


class OrderItem(BaseModel):
    article_id: int
    name: str
    qty: int = Field(ge=0)


class Order(BaseModel):
    user_id: int
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None
    order_items: List[OrderItem]
    timestamp: datetime


class GroupConfig(BaseModel):
    # Scope the preorder round to a group via chat_instance or chat_id
    chat_instance: str
    deadline: datetime
    frozen: bool = False  # emergency freeze toggle


@dataclass(frozen=True)
class ScopedUser:
    chat_instance: str
    user_id: int
