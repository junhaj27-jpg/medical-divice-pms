"""Optional CUDA kernels. Import only after checking torch.cuda and Triton availability.

These implementations are unverified on this project's CPU development host.
"""

import torch
import triton
import triton.language as tl


@triton.jit
def _elementwise(A, B, C, N: tl.constexpr, OP: tl.constexpr, BLOCK: tl.constexpr):
    offsets = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)
    a = tl.load(A + offsets, offsets < N, other=0).to(tl.float32)
    b = tl.load(B + offsets, offsets < N, other=0).to(tl.float32)
    if OP == 0:
        value = a + b
    else:
        value = a / (1 + tl.exp(-a)) * b
    tl.store(C + offsets, value, offsets < N)


@triton.jit
def _row(X, W, Y, WIDTH: tl.constexpr, EPS: tl.constexpr, RMS: tl.constexpr, BLOCK: tl.constexpr):
    row = tl.program_id(0)
    columns = tl.arange(0, BLOCK)
    x = tl.load(X + row * WIDTH + columns, columns < WIDTH, other=0).to(tl.float32)
    if RMS:
        inverse = tl.rsqrt(tl.sum(x * x, 0) / WIDTH + EPS)
        w = tl.load(W + columns, columns < WIDTH, other=0).to(tl.float32)
        value = x * inverse * w
    else:
        x = tl.where(columns < WIDTH, x, -float("inf"))
        exponent = tl.exp(x - tl.max(x, 0))
        value = exponent / tl.sum(exponent, 0)
    tl.store(Y + row * WIDTH + columns, value, columns < WIDTH)


@triton.jit
def _matmul(A, B, C, M: tl.constexpr, N: tl.constexpr, K: tl.constexpr, BLOCK: tl.constexpr):
    rows = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)
    cols = tl.program_id(1) * BLOCK + tl.arange(0, BLOCK)
    kk = tl.arange(0, BLOCK)
    acc = tl.full((BLOCK, BLOCK), 0, tl.float32)
    for block in range(tl.cdiv(K, BLOCK)):
        k = block * BLOCK + kk
        a = tl.load(A + rows[:, None] * K + k[None, :], (rows[:, None] < M) & (k[None, :] < K), other=0)
        b = tl.load(B + k[:, None] * N + cols[None, :], (k[:, None] < K) & (cols[None, :] < N), other=0)
        acc += tl.dot(a, b, input_precision="ieee")
    tl.store(C + rows[:, None] * N + cols[None, :], acc, (rows[:, None] < M) & (cols[None, :] < N))


@triton.jit
def _rope(
    X,
    P,
    Y,
    N: tl.constexpr,
    DIM: tl.constexpr,
    TOKENS: tl.constexpr,
    THETA: tl.constexpr,
    BLOCK: tl.constexpr,
):
    pair = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)
    even_offset = pair * 2
    feature = even_offset % DIM
    token = (even_offset // DIM) % TOKENS
    position = tl.load(P + token, even_offset < N, other=0)
    angle = position * tl.exp(-tl.log(THETA) * feature / DIM)
    a = tl.load(X + even_offset, even_offset < N, other=0)
    b = tl.load(X + even_offset + 1, even_offset + 1 < N, other=0)
    tl.store(Y + even_offset, a * tl.cos(angle) - b * tl.sin(angle), even_offset < N)
    tl.store(Y + even_offset + 1, a * tl.sin(angle) + b * tl.cos(angle), even_offset + 1 < N)


def _check(*tensors):
    if any(not x.is_cuda or not x.is_contiguous() for x in tensors):
        raise ValueError("Contiguous CUDA tensors required")
    if len({x.device for x in tensors}) != 1:
        raise ValueError("Inputs must share CUDA device")


def vector_add(a, b):
    _check(a, b)
    if a.shape != b.shape:
        raise ValueError("Shape mismatch")
    result = torch.empty_like(a)
    _elementwise[(triton.cdiv(a.numel(), 256),)](a, b, result, a.numel(), 0, 256)
    return result


def swiglu(a, b):
    _check(a, b)
    if a.shape != b.shape:
        raise ValueError("Shape mismatch")
    result = torch.empty_like(a)
    _elementwise[(triton.cdiv(a.numel(), 256),)](a, b, result, a.numel(), 1, 256)
    return result


def softmax(x):
    _check(x)
    result = torch.empty_like(x)
    _row[(x.numel() // x.shape[-1],)](
        x, x, result, x.shape[-1], 0.0, False, triton.next_power_of_2(x.shape[-1])
    )
    return result


def rmsnorm(x, weight, eps=1e-6):
    _check(x, weight)
    if weight.shape != (x.shape[-1],) or eps <= 0:
        raise ValueError("Invalid RMSNorm dimensions")
    result = torch.empty_like(x)
    _row[(x.numel() // x.shape[-1],)](
        x, weight, result, x.shape[-1], eps, True, triton.next_power_of_2(x.shape[-1])
    )
    return result


def matmul(a, b):
    _check(a, b)
    if a.ndim != 2 or b.ndim != 2 or a.shape[1] != b.shape[0]:
        raise ValueError("Invalid matrix dimensions")
    m, k, n = a.shape[0], a.shape[1], b.shape[1]
    result = torch.empty((m, n), dtype=a.dtype, device=a.device)
    _matmul[(triton.cdiv(m, 32), triton.cdiv(n, 32))](a, b, result, m, n, k, 32)
    return result


def rope(x, positions, theta=10000.0):
    _check(x, positions)
    if x.shape[-1] % 2 or positions.numel() != x.shape[-2]:
        raise ValueError("Invalid RoPE dimensions")
    result = torch.empty_like(x)
    _rope[(triton.cdiv(x.numel() // 2, 256),)](
        x, positions, result, x.numel(), x.shape[-1], x.shape[-2], float(theta), 256
    )
    return result
