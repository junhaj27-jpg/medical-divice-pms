import time


POLICIES = {"fifo", "priority", "round_robin", "shortest", "fair", "deadline"}


def ordered(candidates, policy="priority", previous_owner=None, now=None):
    """Candidates are (existing Job, SchedulerJob). Aging prevents permanent starvation."""
    if policy not in POLICIES:
        raise ValueError("Unknown scheduler policy")
    now = time.time() if now is None else now

    def timestamp(job):
        from datetime import timezone

        return job.created_at.replace(tzinfo=timezone.utc).timestamp()

    counts = {}
    for job, _ in candidates:
        counts[job.owner] = counts.get(job.owner, 0) + 1

    def key(pair):
        job, metadata = pair
        created = timestamp(job)
        age = max(0, now - created)
        # Aged requests enter a common oldest-first lane after five minutes.
        if age >= 300:
            return (0, created, job.id)
        if policy == "priority":
            score = -metadata.priority - age / 30
        elif policy == "shortest":
            score = metadata.estimated_seconds
        elif policy == "deadline":
            score = metadata.deadline or float("inf")
        elif policy in ("round_robin", "fair"):
            score = (job.owner == previous_owner, counts[job.owner] if policy == "fair" else 0)
        else:
            score = created
        return (1, score, created, job.id)

    return sorted(candidates, key=key)
