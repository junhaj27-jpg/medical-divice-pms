from collections import defaultdict


def form_batches(requests, cache_manager, max_batch_size, max_batch_tokens):
    groups = defaultdict(list)
    for request in requests:
        cache = cache_manager.get(request.identifier)
        length = 1 if cache else len(request.input_ids)
        groups[(request.state, cache.length if cache else 0, length)].append(request)
    result = []
    for (_, _, length), group in groups.items():
        count = min(max_batch_size, max_batch_tokens // length)
        if count < 1:
            raise ValueError("Prompt exceeds batch token limit")
        result.extend(group[index : index + count] for index in range(0, len(group), count))
    return result
