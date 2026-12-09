from __future__ import annotations

from typing import Any

from app.db.models import Job
from app.services.audit import record_audit
from app.services.models.catalog import get_spec
from app.services.models.installer import ModelInstallError, install_model
from app.workers.registry import job_handler
from app.workers.reporter import JobCancelledError, JobReporter


@job_handler("model.install")
def install(reporter: JobReporter, job: Job) -> dict[str, Any]:
    spec = get_spec(str(job.parameters["model_id"]))
    if spec is None:
        raise LookupError("unknown model")
    reporter.stage(f"Downloading {spec.name}", 0.0, 1.0)

    def progress(fraction: float, _: str) -> None:
        reporter.advance(fraction)

    try:
        result = install_model(spec, progress, reporter.cancelled)
    except ModelInstallError as error:
        if str(error) == "cancelled":
            raise JobCancelledError() from error
        raise
    record_audit(
        reporter.db,
        "model.install",
        workspace_id=job.workspace_id,
        actor_id=job.created_by_id,
        resource_type="model",
        resource_id=spec.id,
        details={"bytes": result["bytes"]},
    )
    return result
