"""Tariff versions at runtime (§3 tariff tables, §6 engine, §9 "Supabase down").

* Git-tracked YAML files (``data/tariffs``) are synced into ``tariff_versions``
  as ``draft`` if missing. The DB ``status`` column is authoritative: an admin
  marks a version ``verified`` through the API after the checklist.
* The engine's :class:`TariffBook` is rebuilt from the DB and cached in memory,
  so the public calculator keeps working if the database pauses.
* If the database is unreachable at start-up, the YAML files are used directly.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tariff_engine import (
    CalculationInput,
    CalculationResult,
    RulesInvalid,
    TariffBook,
    TariffVersion,
    calculate,
    load_directory,
    parse_version,
)

from app.core.config import Settings
from app.db.models import TariffSourceRow, TariffVersionRow

log = logging.getLogger("helabill.tariffs")


def _jsonable(rules: dict[str, Any]) -> dict[str, Any]:
    """YAML → JSON-safe dict (dates become ISO strings) for the jsonb column."""
    result: dict[str, Any] = yaml.safe_load(yaml.safe_dump(rules, default_flow_style=False))

    def convert(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: convert(v) for k, v in node.items()}
        if isinstance(node, list):
            return [convert(v) for v in node]
        if isinstance(node, date):
            return node.isoformat()
        return node

    converted: dict[str, Any] = convert(result)
    return converted


def _with_status(rules: dict[str, Any], status: str) -> dict[str, Any]:
    data = copy.deepcopy(rules)
    verification = dict(data.get("verification") or {})
    verification["status"] = status
    data["verification"] = verification
    return data


@dataclass
class TariffState:
    book: TariffBook = field(default_factory=lambda: TariffBook([]))
    raw_rules: dict[str, dict[str, Any]] = field(default_factory=dict)
    loaded_from: str = "none"
    problems: list[str] = field(default_factory=list)


class TariffService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.state = TariffState()

    @property
    def allow_draft(self) -> bool:
        return self.settings.tariff_allow_draft and self.settings.app_env != "production"

    def load_from_files(self) -> None:
        versions, problems = load_directory(self.settings.tariff_dir)
        raw: dict[str, dict[str, Any]] = {}
        for path in sorted(self.settings.tariff_dir.glob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("id"), str):
                raw[data["id"]] = _jsonable(data)
        self.state = TariffState(
            book=TariffBook(versions),
            raw_rules={k: v for k, v in raw.items() if any(x.id == k for x in versions)},
            loaded_from="files",
            problems=[f"{p.path}: {p.code}" for p in problems],
        )
        for problem in self.state.problems:
            log.warning("tariff file skipped: %s", problem)

    async def sync_files_to_db(self, session: AsyncSession) -> list[str]:
        """Insert YAML versions missing from the DB as drafts. Returns inserted IDs."""
        versions, _ = load_directory(self.settings.tariff_dir)
        existing = set((await session.scalars(select(TariffVersionRow.id))).all())
        inserted: list[str] = []
        for path in sorted(self.settings.tariff_dir.glob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            version = next((v for v in versions if v.id == data.get("id")), None)
            if version is None or version.id in existing:
                continue
            await self.insert_draft(session, _jsonable(data), version)
            inserted.append(version.id)
        await session.commit()
        return inserted

    async def insert_draft(
        self, session: AsyncSession, rules: dict[str, Any], version: TariffVersion
    ) -> TariffVersionRow:
        source_data = rules.get("source") or {}
        source = TariffSourceRow(
            publisher="PUCSL" if "pucsl" in str(source_data.get("url", "")).lower() else "Unknown",
            title=str(source_data.get("title", version.id)),
            url=str(source_data.get("url", "")),
            sha256=source_data.get("sha256"),
            retrieved_at=datetime.now(UTC),
        )
        session.add(source)
        await session.flush()
        row = TariffVersionRow(
            id=version.id,
            category=version.category,
            effective_from=version.effective_from,
            effective_to=version.effective_to,
            status="draft",
            source_id=source.id,
            source_pages=version.source.pages or "-",
            rules=rules,
            rules_sha256=version.rules_sha256,
            notes=version.notes or None,
        )
        session.add(row)
        await session.flush()
        return row

    async def load_from_db(self, session: AsyncSession) -> None:
        rows = (await session.scalars(select(TariffVersionRow))).all()
        versions: list[TariffVersion] = []
        raw: dict[str, dict[str, Any]] = {}
        problems: list[str] = []
        for row in rows:
            try:
                versions.append(parse_version(_with_status(row.rules, row.status)))
                raw[row.id] = row.rules
            except RulesInvalid as exc:
                problems.append(f"{row.id}: {exc.code}")
        self.state = TariffState(
            book=TariffBook(versions), raw_rules=raw, loaded_from="database", problems=problems
        )

    def calculate(
        self, category: str, period_start: date, period_end: date, units: Decimal
    ) -> CalculationResult:
        return calculate(
            CalculationInput(category, period_start, period_end, units),
            self.state.book,
            allow_draft=self.allow_draft,
        )

    def counts(self) -> dict[str, int]:
        versions = self.state.book.versions()
        return {
            "verified": sum(1 for v in versions if v.status == "verified"),
            "draft": sum(1 for v in versions if v.status == "draft"),
        }

    def version_summary(self, version: TariffVersion) -> dict[str, Any]:
        return {
            "id": version.id,
            "category": version.category,
            "effective_from": version.effective_from.isoformat(),
            "effective_to": version.effective_to.isoformat() if version.effective_to else None,
            "status": version.status,
            "source": {
                "title": version.source.title,
                "url": version.source.url,
                "pages": version.source.pages,
            },
        }

    def version_detail(self, version: TariffVersion) -> dict[str, Any]:
        detail = self.version_summary(version)
        detail.update(
            base_period_days=version.base_period_days,
            regimes=[
                {
                    "id": r.id,
                    "min_kwh_exclusive": _s(r.min_kwh_exclusive),
                    "max_kwh": _s(r.max_kwh),
                    "blocks": [
                        {
                            "from": str(b.from_kwh),
                            "to": _s(b.to_kwh),
                            "energy_rate": str(b.energy_rate),
                            "fixed_charge": str(b.fixed_charge),
                        }
                        for b in r.blocks
                    ],
                }
                for r in version.regimes
            ],
            levies=[{"id": lv.id, "rate": str(lv.rate), "base": lv.base} for lv in version.levies],
            policies=version.policies.as_dict(),
            policies_verified=sorted(version.policies_verified),
            advisories=list(version.advisories),
            notes=version.notes,
        )
        return detail

    def serialize_result(
        self,
        result: CalculationResult,
        *,
        calc_id: str | None = None,
        created_at: datetime | None = None,
    ) -> dict[str, Any]:
        """The API ``Calculation`` shape (docs/api-contract.md)."""
        data = result.to_dict()
        versions = [self.state.book.get(v) for v in result.tariff_version_ids]
        return {
            "id": calc_id,
            "created_at": created_at.isoformat() if created_at else None,
            "engine_version": result.engine_version,
            "total": data["total"],
            "energy_total": data["energy_total"],
            "fixed_total": data["fixed_total"],
            "levy_total": data["levy_total"],
            "is_estimate": result.is_estimate,
            "warnings": list(result.warnings),
            "line_items": data["line_items"],
            "segments": data["segments"],
            "input": data["input"],
            "policies_used": result.policies_used,
            "tariff_versions": [self.version_summary(v) for v in versions if v is not None],
        }


def _s(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


_service: TariffService | None = None


def get_tariff_service(settings: Settings) -> TariffService:
    global _service
    if _service is None:
        _service = TariffService(settings)
    return _service


def reset_tariff_service() -> None:
    global _service
    _service = None
