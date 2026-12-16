# Local draft: validate TextIteratorStreamer timeout at initialization

Reject negative and non-finite timeouts with an actionable error before queue operations. Preserve None and finite non-negative timeouts.

Validation: local reproduction against installed Transformers 4.51.3; valid stream queue smoke and constructor timing samples. Full upstream tests remain required. No PR submitted.
