import math
from llm.optimization.memory_estimator import kv_bytes


def simulate(shape, lengths, block_size=16, capacity_blocks=256, precision="fp16"):
    if block_size not in (8, 16, 32) or not 1 <= capacity_blocks <= 4096 or len(lengths) > 256:
        raise ValueError("Invalid simulator limits")
    unit = kv_bytes(shape, 1, 1, precision)["bytes"]
    blocks = []
    sequences = []
    evicted = []
    for index, length in enumerate(lengths):
        if not 1 <= length <= shape.context_length:
            raise ValueError("Sequence exceeds supported model context")
        needed = math.ceil(length / block_size)
        if needed > capacity_blocks:
            evicted.append({"sequence": index, "reason": "Sequence larger than cache"})
            continue
        while sum(s["blocks"] for s in sequences) + needed > capacity_blocks:
            oldest = sequences.pop(0)
            evicted.append({"sequence": oldest["sequence"], "reason": "FIFO educational eviction"})
        sequences.append(
            {
                "sequence": index,
                "length": length,
                "blocks": needed,
                "wasted_tokens": needed * block_size - length,
                "bytes": length * unit,
            }
        )
    for seq in sequences:
        blocks.extend(
            {
                "sequence": seq["sequence"],
                "used_tokens": min(block_size, max(0, seq["length"] - i * block_size)),
            }
            for i in range(seq["blocks"])
        )
    used = sum(s["length"] for s in sequences)
    allocated = len(blocks) * block_size
    return {
        "mode": "simulation",
        "policy": "FIFO educational; not actual vLLM scheduler",
        "blocks": blocks,
        "sequences": sequences,
        "evictions": evicted,
        "capacity_blocks": capacity_blocks,
        "allocated_bytes": allocated * unit,
        "logical_bytes": used * unit,
        "internal_fragmentation_bytes": (allocated - used) * unit,
        "fragmentation_ratio": (allocated - used) / allocated if allocated else 0,
        "measured_bytes": None,
    }
