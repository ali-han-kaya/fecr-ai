"""Kanonik invariant listesinin calistirilabilir kanitlari.

README "11 Invariant" tablosundaki her satir bu dosyadaki tek bir testle
eslesir. Testler DB gerektirmez; router/servisler mock DB ile dogrudan
cagrilir.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import Delete

from app.config import FRESHNESS_DAYS, IDEMPOTENCY_TTL_HOURS
from app.models.enums import CheckStatus, CheckType, Decision, NeedStatus
from app.models.verification import HumanReview
from app.schemas.need import ImpactEventCreate, NeedCreate, ReviewCreate
from app.schemas.organization import OrganizationCreate, OrganizationPartnerUpdate
from app.services.state_machine import (
    VALID_TRANSITIONS,
    can_transition,
    is_fresh,
    is_verified_writable,
)
from app.services.verification import all_checks_passed, ensure_checks_exist
from app.utils.idempotency import get_cached_response, is_valid_key, store_response
from app.utils.pii import contains_pii
from app.utils.source import compute_content_hash, create_snapshot


def test_invariant_01_pii_minimization():
    for value in (
        "ahmet@example.com",
        "+491761234567",
        "Herr Ahmet Yilmaz",
        "Ahmet Yilmaz",
    ):
        detected, pattern = contains_pii(value)
        assert detected is True
        assert pattern is not None

    assert contains_pii("BER-2024-001") == (False, None)
    assert contains_pii("REQ-abc-123") == (False, None)

    with pytest.raises(ValidationError):
        NeedCreate(
            organization_id=uuid4(),
            title="Test need",
            description="A valid description",
            source_url="https://example.org/need/1",
            requester_ref="ahmet@example.com",
        )


@pytest.mark.asyncio
async def test_invariant_02_provenance():
    assert compute_content_hash("abc") == sha256(b"abc").hexdigest()
    assert compute_content_hash("abc") == compute_content_hash("abc")

    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    with patch(
        "app.utils.source._auto_fetch",
        new=AsyncMock(return_value=("", "HTTP 404")),
    ):
        snapshot = await create_snapshot(db, "https://example.org/missing")

    assert snapshot.fetch_status == "auto_failed"
    assert snapshot.content_hash == compute_content_hash("https://example.org/missing")
    assert snapshot.raw_content is None
    assert snapshot.fetch_error == "HTTP 404"

    with patch(
        "app.utils.source._auto_fetch",
        new=AsyncMock(return_value=("fetched body", "")),
    ):
        fetched = await create_snapshot(db, "https://example.org/live")
    assert fetched.fetch_status == "auto_fetched"
    assert fetched.raw_content == "fetched body"
    assert fetched.content_hash == compute_content_hash("fetched body")

    manual = await create_snapshot(db, "https://example.org/manual", "manual body")
    assert manual.fetch_status == "manual"
    assert manual.raw_content == "manual body"
    assert manual.content_hash == compute_content_hash("manual body")


def test_invariant_03_state_machine():
    assert VALID_TRANSITIONS == {
        NeedStatus.SUBMITTED: [NeedStatus.IN_REVIEW, NeedStatus.EXPIRED],
        NeedStatus.IN_REVIEW: [NeedStatus.VERIFIED, NeedStatus.REJECTED],
        NeedStatus.VERIFIED: [NeedStatus.ARCHIVED, NeedStatus.EXPIRED],
        NeedStatus.REJECTED: [],
        NeedStatus.EXPIRED: [],
        NeedStatus.ARCHIVED: [],
    }
    assert can_transition(NeedStatus.IN_REVIEW, NeedStatus.VERIFIED) is True
    assert can_transition(NeedStatus.SUBMITTED, NeedStatus.VERIFIED) is False
    assert is_verified_writable() is False


def _db_returning(checks):
    db = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = checks
    db.execute = AsyncMock(return_value=result)
    return db


@pytest.mark.asyncio
async def test_invariant_04_verification_integrity():
    empty = MagicMock()
    empty.scalars.return_value.all.return_value = []
    after = MagicMock()
    after.scalars.return_value.all.return_value = [MagicMock() for _ in range(5)]
    create_db = AsyncMock()
    create_db.add = MagicMock()
    create_db.flush = AsyncMock()
    create_db.execute = AsyncMock(side_effect=[empty, after])
    await ensure_checks_exist(create_db, uuid4())
    added = [call.args[0] for call in create_db.add.call_args_list]
    assert {check.check_type for check in added} == set(CheckType)
    assert all(check.status is CheckStatus.pending for check in added)

    passed = [MagicMock(status=CheckStatus.passed) for _ in range(5)]
    assert await all_checks_passed(_db_returning(passed), uuid4()) is True

    four = passed[:4]
    assert await all_checks_passed(_db_returning(four), uuid4()) is False

    mixed = passed[:4] + [MagicMock(status=CheckStatus.pending)]
    assert await all_checks_passed(_db_returning(mixed), uuid4()) is False


@pytest.mark.asyncio
async def test_invariant_05_freshness():
    now = datetime(2026, 8, 30, 12, 0, tzinfo=timezone.utc)
    assert is_fresh(now - timedelta(days=FRESHNESS_DAYS), now) is True
    assert is_fresh(now - timedelta(days=FRESHNESS_DAYS, seconds=1), now) is False

    from app.routers.reviews import review_need

    reviewer, need, db = _review_fixture([])
    need.status = NeedStatus.SUBMITTED
    need.created_at = datetime.now(timezone.utc) - timedelta(days=FRESHNESS_DAYS + 1)
    audit = AsyncMock()
    with patch("app.routers.reviews.check_rate_limit", return_value=(True, 0)), patch(
        "app.routers.reviews.log_audit", new=audit
    ):
        with pytest.raises(HTTPException) as expired:
            await review_need(
                need.id,
                ReviewCreate(decision="approved", comment="Kontrol tamam"),
                MagicMock(),
                db=db,
                reviewer=reviewer,
            )
    assert expired.value.status_code == 409
    assert expired.value.detail["error_code"] == "NEED_EXPIRED"
    assert need.status is NeedStatus.EXPIRED
    assert db.commit.await_count == 1
    audit.assert_awaited_once()
    assert audit.await_args.args[3] == "expired"
    assert audit.await_args.args[5]["reason"] == f"freshness > {FRESHNESS_DAYS} days"


@pytest.mark.asyncio
async def test_freshness_override_drives_audit_and_error(monkeypatch):
    from app.routers import reviews as reviews_router
    from app.services import state_machine as state_machine_module

    monkeypatch.setattr(reviews_router, "FRESHNESS_DAYS", 2)
    monkeypatch.setattr(state_machine_module, "FRESHNESS_DAYS", 2)

    reviewer, need, db = _review_fixture([])
    need.status = NeedStatus.SUBMITTED
    need.created_at = datetime.now(timezone.utc) - timedelta(days=3)
    audit = AsyncMock()
    with patch("app.routers.reviews.check_rate_limit", return_value=(True, 0)), patch(
        "app.routers.reviews.log_audit", new=audit
    ):
        with pytest.raises(HTTPException) as expired:
            await reviews_router.review_need(
                need.id,
                ReviewCreate(decision="approved", comment="Kontrol tamam"),
                MagicMock(),
                db=db,
                reviewer=reviewer,
            )
    assert expired.value.status_code == 409
    assert audit.await_args.args[5]["reason"] == "freshness > 2 days"
    assert "2 days" in expired.value.detail["message"]


def _review_fixture(checks):
    reviewer = MagicMock()
    reviewer.id = uuid4()
    need = MagicMock()
    need.id = uuid4()
    need.status = NeedStatus.IN_REVIEW
    need.created_at = datetime.now(timezone.utc)
    db = AsyncMock()
    db.get = AsyncMock(return_value=need)
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = checks
    db.execute = AsyncMock(return_value=result)
    return reviewer, need, db


@pytest.mark.asyncio
async def test_invariant_06_human_gate():
    from app.routers.reviews import review_need

    passed = [MagicMock(status=CheckStatus.passed) for _ in range(5)]
    with patch("app.routers.reviews.check_rate_limit", return_value=(True, 0)), patch(
        "app.routers.reviews.log_audit", new=AsyncMock()
    ):
        reviewer, need, db = _review_fixture(passed)
        result = await review_need(
            need.id,
            ReviewCreate(decision="approved", comment="Kontrol tamam"),
            MagicMock(),
            db=db,
            reviewer=reviewer,
        )
        assert result is need
        assert need.status is NeedStatus.VERIFIED
        added = db.add.call_args.args[0]
        assert isinstance(added, HumanReview)
        assert added.decision == Decision.approved
        assert added.reviewer_id == reviewer.id

        reviewer2, need2, db2 = _review_fixture(passed[:4])
        with pytest.raises(HTTPException) as checks_not_passed:
            await review_need(
                need2.id,
                ReviewCreate(decision="approved", comment="Kontrol tamam"),
                MagicMock(),
                db=db2,
                reviewer=reviewer2,
            )
        assert checks_not_passed.value.status_code == 400
        assert checks_not_passed.value.detail["error_code"] == "CHECKS_NOT_PASSED"
        assert need2.status is NeedStatus.IN_REVIEW

        reviewer3, need3, db3 = _review_fixture(passed)
        modified = await review_need(
            need3.id,
            ReviewCreate(decision="modified", comment="Degisiklik istendi"),
            MagicMock(),
            db=db3,
            reviewer=reviewer3,
        )
        assert modified is need3
        assert need3.status is NeedStatus.IN_REVIEW
        assert db3.add.call_args.args[0].decision == Decision.modified


def test_invariant_07_source_url_required():
    base = {
        "organization_id": uuid4(),
        "title": "Test need",
        "description": "A valid description",
        "requester_ref": "REQ-123",
    }
    with pytest.raises(ValidationError):
        NeedCreate(**base)

    need = NeedCreate(**base, source_url="https://example.org/need/1")
    assert str(need.source_url) == "https://example.org/need/1"


@pytest.mark.asyncio
async def test_invariant_08_idempotency():
    assert is_valid_key("a" * 16) is True
    assert is_valid_key("a" * 255) is True
    assert is_valid_key("a" * 15) is False
    assert is_valid_key("a" * 256) is False
    assert is_valid_key("invalid key with spaces!!") is False

    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    await store_response(db, "a" * 16, "POST /api/v1/needs", {"id": "x"}, 201)
    after = datetime.now(timezone.utc)
    record = db.add.call_args.args[0]
    ttl = timedelta(hours=IDEMPOTENCY_TTL_HOURS)
    assert ttl - timedelta(minutes=1) < record.expires_at - after <= ttl

    cached = MagicMock()
    cached.response_json = {"id": "x"}
    cached.status_code = 201
    result = MagicMock()
    result.scalars.return_value.first.return_value = cached
    db.execute = AsyncMock(side_effect=[MagicMock(), result])
    assert await get_cached_response(db, "a" * 16, "POST /api/v1/needs") == (
        {"id": "x"},
        201,
    )
    cleanup = db.execute.await_args_list[0].args[0]
    assert isinstance(cleanup, Delete)
    assert "expires_at" in str(cleanup)


@pytest.mark.asyncio
async def test_invariant_09_demo_isolation():
    import inspect

    from app.routers.public import public_needs

    parameter = inspect.signature(public_needs).parameters["include_demo"]
    assert getattr(parameter.default, "default", None) is False

    db = AsyncMock()
    result = MagicMock()
    result.all.return_value = []
    db.execute = AsyncMock(return_value=result)
    await public_needs(include_demo=False, limit=20, cursor=None, db=db)
    statement = db.execute.await_args.args[0]
    assert "needs.is_demo IS false" in str(statement)


@pytest.mark.asyncio
async def test_invariant_10_impact_evidence():
    from app.routers.impact import create_impact_event

    payload = ImpactEventCreate(
        need_id=uuid4(),
        action_type="donation_confirmed",
        source_verification_id=uuid4(),
    )
    need = MagicMock()
    need.id = payload.need_id
    need.status = NeedStatus.SUBMITTED
    review = MagicMock()
    review.need_id = uuid4()

    async def get(model, ident):
        if model.__name__ == "Need":
            return need
        if model.__name__ == "HumanReview":
            return review
        return None

    db = AsyncMock()
    db.get = AsyncMock(side_effect=get)
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    audit = AsyncMock()
    with patch("app.routers.impact.check_rate_limit", return_value=(True, 0)), patch(
        "app.routers.impact.log_audit", new=audit
    ):
        with pytest.raises(HTTPException) as unverified:
            await create_impact_event(payload, MagicMock(), db=db)
        assert unverified.value.status_code == 400
        assert unverified.value.detail["error_code"] == "NEED_NOT_VERIFIED"

        need.status = NeedStatus.VERIFIED
        with pytest.raises(HTTPException) as foreign_review:
            await create_impact_event(payload, MagicMock(), db=db)
        assert foreign_review.value.status_code == 400
        assert foreign_review.value.detail["error_code"] == "SOURCE_VERIFICATION_ID_INVALID"

        review.need_id = payload.need_id
        event = await create_impact_event(payload, MagicMock(), db=db)

    assert event.need_id == payload.need_id
    assert event.source_verification_id == payload.source_verification_id
    assert event.action_type == "donation_confirmed"
    assert db.add.called
    audit.assert_awaited_once()


@pytest.mark.asyncio
async def test_invariant_11_partner_guard():
    from app.routers.organizations import (
        create_organization,
        update_partner_status,
    )

    assert "is_partner" not in OrganizationCreate.model_fields
    ignored = OrganizationCreate(
        name="Test Org", source_url="https://example.org", is_partner=True
    )
    assert not hasattr(ignored, "is_partner")

    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    snapshot = MagicMock()
    snapshot.id = uuid4()
    with patch(
        "app.routers.organizations.create_snapshot",
        new=AsyncMock(return_value=snapshot),
    ), patch("app.routers.organizations.log_audit", new=AsyncMock()):
        org = await create_organization(ignored, db=db)
    assert org.is_partner is False

    org_result = MagicMock()
    org_result.scalars.return_value.first.return_value = org
    db.execute = AsyncMock(return_value=org_result)
    with pytest.raises(HTTPException) as missing_doc:
        await update_partner_status(
            org_id=uuid4(),
            payload=OrganizationPartnerUpdate(is_partner=True),
            db=db,
            admin_key="test-admin",
        )
    assert missing_doc.value.status_code == 422
    assert missing_doc.value.detail["error_code"] == "PARTNERSHIP_DOC_REQUIRED"


def test_readme_and_spec_invariant_names_match():
    import pathlib
    import re

    root = pathlib.Path(__file__).resolve().parents[1]

    def rows(path):
        result = []
        for line in (root / path).read_text().splitlines():
            match = re.match(r"\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|", line)
            if match:
                result.append((int(match.group(1)), match.group(2).strip()))
        return result

    readme = rows("README.md")
    spec = rows("FECR-MISKIN_v0.1_IMPLEMENTATION_SPEC.md")
    assert [number for number, _ in readme] == list(range(1, 12))
    assert [number for number, _ in spec] == list(range(1, 12))
    assert [name for _, name in readme] == [name for _, name in spec]
