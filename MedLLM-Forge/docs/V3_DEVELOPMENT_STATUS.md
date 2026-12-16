# V3 local checkpoint

V4 begins from the actual V3 working implementation, not an assumption of full V3 completion.

Verified before V4: backend 85 passed / 4 skipped; frontend build, 2 Vitest tests and 5 Playwright tests passed. Actual Tiny CPU training: 109,056 parameters, 20 steps, loss 5.528522 -> 2.229506 on the training corpus. These are educational measurements, not medical task accuracy.

Implemented: Mini Transformer, manual/SDPA MHA/GQA/MQA, per-request KV, sampling, checkpoint/resume, attention benchmark, scheduler resource leases and simulation, bounded prefill batching and greedy token iterator, regression gates, strict prompt versions and inference provenance, drift metrics, reviewed feedback curation, local SDK, CPU kernel references, optional Triton code, local document/audio adapters, optional Helm chart.

Partial: trained adapter import/evaluation, production scheduler integration and GPU verification, fused paged-KV batching, calibrated task-quality drift, production retraining orchestration, scanned-PDF rasterization, VLM extraction, local LLM meeting summary, full V3 documentation. The adapter registry and additional code added after the 85-pass run require renewed verification in V4.

Unavailable in this host: CUDA, Triton, Docker, OCR/STT runtimes and cached pretrained model execution. Helm 3.17.3 lint and template rendering passed; no cluster deployment occurred.

Raw CPU evidence: `artifacts/v3/`. Local API smoke generated real tokens from a newly trained checkpoint and extracted an authorized synthetic CSV. External publication and paid infrastructure were not used.
