
def test_structlog_configure():
    from app.logging_config import configure_logging
    configure_logging("development")
    import structlog
    logger = structlog.get_logger()
    assert logger is not None

def test_metrics_middleware_exists():
    from app.metrics import MetricsMiddleware, REQUEST_COUNT
    assert REQUEST_COUNT is not None
