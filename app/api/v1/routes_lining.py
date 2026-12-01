"""
app/api/v1/routes_lining.py
===========================
Part 3 - Lining Designer (lining GA, brick shapes, layers / brick layout, nozzles).

  POST /api/v1/lining/generate
    Body: the values the user confirmed in the wizard - vessel profile (from Part 2 extraction,
          confirmed at G1), design (layers / bands / sectors from the concept, G3), nozzles,
          brick settings and (optionally) the brick library.
    Starts the generation in the background and returns at once: {"job_id", "status": "running"}.
    Input errors are returned straight away (422).

  GET /api/v1/lining/jobs/{job_id}
    Progress of a generation: {"status": running|done|error, "stage", "percent", "elapsed_s",
    "result" (when done), "errors" (when failed)}. The UI polls this every 2 s.

  GET /api/v1/lining/library
    The brick library used when the request does not carry one.

  GET /api/v1/lining/client-library
    Client (TRL) data: standard assemblies (MHP, taphole set) and safety bricks, from data/client_*.json.
"""
from __future__ import annotations

import datetime
import os
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import ezdxf
from fastapi import APIRouter, Body, Depends, Header, HTTPException, status
from loguru import logger

from app.core.auth import resolve_current_user
from app.core.config import settings
from app.services.part3_lining.lining.adapter import build_engine_inputs
from app.services.part3_lining.service import LiningInputError, generate, load_library, safe_name

router = APIRouter(prefix="/lining", tags=["Part 3 — Lining Designer"])

_JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
_EXECUTOR = ThreadPoolExecutor(max_workers=int(os.environ.get("LINING_MAX_WORKERS", "4")), thread_name_prefix="lining-worker")

if tuple(int(x) for x in ezdxf.__version__.split(".")[:2]) < (1, 4):
    logger.warning(f"[Part 3] ezdxf {ezdxf.__version__} is installed - drawing previews will be VERY slow "
                   f"(minutes). Run: pip install -U \"ezdxf>=1.4\"")


def _job_file(job_id: str):
    d = settings.outputs_dir / "_jobs"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{job_id}.json"


def _save_job(job_id: str, data: dict) -> None:
    try:
        import json
        target = _job_file(job_id)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, target)
    except Exception:
        pass


def _update(job_id: str, **kw) -> None:
    with _LOCK:
        _JOBS[job_id].update(kw)
        _save_job(job_id, _JOBS[job_id])


def _run(job_id: str, payload: dict, out_dir, url_prefix: str) -> None:
    t0 = time.time()

    def progress(stage: str, pct: int, preview: dict | None = None) -> None:
        logger.info(f"[Part 3] {pct:>3}% {stage}")
        t = round(time.time() - t0, 1)
        with _LOCK:                                            # step log + finished drawing previews for the UI
            j = _JOBS[job_id]
            j.setdefault("log", []).append({"stage": stage, "percent": pct, "t": t})
            if preview:
                j.setdefault("previews", []).append(preview)
            j.update(stage=stage, percent=pct, elapsed_s=t)
            _save_job(job_id, j)

    try:
        payload["_job_run_id"] = job_id
        result = generate(payload, out_dir, url_prefix, progress)
        with _LOCK:
            _JOBS[job_id].setdefault("log", []).append({"stage": "Done", "percent": 100, "t": round(time.time() - t0, 1)})
        _update(job_id, status="done", stage="Done", percent=100, elapsed_s=round(time.time() - t0, 1), result=result)
        logger.info(f"[Part 3] Done — {len(result['files'])} files, {len(result['flags'])} flags, "
                    f"{time.time() - t0:.0f} s — {out_dir}")
    except LiningInputError as exc:
        logger.warning(f"[Part 3] Input rejected: {exc.errors}")
        try:
            import json
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "failed_payload.json").write_text(json.dumps(payload), encoding="utf-8")
        except Exception:
            pass
        _update(job_id, status="error", errors=exc.errors, elapsed_s=round(time.time() - t0, 1))
    except Exception as exc:                                   # never leave the UI waiting
        logger.exception("[Part 3] Lining generation failed")
        _update(job_id, status="error", errors=[f"{type(exc).__name__}: {exc}"],
                trace=traceback.format_exc()[-2000:], elapsed_s=round(time.time() - t0, 1))


