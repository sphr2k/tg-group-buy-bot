# repo.py
from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterable, List, Optional, Tuple

from models import Article, Order, OrderItem, GroupConfig, ScopedUser


class Repo:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._init_schema()

    @contextmanager
    def _conn(self):
        con = sqlite3.connect(self._db_path)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def _init_schema(self) -> None:
        with self._conn() as con:
            con.executescript(
                """
                PRAGMA foreign_keys=ON;

                CREATE TABLE IF NOT EXISTS group_config (
                    chat_instance TEXT PRIMARY KEY,
                    deadline TEXT NOT NULL,
                    frozen INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS article (
                    chat_instance TEXT NOT NULL,
                    id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    PRIMARY KEY (chat_instance, id)
                );

                CREATE TABLE IF NOT EXISTS "order" (
                    chat_instance TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    first_name TEXT NOT NULL,
                    last_name TEXT,
                    username TEXT,
                    timestamp TEXT NOT NULL,
                    PRIMARY KEY (chat_instance, user_id)
                );

                CREATE TABLE IF NOT EXISTS order_item (
                    chat_instance TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    article_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    qty INTEGER NOT NULL CHECK (qty >= 0),
                    PRIMARY KEY (chat_instance, user_id, article_id),
                    FOREIGN KEY (chat_instance, user_id) REFERENCES "order"(chat_instance, user_id) ON DELETE CASCADE
                );
                """
            )

    # Group config
    def get_group_config(self, chat_instance: str) -> Optional[GroupConfig]:
        with self._conn() as con:
            row = con.execute(
                "SELECT chat_instance, deadline, frozen FROM group_config WHERE chat_instance=?",
                (chat_instance,),
            ).fetchone()
            if not row:
                return None
            return GroupConfig(
                chat_instance=row["chat_instance"],
                deadline=datetime.fromisoformat(row["deadline"]),
                frozen=bool(row["frozen"]),
            )

    def upsert_group_config(self, cfg: GroupConfig) -> None:
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO group_config (chat_instance, deadline, frozen)
                VALUES (?, ?, ?)
                ON CONFLICT(chat_instance) DO UPDATE SET deadline=excluded.deadline, frozen=excluded.frozen
                """,
                (cfg.chat_instance, cfg.deadline.isoformat(), int(cfg.frozen)),
            )

    # Articles
    def list_articles(self, chat_instance: str) -> List[Article]:
        with self._conn() as con:
            rows = con.execute(
                "SELECT id, name FROM article WHERE chat_instance=? ORDER BY id",
                (chat_instance,),
            ).fetchall()
            return [Article(id=r["id"], name=r["name"]) for r in rows]

    def set_articles(self, chat_instance: str, articles: List[Article]) -> None:
        with self._conn() as con:
            con.execute("DELETE FROM article WHERE chat_instance=?", (chat_instance,))
            con.executemany(
                "INSERT INTO article (chat_instance, id, name) VALUES (?, ?, ?)",
                [(chat_instance, a.id, a.name) for a in articles],
            )

    # Orders
    def get_order(self, scoped: ScopedUser) -> Optional[Order]:
        with self._conn() as con:
            o = con.execute(
                """
                SELECT user_id, first_name, last_name, username, timestamp
                FROM "order"
                WHERE chat_instance=? AND user_id=?
                """,
                (scoped.chat_instance, scoped.user_id),
            ).fetchone()
            if not o:
                return None
            items = con.execute(
                """
                SELECT article_id, name, qty
                FROM order_item
                WHERE chat_instance=? AND user_id=?
                ORDER BY article_id
                """,
                (scoped.chat_instance, scoped.user_id),
            ).fetchall()
            return Order(
                user_id=o["user_id"],
                first_name=o["first_name"],
                last_name=o["last_name"],
                username=o["username"],
                timestamp=datetime.fromisoformat(o["timestamp"]),
                order_items=[OrderItem(article_id=r["article_id"], name=r["name"], qty=r["qty"]) for r in items],
            )

    def upsert_order(self, scoped: ScopedUser, order: Order) -> None:
        with self._conn() as con:
            con.execute(
                """
                INSERT INTO "order"(chat_instance, user_id, first_name, last_name, username, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(chat_instance, user_id)
                DO UPDATE SET first_name=excluded.first_name, last_name=excluded.last_name,
                              username=excluded.username, timestamp=excluded.timestamp
                """,
                (
                    scoped.chat_instance,
                    order.user_id,
                    order.first_name,
                    order.last_name,
                    order.username,
                    order.timestamp.isoformat(),
                ),
            )
            con.execute(
                "DELETE FROM order_item WHERE chat_instance=? AND user_id=?",
                (scoped.chat_instance, scoped.user_id),
            )
            con.executemany(
                """
                INSERT INTO order_item (chat_instance, user_id, article_id, name, qty)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (scoped.chat_instance, scoped.user_id, it.article_id, it.name, it.qty)
                    for it in order.order_items
                ],
            )

    def delete_order(self, scoped: ScopedUser) -> None:
        with self._conn() as con:
            con.execute(
                "DELETE FROM order_item WHERE chat_instance=? AND user_id=?",
                (scoped.chat_instance, scoped.user_id),
            )
            con.execute(
                'DELETE FROM "order" WHERE chat_instance=? AND user_id=?',
                (scoped.chat_instance, scoped.user_id),
            )

    def list_orders(self, chat_instance: str) -> List[Order]:
        with self._conn() as con:
            rows = con.execute(
                """
                SELECT o.chat_instance, o.user_id, o.first_name, o.last_name, o.username, o.timestamp
                FROM "order" o
                WHERE o.chat_instance=?
                ORDER BY o.timestamp DESC
                """,
                (chat_instance,),
            ).fetchall()
            orders: List[Order] = []
            for r in rows:
                items = con.execute(
                    """
                    SELECT article_id, name, qty
                    FROM order_item
                    WHERE chat_instance=? AND user_id=?
                    ORDER BY article_id
                    """,
                    (chat_instance, r["user_id"]),
                ).fetchall()
                orders.append(
                    Order(
                        user_id=r["user_id"],
                        first_name=r["first_name"],
                        last_name=r["last_name"],
                        username=r["username"],
                        timestamp=datetime.fromisoformat(r["timestamp"]),
                        order_items=[OrderItem(article_id=i["article_id"], name=i["name"], qty=i["qty"]) for i in items],
                    )
                )
            return orders
