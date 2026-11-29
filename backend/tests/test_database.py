import pytest
import os
import shutil
from backend.database import (
    get_connection, get_project_dir, get_db_path,
    set_project_info, get_project_info, get_all_project_info
)

TEST_PROJECT = "test_db_step11"

@pytest.fixture(autouse=True)
def cleanup():
    """Clean up test project before and after each test."""
    project_dir = get_project_dir(TEST_PROJECT)
    if project_dir.exists():
        shutil.rmtree(project_dir)
    yield
    if project_dir.exists():
        shutil.rmtree(project_dir)

def test_create_database():
    conn = get_connection(TEST_PROJECT)
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    assert 'project_info' in tables
    assert 'videos' in tables
    assert 'legs' in tables
    assert 'vehicle_events' in tables
    assert 'checkpoint' in tables
    assert 'low_confidence_segments' in tables
    # v3 tables
    assert 'intersections' in tables
    assert 'cameras' in tables
    assert 'trims' in tables
    assert 'v3_run_state' in tables
    assert 'intersection_paths' in tables    # Phase 1: polyline calibration
    assert 'calibration_suggestions' in tables  # Phase 3: auto-cal output
    assert 'channels' in tables              # Phase 2.1: operator-drawn channels
    assert 'spot_counts' in tables           # Phase 4: manual spot-count validation
    assert 'review_flags' in tables          # Phase B: two-feeder review flag queue
    assert 'dispositions' in tables          # Phase-1 apply gate: operator judgment as state
    assert 'apply_adjudications' in tables   # Phase-1 apply gate: audit trail
    assert 'track_fates' in tables           # the journey fate ledger (2026-09-20)
    assert 'journey_clips' in tables         # journey-label ground truth (2026-09-30)
    assert 'journey_labels' in tables
    assert 'audit_items' in tables           # the event audit (2026-10-01)
    assert 'audit_answers' in tables
    assert 'rig_items' in tables             # the rig page (2026-11-29)
    assert 'rig_answers' in tables
    assert len(tables) == 25   # +review_log (R0 instrument v2, 2026-08-24),
                               # +track_fates (the fate ledger, 2026-09-20),
                               # +journey_clips / journey_labels (2026-09-30),
                               # +audit_items / audit_answers (2026-10-01),
                               # +rig_items / rig_answers (2026-11-29)

def test_wal_mode():
    conn = get_connection(TEST_PROJECT)
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    conn.close()
    assert mode == 'wal'

def test_project_info_crud():
    set_project_info(TEST_PROJECT, "project_name", "Test Intersection")
    assert get_project_info(TEST_PROJECT, "project_name") == "Test Intersection"

    set_project_info(TEST_PROJECT, "project_name", "Updated Name")
    assert get_project_info(TEST_PROJECT, "project_name") == "Updated Name"

    assert get_project_info(TEST_PROJECT, "nonexistent") is None

def test_project_info_all():
    set_project_info(TEST_PROJECT, "name", "Test")
    set_project_info(TEST_PROJECT, "status", "created")
    all_info = get_all_project_info(TEST_PROJECT)
    assert all_info["name"] == "Test"
    assert all_info["status"] == "created"

def test_persistence():
    set_project_info(TEST_PROJECT, "key1", "value1")
    result = get_project_info(TEST_PROJECT, "key1")
    assert result == "value1"

def test_db_file_location():
    get_connection(TEST_PROJECT).close()
    assert get_db_path(TEST_PROJECT).exists()
