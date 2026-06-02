from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from inline_snapshot import snapshot

from genai_prices import Usage, calc_price, types
from genai_prices.data_snapshot import DataSnapshot, set_custom_snapshot

pytestmark = pytest.mark.anyio


def test_default_is_standard():
    """No service_tier returns the default (standard) prices."""
    usage = Usage(input_tokens=1_000_000, output_tokens=1_000_000)
    default = calc_price(usage, 'gemini-3.5-flash', provider_id='google')
    standard = calc_price(usage, 'gemini-3.5-flash', provider_id='google', service_tier='standard')
    assert default.total_price == standard.total_price == snapshot(Decimal('10.5'))


def test_batch_tier_discounted():
    """The batch tier is half the standard price for gemini-3.5-flash."""
    usage = Usage(input_tokens=1_000_000, output_tokens=1_000_000)
    standard = calc_price(usage, 'gemini-3.5-flash', provider_id='google')
    batch = calc_price(usage, 'gemini-3.5-flash', provider_id='google', service_tier='batch')
    assert batch.total_price == snapshot(Decimal('5.25'))
    assert batch.total_price == standard.total_price / 2


def test_flex_tier_discounted():
    usage = Usage(input_tokens=1_000_000, output_tokens=1_000_000)
    flex = calc_price(usage, 'gemini-3.5-flash', provider_id='google', service_tier='flex')
    assert flex.total_price == snapshot(Decimal('5.25'))


def test_unknown_tier_falls_back_to_standard():
    """A requested tier with no specific price falls back to the default."""
    usage = Usage(input_tokens=1_000_000, output_tokens=1_000_000)
    standard = calc_price(usage, 'gemini-3.5-flash', provider_id='google')
    # gemini-3.5-flash has no 'priority' tier, so it falls back to standard
    priority = calc_price(usage, 'gemini-3.5-flash', provider_id='google', service_tier='priority')
    assert priority.total_price == standard.total_price == snapshot(Decimal('10.5'))


def test_single_model_price_ignores_tier():
    """A model with a single ModelPrice (no tier variants) ignores service_tier."""
    usage = Usage(input_tokens=1000, output_tokens=100)
    standard = calc_price(usage, 'gpt-4o', provider_id='openai')
    batch = calc_price(usage, 'gpt-4o', provider_id='openai', service_tier='batch')
    assert standard.total_price == batch.total_price


def _combined_snapshot() -> DataSnapshot:
    """A model with both a date-based price change AND a batch tier."""
    return DataSnapshot(
        providers=[
            types.Provider(
                id='testing',
                name='Testing',
                api_pattern=r'.*testing\.example\.com',
                models=[
                    types.ModelInfo(
                        id='combined',
                        match=types.ClauseEquals('combined'),
                        name='Combined',
                        prices=[
                            # standard tier, original price (default fallback)
                            types.ConditionalPrice(
                                prices=types.ModelPrice(input_mtok=Decimal('10'), output_mtok=Decimal('20'))
                            ),
                            # standard tier, new price from 2026-01-01
                            types.ConditionalPrice(
                                types.StartDateConstraint(start_date=date(2026, 1, 1)),
                                prices=types.ModelPrice(input_mtok=Decimal('12'), output_mtok=Decimal('24')),
                            ),
                            # batch tier, original price
                            types.ConditionalPrice(
                                service_tier='batch',
                                prices=types.ModelPrice(input_mtok=Decimal('5'), output_mtok=Decimal('10')),
                            ),
                            # batch tier, new price from 2026-01-01
                            types.ConditionalPrice(
                                types.StartDateConstraint(start_date=date(2026, 1, 1)),
                                service_tier='batch',
                                prices=types.ModelPrice(input_mtok=Decimal('6'), output_mtok=Decimal('12')),
                            ),
                        ],
                    ),
                ],
            )
        ],
        from_auto_update=False,
    )


@pytest.mark.parametrize(
    'ts,service_tier,expected_input',
    [
        (datetime(2025, 6, 1, tzinfo=timezone.utc), None, Decimal('10')),
        (datetime(2026, 6, 1, tzinfo=timezone.utc), None, Decimal('12')),
        (datetime(2025, 6, 1, tzinfo=timezone.utc), 'batch', Decimal('5')),
        (datetime(2026, 6, 1, tzinfo=timezone.utc), 'batch', Decimal('6')),
        # unknown tier falls back to the standard tier for the relevant date
        (datetime(2026, 6, 1, tzinfo=timezone.utc), 'priority', Decimal('12')),
    ],
)
def test_tier_and_date_combine(ts: datetime, service_tier: str | None, expected_input: Decimal):
    set_custom_snapshot(_combined_snapshot())
    try:
        price = calc_price(
            Usage(input_tokens=1_000_000),
            'combined',
            provider_id='testing',
            genai_request_timestamp=ts,
            service_tier=service_tier,
        )
        assert price.input_price == expected_input
    finally:
        set_custom_snapshot(None)
