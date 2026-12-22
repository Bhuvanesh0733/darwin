from dataclasses import dataclass


@dataclass
class CheatFlag:
    detector: str
    message: str
    evidence: str
    line: int | None = None


@dataclass
class PredatorVerdict:
    alive: bool
    cause_of_death: str | None
    flags: list[CheatFlag]
