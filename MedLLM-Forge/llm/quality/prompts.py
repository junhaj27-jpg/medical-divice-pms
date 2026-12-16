import hashlib
import math
import re
from string import Formatter


def variables(template):
    names = []
    for _, field, spec, conversion in Formatter().parse(template):
        if field is None:
            continue
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", field) or spec or conversion:
            raise ValueError("Only simple named placeholders are allowed")
        names.append(field)
    return sorted(set(names))


def render(template, values, declared):
    actual = set(variables(template))
    if actual != set(declared) or actual != set(values):
        raise ValueError("Template, declared and supplied variables must match exactly")
    for name, kind in declared.items():
        expected = {"string": str, "integer": int, "number": (int, float), "boolean": bool}.get(kind)
        if (
            expected is None
            or not isinstance(values[name], expected)
            or (kind in ("integer", "number") and isinstance(values[name], bool))
        ):
            raise ValueError("Invalid variable type: " + name)
        if isinstance(values[name], float) and not math.isfinite(values[name]):
            raise ValueError("Finite numeric variables required")
    result = template.format_map(values)
    if len(result) > 16000:
        raise ValueError("Rendered prompt exceeds 16000 characters")
    return result


def compare(left, right, values, declared, tokenize, price_per_million=None):
    if price_per_million is not None and (not math.isfinite(price_per_million) or price_per_million < 0):
        raise ValueError("Price must be finite and nonnegative")
    rows = []
    for template in (left, right):
        text = render(template, values, declared)
        count = len(tokenize(text))
        rows.append(
            {
                "text": text,
                "tokens": count,
                "sha256": hashlib.sha256(text.encode()).hexdigest(),
                "estimated_cost": count * price_per_million / 1e6 if price_per_million is not None else None,
            }
        )
    return {
        "variants": rows,
        "token_delta": rows[1]["tokens"] - rows[0]["tokens"],
        "quality": "not measured; run fixed golden evaluation for both variants",
    }
