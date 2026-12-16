def visible_text(text, stop_sequences, final=False):
    matches = [text.find(stop) for stop in stop_sequences if stop in text]
    if matches:
        return text[: min(matches)], True
    if final:
        return text, False
    # Hold partial stop prefixes so a stop string cannot leak across token events.
    withheld = 0
    for stop in stop_sequences:
        for length in range(1, min(len(stop), len(text) + 1)):
            if text.endswith(stop[:length]):
                withheld = max(withheld, length)
    return text[:-withheld] if withheld else text, False
