"""
Strict checks on the files MixBuddy reads (Pydantic v2, lab-only
dependency). A NaN, an empty or inverted range, or an out-of-bounds EQ
gain fails the build here instead of reaching FL Studio.
"""
from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class Pct(BaseModel):
    model_config = ConfigDict(extra="forbid")
    n: int
    p10: float
    p25: float
    p50: float
    p75: float
    p90: float

    @model_validator(mode="after")
    def ordered(self):
        v = [self.p10, self.p25, self.p50, self.p75, self.p90]
        if any(not math.isfinite(x) for x in v):
            raise ValueError("non-finite percentile")
        if any(b < a - 1e-9 for a, b in zip(v, v[1:])):
            raise ValueError(f"percentiles out of order: {v}")
        if self.n < 1:
            raise ValueError("n < 1")
        return self


class Group(BaseModel):
    n_songs: int
    metrics: dict[str, Pct]

    @field_validator("metrics")
    @classmethod
    def sane(cls, m):
        for k, p in m.items():
            if "band_share_db" in k and p.p50 > 0.5:  # a share can't exceed the whole
                raise ValueError(f"{k}: band share {p.p50} dB is impossible")
            if k.endswith("correlation") and not (-1.01 <= p.p50 <= 1.01):
                raise ValueError(f"{k}: correlation {p.p50}")
        return m


class Targets(BaseModel):
    model_config = ConfigDict(extra="allow")
    format: str
    generator: str
    groups: dict[str, Group]

    @field_validator("format")
    @classmethod
    def fmt(cls, v):
        if not v.startswith("mixbuddy-targets/"):
            raise ValueError("unknown format")
        return v


def _finite(x, path="conditional"):
    if isinstance(x, dict):
        for k, v in x.items():
            _finite(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            _finite(v, f"{path}[{i}]")
    elif isinstance(x, float) and not math.isfinite(x):
        raise ValueError(f"non-finite value at {path}")


def validate_targets(t: dict) -> None:
    Targets.model_validate(t)
    _finite(t.get("conditional", {}))


class ChainBand(BaseModel):
    model_config = ConfigDict(extra="allow")
    chain_median_db: float | None = None
    raw_median_db: float
    finished_median_db: float

    @model_validator(mode="after")
    def bounds(self):
        if self.chain_median_db is not None and not (-40 <= self.chain_median_db <= 30):
            raise ValueError(f"chain change {self.chain_median_db} dB is out of bounds")
        return self


def validate_vocal_chain(d: dict) -> None:
    if d.get("n_songs", 0) < 1:
        raise ValueError("vocal_chain.json has no songs")
    for b, v in d["summary"].items():
        if b != "crest":
            ChainBand.model_validate(v)
    _finite(d, "vocal_chain")
