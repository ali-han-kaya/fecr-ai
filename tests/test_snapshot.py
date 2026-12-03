
def test_snapshot_hybrid_provenance():
    from app.utils.source import create_snapshot
    assert callable(create_snapshot)
