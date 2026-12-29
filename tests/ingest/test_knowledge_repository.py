"""Knowledge repository tests (Postgres)."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, make_url, text

from pkg.config import DatabaseSettings
from pkg.db import create_db_engine, create_session_factory
from pkg.models.knowledge import CatalogueItemRow, CatalogueItemType
from pkg.db import ChunkWrite, KnowledgeRepository
from services.migration.main import main


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    server_url = os.environ.get("TEST_DATABASE_URL")
    if not server_url:
        pytest.skip("TEST_DATABASE_URL is not set")
    admin_url = make_url(server_url).set(drivername="postgresql+psycopg")
    name = f"test_{uuid.uuid4().hex}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = admin_url.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", url)
    test_engine = create_db_engine(DatabaseSettings(), application_name="tests")
    assert main(["upgrade"]) == 0
    try:
        yield test_engine
    finally:
        test_engine.dispose()
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


def _insert_business(connection, name: str = "Shop") -> uuid.UUID:
    business_id = uuid.uuid4()
    connection.execute(
        text("INSERT INTO business (id, name) VALUES (:id, :name)"),
        {"id": business_id, "name": name},
    )
    return business_id


def _insert_draft_item(
    connection,
    business_id: uuid.UUID,
    *,
    title: str = "products.csv",
) -> uuid.UUID:
    item_id = uuid.uuid4()
    lineage_id = uuid.uuid4()
    connection.execute(
        text(
            """
            INSERT INTO knowledge_item (
                id, business_id, lineage_id, kind, title, language_tag, status,
                extraction_status, created_by, updated_by
            ) VALUES (
                :id, :business_id, :lineage_id, 'catalogue', :title, 'en', 'draft',
                'pending', 'u1', 'u1'
            )
            """
        ),
        {
            "id": item_id,
            "business_id": business_id,
            "lineage_id": lineage_id,
            "title": title,
        },
    )
    return item_id


def _sample_row(external_id: str = "ABH-001") -> CatalogueItemRow:
    return CatalogueItemRow(
        external_item_id=external_id,
        item_type=CatalogueItemType.PRODUCT,
        name="Serum",
        category="Skincare",
        price_or_fee="799",
        description="Brightening serum",
    )


def test_catalogue_insert_list_and_pagination(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        repo.insert_catalogue_items(
            business_id,
            item_id,
            [_sample_row("ABH-001"), _sample_row("ABH-002")],
        )

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        page, total = repo.list_catalogue_items(business_id, item_id, limit=1, offset=0)
        assert total == 2
        assert len(page) == 1
        assert page[0].external_item_id == "ABH-001"

        page2, total2 = repo.list_catalogue_items(
            business_id, item_id, limit=10, offset=1
        )
        assert total2 == 2
        assert len(page2) == 1
        assert page2[0].external_item_id == "ABH-002"


def test_catalogue_list_scoped_by_business(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_a = _insert_business(connection, "A")
        business_b = _insert_business(connection, "B")
        item_a = _insert_draft_item(connection, business_a)
        item_b = _insert_draft_item(connection, business_b)

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        repo.insert_catalogue_items(business_a, item_a, [_sample_row()])
        repo.insert_catalogue_items(business_b, item_b, [_sample_row("B-001")])

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        items, total = repo.list_catalogue_items(business_b, item_a, limit=10, offset=0)
        assert total == 0
        assert items == []


def test_catalogue_insert_upserts_same_external_item_id_without_duplicating(
    engine: Engine,
) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    first = _sample_row("ABH-001")
    updated = CatalogueItemRow(
        external_item_id="ABH-001",
        item_type=CatalogueItemType.PRODUCT,
        name="Serum v2",
        category="Skincare",
        price_or_fee="899",
        description="Revised description",
    )
    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        ids_first = repo.insert_catalogue_items(business_id, item_id, [first])
        ids_second = repo.insert_catalogue_items(business_id, item_id, [updated])

    assert ids_first[0] == ids_second[0]
    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        items, total = repo.list_catalogue_items(business_id, item_id, limit=10, offset=0)
    assert total == 1
    assert items[0].name == "Serum v2"
    assert items[0].price_or_fee == "899"


def test_replace_catalogue_rows_for_upload(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        repo.insert_catalogue_items(business_id, item_id, [_sample_row()])
        deleted = repo.delete_catalogue_items_for_upload(business_id, item_id)
        assert deleted == 1
        repo.insert_catalogue_items(
            business_id, item_id, [_sample_row("ABH-099")]
        )

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        items, total = repo.list_catalogue_items(business_id, item_id, limit=10, offset=0)
        assert total == 1
        assert items[0].external_item_id == "ABH-099"


def test_knowledge_events_are_append_only(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        first = repo.append_event(
            business_id, item_id, "uploaded", "actor-1", {"filename": "x.csv"}
        )
        second = repo.append_event(
            business_id,
            item_id,
            "parse_ok",
            "actor-1",
            {"rows_ok": 3},
        )

    with engine.connect() as connection:
        count = connection.scalar(
            text(
                "SELECT count(*) FROM knowledge_event "
                "WHERE business_id = :b AND knowledge_item_id = :i"
            ),
            {"b": business_id, "i": item_id},
        )
        types = connection.scalars(
            text(
                "SELECT event_type FROM knowledge_event "
                "WHERE business_id = :b AND knowledge_item_id = :i ORDER BY id"
            ),
            {"b": business_id, "i": item_id},
        ).all()
    assert count == 2
    assert types == ["uploaded", "parse_ok"]
    assert second > first


def test_chunks_insert_delete_and_fts(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        catalogue_ids = repo.insert_catalogue_items(
            business_id, item_id, [_sample_row()]
        )
        catalogue_id = catalogue_ids[0]
        repo.insert_chunks(
            business_id,
            item_id,
            "en",
            [
                ChunkWrite(
                    chunk_index=0,
                    chunk_text="Brightening serum for daily use",
                    catalogue_item_id=catalogue_id,
                    category="Skincare",
                    item_type=CatalogueItemType.PRODUCT,
                    external_item_id="ABH-001",
                )
            ],
        )

    with engine.connect() as connection:
        found = connection.scalar(
            text(
                """
                SELECT count(*) FROM knowledge_chunk
                WHERE business_id = :b AND item_id = :i
                  AND search_vector @@ to_tsquery('english', 'brightening')
                """
            ),
            {"b": business_id, "i": item_id},
        )
    assert found == 1

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        removed = repo.delete_chunks_for_item(business_id, item_id)
        assert removed == 1

    with engine.connect() as connection:
        remaining = connection.scalar(
            text("SELECT count(*) FROM knowledge_chunk WHERE business_id = :b"),
            {"b": business_id},
        )
    assert remaining == 0


def test_delete_catalogue_item_removes_search_chunks_for_that_catalogue_row(
    engine: Engine,
) -> None:
    """Manual catalogue delete must drop FTS chunks linked by catalogue_item_id."""
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        catalogue_ids = repo.insert_catalogue_items(
            business_id, item_id, [_sample_row()]
        )
        catalogue_id = catalogue_ids[0]
        repo.insert_chunks(
            business_id,
            item_id,
            "en",
            [
                ChunkWrite(
                    chunk_index=0,
                    chunk_text="Brightening serum for daily use",
                    catalogue_item_id=catalogue_id,
                    category="Skincare",
                    item_type=CatalogueItemType.PRODUCT,
                    external_item_id="ABH-001",
                )
            ],
        )

    with engine.connect() as connection:
        before = connection.scalar(
            text(
                "SELECT count(*) FROM knowledge_chunk "
                "WHERE business_id = :b AND catalogue_item_id = :c"
            ),
            {"b": business_id, "c": catalogue_id},
        )
    assert before == 1

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        assert repo.delete_catalogue_item(business_id, catalogue_id) is True

    with engine.connect() as connection:
        chunk_count = connection.scalar(
            text(
                "SELECT count(*) FROM knowledge_chunk "
                "WHERE catalogue_item_id = :c"
            ),
            {"c": catalogue_id},
        )
        fts_count = connection.scalar(
            text(
                """
                SELECT count(*) FROM knowledge_chunk
                WHERE business_id = :b
                  AND search_vector @@ to_tsquery('english', 'brightening')
                """
            ),
            {"b": business_id},
        )
        catalogue_count = connection.scalar(
            text("SELECT count(*) FROM catalogue_item WHERE id = :c"),
            {"c": catalogue_id},
        )
    assert chunk_count == 0
    assert fts_count == 0
    assert catalogue_count == 0


def test_chunk_delete_does_not_touch_other_tenant(engine: Engine) -> None:
    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_a = _insert_business(connection, "A")
        business_b = _insert_business(connection, "B")
        item_a = _insert_draft_item(connection, business_a)
        item_b = _insert_draft_item(connection, business_b)

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        for business_id, item_id in ((business_a, item_a), (business_b, item_b)):
            repo.insert_chunks(
                business_id,
                item_id,
                "en",
                [ChunkWrite(chunk_index=0, chunk_text="tenant chunk")],
            )

    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        repo.delete_chunks_for_item(business_a, item_a)

    with engine.connect() as connection:
        left = connection.scalar(
            text("SELECT count(*) FROM knowledge_chunk WHERE business_id = :b"),
            {"b": business_b},
        )
    assert left == 1


def test_knowledge_item_list_and_latest_parse_report(engine: Engine) -> None:
    from pkg.models.knowledge import ParseReport

    factory = create_session_factory(engine)
    with engine.begin() as connection:
        business_id = _insert_business(connection)
        item_id = _insert_draft_item(connection, business_id)

    report = ParseReport(rows_total=2, rows_ok=1, rows_skipped=1)
    with factory.begin() as session:
        repo = KnowledgeRepository(session)
        repo.append_event(
            business_id,
            item_id,
            "parse_ok",
            "actor-1",
            report.model_dump(mode="json"),
        )
        fetched = repo.get_latest_parse_report(business_id, item_id)
        assert fetched == report
        item = repo.get_knowledge_item(item_id)
        assert item is not None
        assert item.business_id == str(business_id)
        items, total = repo.list_knowledge_items(business_id, limit=10, offset=0)
        assert total == 1
        assert items[0].id == str(item_id)