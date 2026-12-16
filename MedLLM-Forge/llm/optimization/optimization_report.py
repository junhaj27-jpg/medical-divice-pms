def pareto_frontier(trials):
    good = [t for t in trials if t.get("status") == "VERIFIED" and t.get("quality_pass") is True]

    def values(t):
        return [-t["throughput"], t["ttft_s"], t["p95_s"], t["memory_bytes"], t["error_rate"]]

    return [
        t
        for t in good
        if not any(
            all(a <= b for a, b in zip(values(o), values(t)))
            and any(a < b for a, b in zip(values(o), values(t)))
            for o in good
            if o is not t
        )
    ]
