"""Validation tests for the source/build pricing models in `prices.prices_types`."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from prices.prices_types import (
    ClauseEquals,
    ConditionalPrice,
    ModelInfo,
    ModelPrice,
    StartDateConstraint,
)


def _model(prices: list[ConditionalPrice]) -> ModelInfo:
    return ModelInfo(id='m', name='M', match=ClauseEquals(equals='m'), prices=prices)


def test_tier_with_default_is_valid():
    """A default (no tier) price plus a batch tier price is valid."""
    _model(
        [
            ConditionalPrice(prices=ModelPrice(input_mtok=Decimal('1'))),
            ConditionalPrice(service_tier='batch', prices=ModelPrice(input_mtok=Decimal('0.5'))),
        ]
    )


def test_tier_and_date_combine_is_valid():
    """Each tier may have its own unconstrained fallback plus dated entries."""
    _model(
        [
            ConditionalPrice(prices=ModelPrice(input_mtok=Decimal('1'))),
            ConditionalPrice(
                constraint=StartDateConstraint(start_date=date(2026, 1, 1)),
                prices=ModelPrice(input_mtok=Decimal('1.2')),
            ),
            ConditionalPrice(service_tier='batch', prices=ModelPrice(input_mtok=Decimal('0.5'))),
            ConditionalPrice(
                constraint=StartDateConstraint(start_date=date(2026, 1, 1)),
                service_tier='batch',
                prices=ModelPrice(input_mtok=Decimal('0.6')),
            ),
        ]
    )


def test_missing_default_tier_is_invalid():
    """A list made up only of tiered prices (no default) is rejected."""
    with pytest.raises(ValidationError, match='default price without a service tier is required'):
        _model([ConditionalPrice(service_tier='batch', prices=ModelPrice(input_mtok=Decimal('0.5')))])


def test_tier_without_unconstrained_fallback_is_invalid():
    """Each tier group must have exactly one unconstrained fallback."""
    with pytest.raises(ValidationError, match="service tier 'batch' must not have a constraint"):
        _model(
            [
                ConditionalPrice(prices=ModelPrice(input_mtok=Decimal('1'))),
                ConditionalPrice(
                    constraint=StartDateConstraint(start_date=date(2026, 1, 1)),
                    service_tier='batch',
                    prices=ModelPrice(input_mtok=Decimal('0.6')),
                ),
            ]
        )


def test_empty_service_tier_is_invalid():
    """service_tier must be a non-empty string when provided."""
    with pytest.raises(ValidationError):
        ConditionalPrice(service_tier='', prices=ModelPrice(input_mtok=Decimal('1')))
