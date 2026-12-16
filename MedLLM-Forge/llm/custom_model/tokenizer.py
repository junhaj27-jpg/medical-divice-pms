class ByteTokenizer:
    """Lossless UTF-8 educational tokenizer; no external vocabulary or download."""

    pad_id, bos_id, eos_id, vocab_size = 0, 1, 2, 259

    def encode(self, text, bos=True, eos=False):
        return (
            ([self.bos_id] if bos else [])
            + [b + 3 for b in text.encode("utf-8")]
            + ([self.eos_id] if eos else [])
        )

    def decode(self, ids):
        return bytes(i - 3 for i in ids if 3 <= i < self.vocab_size).decode("utf-8", errors="replace")
