# roles.py
from __future__ import annotations
from enum import Enum, auto
from dataclasses import dataclass
from typing import Iterable

class Role(Enum):
    ADMIN = auto()
    USER = auto()

def has_role(actual: Role, allowed: Iterable[Role]) -> bool:
    return any(actual is r for r in allowed)