@router.post("/generate", summary="Start lining, brick and layer drawing generation (background job)")
async def generate_lining(payload: dict[str, Any] = Body(...), user: dict = Depends(resolve_current_user)) -> dict:
    if not isinstance(payload.get("vessel"), dict) or not isinstance(payload.get("design"), dict):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail={"errors": ["Request needs 'vessel' and 'design' objects."]})
    try:                                                       # fast input check -> immediate answer
        build_engine_inputs(payload)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"errors": [str(exc)]})

    actor = user.get("username") or "anonymous"
    user_folder = safe_name(actor) or "anonymous"
    job = safe_name(str(payload.get("job_id") or payload.get("job") or "lining"))
    run = "lining_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    out_dir = settings.outputs_dir / user_folder / job / run
    url_prefix = f"/outputs/{user_folder}/{job}/{run}"
    job_id = uuid.uuid4().hex[:12]
    payload["_actor"] = actor
    if not payload.get("prepared_by"):
        payload["prepared_by"] = user.get("full_name") or actor
    from refractory_core import get_core                       # audit: who generated what, with which formulas
    core = get_core()
    core.audit.record("lining.generate", f"job:{actor}:{job}", actor=actor,
                      meta={"job_id": job_id, "owner": actor, "output": str(out_dir),
                            "modified_formulas": {k: v["expression"] for k, v in core.formulas.overrides.items()}})
    with _LOCK:
        _JOBS[job_id] = {"job_id": job_id, "owner": actor, "status": "running", "stage": "Queued", "percent": 0, "elapsed_s": 0,
                         "out_dir": str(out_dir), "started": datetime.datetime.now().isoformat(timespec="seconds")}
        _save_job(job_id, _JOBS[job_id])
    logger.info(f"[Part 3] Lining generation started — owner={actor}, job={job}, id={job_id}, out={out_dir} (ezdxf {ezdxf.__version__})")
    _EXECUTOR.submit(_run, job_id, payload, out_dir, url_prefix)
    return {"job_id": job_id, "owner": actor, "status": "running"}


@router.get("/jobs/{job_id}", summary="Progress / result of a lining generation")
async def get_job(job_id: str, user: dict = Depends(resolve_current_user)) -> dict:
    with _LOCK:
        j = _JOBS.get(job_id)
        if not j:
            jf = _job_file(job_id)
            if jf.exists():
                import json
                j = json.loads(jf.read_text(encoding="utf-8"))
                _JOBS[job_id] = j
        if not j:
            raise HTTPException(status_code=404, detail={"errors": [
                "Generation job not found (the backend was restarted). Click Generate again."]})
        job_owner = j.get("owner")
        cur_user = user.get("username") or "anonymous"
        if job_owner and job_owner != "anonymous" and cur_user != "anonymous" and job_owner != cur_user and user.get("role") != "admin":
            raise HTTPException(status_code=403, detail={"errors": ["This generation job belongs to another user session."]})
        out = dict(j)
        out["log"], out["previews"] = list(j.get("log", [])), list(j.get("previews", []))
        return out


@router.get("/library", summary="Brick library used by the lining designer")
async def get_library() -> dict:
    return load_library()


@router.get("/client-library", summary="Client (TRL) data files: standard assemblies (MHP, taphole set) and safety bricks")
async def get_client_library() -> dict:
    """Serves app/services/part3_lining/data/client_*.json as they are. Step 12 fills the MHP card and the
    taphole set from 'assemblies'; nothing is filled when a file is missing."""
    import json
    from pathlib import Path
    folder = Path(__file__).resolve().parents[2] / "services" / "part3_lining" / "data"
    out = {}
    for key, name in (("assemblies", "client_assemblies.json"), ("safety_bricks", "client_safety_bricks.json")):
        f = folder / name
        out[key] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    if not out.get("safety_bricks"):
        # TRL barrel safety bricks (TYP1-TYP30) from the TRL brick library - step 5 picks the barrel pair from them
        lib = folder / "trl_brick_library.json"
        if lib.exists():
            bricks = json.loads(lib.read_text(encoding="utf-8")).get("bricks", [])
            out["safety_bricks"] = {"source": "trl_brick_library.json",
                                    "bricks": [b for b in bricks if b.get("shape_family") == "barrel_safety_brick"]}
    return out
