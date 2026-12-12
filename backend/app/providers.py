"""Optional, bounded external reference-data integrations."""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


FX_CURRENCIES = {"INR", "USD", "EUR", "GBP"}
FRANKFURTER_BASE_URL = "https://api.frankfurter.app"


def fetch_reference_fx(base: str, quote: str) -> dict:
    """Fetch a dated ECB-derived reference quote; callers must not treat it as a card settlement rate."""
    base, quote = base.upper(), quote.upper()
    if base not in FX_CURRENCIES or quote not in FX_CURRENCIES:
        raise ValueError("Supported currencies are INR, USD, EUR, and GBP.")
    if base == quote:
        return {"base": base, "quote": quote, "rate": 1.0, "date": None, "source": "Identity conversion"}
    url = f"{FRANKFURTER_BASE_URL}/latest?{urlencode({'from': base, 'to': quote})}"
    request = Request(url, headers={"User-Agent": "TripSync/1.0 (FX reference lookup)"})
    try:
        with urlopen(request, timeout=6) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError("Reference exchange-rate service is unavailable.") from exc
    try:
        rate = float(data["rates"][quote])
        rate_date = date.fromisoformat(data["date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Reference exchange-rate service returned an unexpected response.") from exc
    today = datetime.now(timezone.utc).date()
    if data.get("base") != base or not math.isfinite(rate) or not 0 < rate <= 100000 or not today - timedelta(days=7) <= rate_date <= today:
        raise RuntimeError("Reference exchange-rate response failed validation.")
    return {
        "base": base,
        "quote": quote,
        "rate": rate,
        "date": rate_date.isoformat(),
        "source": "Frankfurter reference rate (ECB data)",
        "source_url": f"{FRANKFURTER_BASE_URL}/latest?from={base}&to={quote}",
        "use_note": "Reference rate, not the actual rate or fee from your card, bank, or receipt.",
    }
