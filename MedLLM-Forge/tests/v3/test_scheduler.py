from concurrent.futures import ThreadPoolExecutor
import time
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from backend.app.models.entities import Base, Job
from backend.app.models.v3 import GPUReservation
from scheduler.resource_manager import register_resource, release
from scheduler.job_queue import enqueue
from scheduler.scheduler import acquire
from scheduler.worker_manager import heartbeat
from scheduler.recovery import recover


def test_atomic_capacity_release_recovery_and_aging(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "scheduler.db"), connect_args={"timeout": 15})
    Base.metadata.create_all(engine)
    Session = sessionmaker(engine, expire_on_commit=False)
    with Session.begin() as s:
        register_resource(s, "virtual:0", 100)
        low = enqueue(s, "a", "evaluation", {"pairs": []}, 70, priority=0)
        high = enqueue(s, "b", "evaluation", {"pairs": []}, 70, priority=10)
        low_id, high_id = low.id, high.id

    def claim(worker):
        with Session.begin() as s:
            return acquire(s, "virtual:0", worker)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, ["w1", "w2"]))
    winners = [x for x in results if x]
    assert len(winners) == 1 and winners[0][0] == high_id
    token = winners[0][1]
    with Session.begin() as s:
        assert not heartbeat(s, high_id, "intruder", token)
        assert recover(s, now=time.time() + 1000) == []
        assert (
            s.scalar(select(GPUReservation).where(GPUReservation.resource_key == "virtual:0")).used_bytes
            == 70
        )
        assert recover(s, now=time.time() + 1000, worker_stopped=True) == [high_id]
        assert not release(s, token)
        assert s.get(Job, high_id).status == "QUEUED"
        assert (
            s.scalar(select(GPUReservation).where(GPUReservation.resource_key == "virtual:0")).used_bytes == 0
        )
        # Aging lane outranks newly submitted high priority work.
        from datetime import datetime, timezone, timedelta

        s.get(Job, low_id).created_at = datetime.now(timezone.utc) - timedelta(minutes=6)
        s.flush()
        assert acquire(s, "virtual:0", "w3")[0] == low_id
    engine.dispose()


def test_invalid_admission_and_oversize(tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "admission.db"))
    Base.metadata.create_all(engine)
    Session = sessionmaker(engine)
    with Session.begin() as s:
        register_resource(s, "sim", 10)
        with pytest.raises(ValueError):
            enqueue(s, "a", "arbitrary_shell", {}, 5)
        job = enqueue(s, "a", "evaluation", {}, 11)
        assert acquire(s, "sim", "w") is None
        assert s.get(Job, job.id).status == "QUEUED"
    engine.dispose()
