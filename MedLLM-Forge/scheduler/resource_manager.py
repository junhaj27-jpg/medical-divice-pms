import time
import uuid
from sqlalchemy import select, update
from backend.app.models.v3 import GPUReservation


def register_resource(session, gpu_id, total_bytes, mode="simulation"):
    if total_bytes <= 0 or mode not in ("simulation", "measured"):
        raise ValueError("Positive memory capacity and explicit resource mode required")
    if session.scalar(select(GPUReservation).where(GPUReservation.resource_key == gpu_id)):
        raise ValueError("Resource already registered; capacity cannot change during leases")
    row = GPUReservation(
        resource_key=gpu_id, gpu_id=gpu_id, kind="RESOURCE", total_bytes=total_bytes, mode=mode
    )
    session.add(row)
    session.flush()
    return row


def reserve(session, job_id, gpu_id, memory_bytes, ttl=60):
    if memory_bytes <= 0 or ttl <= 0:
        raise ValueError("Positive memory and lease TTL required")
    # The conditional update serializes concurrent workers on both SQLite and PostgreSQL.
    changed = session.execute(
        update(GPUReservation)
        .where(
            GPUReservation.resource_key == gpu_id,
            GPUReservation.state == "ACTIVE",
            GPUReservation.used_bytes + memory_bytes <= GPUReservation.total_bytes,
        )
        .values(used_bytes=GPUReservation.used_bytes + memory_bytes, version=GPUReservation.version + 1)
    )
    if changed.rowcount != 1:
        raise RuntimeError("Insufficient GPU capacity")
    resource = session.scalar(select(GPUReservation).where(GPUReservation.resource_key == gpu_id))
    lease = GPUReservation(
        gpu_id=gpu_id,
        job_id=job_id,
        lease=uuid.uuid4().hex,
        kind="LEASE",
        used_bytes=memory_bytes,
        expires_at=time.time() + ttl,
        mode=resource.mode,
    )
    session.add(lease)
    session.flush()
    return lease


def release(session, token):
    row = session.scalar(select(GPUReservation).where(GPUReservation.lease == token))
    if not row:
        return False
    changed = session.execute(
        update(GPUReservation)
        .where(GPUReservation.id == row.id, GPUReservation.state == "ACTIVE")
        .values(state="RELEASED")
    )
    if changed.rowcount != 1:
        return False
    session.execute(
        update(GPUReservation)
        .where(
            GPUReservation.resource_key == row.gpu_id,
            GPUReservation.used_bytes >= row.used_bytes,
        )
        .values(used_bytes=GPUReservation.used_bytes - row.used_bytes, version=GPUReservation.version + 1)
    )
    return True
