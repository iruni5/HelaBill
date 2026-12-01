"""Create a DEMO account filled with SYNTHETIC bills (local development only).

PowerShell, from application\\HelaBill\\backend:
    uv run python ..\\tools\\seed_demo.py

Demo sign-in (development test credential, local auth mode only, never production):
    email:    demo@example.com
    password: demo-password-2026

All bills are stored with source = 'synthetic' and shown with a "Demo data" badge. Monthly
consumption is drawn around the CEB published domestic average (~75 kWh/month, CEB Sales and
Generation Data Book 2021) because the RECON-SL dataset has not been imported yet. These are NOT
real household readings.
"""

from __future__ import annotations

import asyncio
import random
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).parent / "synth_bills"))

from sqlalchemy import select  # noqa: E402

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password-2026"  # noqa: S105 - documented dev-only test credential


async def main() -> None:
    from app.api.v1.auth_me import _hash_password
    from app.core.config import get_settings
    from app.db import repositories as repo
    from app.db.models import AuthUser, Bill
    from app.db.session import init_engine, sessionmaker
    from app.main import load_tariffs
    from app.services import bills as bill_service
    from app.services.tariffs import get_tariff_service

    settings = get_settings()
    if settings.auth_mode != "local" or settings.app_env == "production":
        raise SystemExit("seed_demo only runs with AUTH_MODE=local outside production")
    init_engine(settings)
    await load_tariffs(settings)
    tariffs = get_tariff_service(settings)
    rng = random.Random(75)

    async with sessionmaker()() as session:
        user = await session.scalar(select(AuthUser).where(AuthUser.email == DEMO_EMAIL))
        if user is None:
            import uuid

            user = AuthUser(id=uuid.uuid4(), email=DEMO_EMAIL,
                            encrypted_password=_hash_password(DEMO_PASSWORD), raw_app_meta_data={})
            session.add(user)
            await session.flush()
        profile = await repo.get_profile(session, user.id)
        profile.display_name = "Demo household"
        premises = await repo.ensure_premises(session, user.id, None)
        existing = await session.scalar(select(Bill.id).where(Bill.user_id == user.id).limit(1))
        if existing:
            print("demo account already has bills; nothing to do")
            return

        end = date(2026, 11, 11)
        periods = []
        for _ in range(8):
            days = rng.randint(28, 33)
            periods.append((end - timedelta(days=days), end))
            end -= timedelta(days=days)
        reading = 23_000
        base = Decimal(75)
        for index, (start, finish) in enumerate(reversed(periods)):
            seasonal = Decimal(rng.randint(-15, 25))
            units = int(base + seasonal + (Decimal(60) if index == 6 else 0))  # one unusual month
            data = bill_service.BillInput(
                period_start=start, period_end=finish, prev_reading=reading,
                curr_reading=reading + units, due_date=finish + timedelta(days=14),
            )
            reading += units
            _, calc, _ = await bill_service.create_bill(
                session, tariffs, user.id, premises, data, source="synthetic"
            )
            print(f"{start} to {finish}: {units} kWh, HelaBill total Rs {calc.total}")
        await session.commit()
    print(f"demo account ready: {DEMO_EMAIL} (password in tools/seed_demo.py)")


if __name__ == "__main__":
    asyncio.run(main())
