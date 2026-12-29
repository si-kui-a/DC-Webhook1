"""One place for what every job does after a fetch passed validate_items()."""
import db
from scrapers.health import record_validated
from jobs.paths import SOURCE_HEALTH_PATH


def record_fetch_ok(source_id, report, accepted):
    """Write the source-health entry and reset the DB failure counter."""
    record_validated(SOURCE_HEALTH_PATH, source_id, report, accepted)
    db.record_fetch_success(source_id)
