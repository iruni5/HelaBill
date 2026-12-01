# How HelaBill calculates a domestic bill

This is a HelaBill explainer, not an official document. Official tariff rates are published by
the Public Utilities Commission of Sri Lanka (PUCSL). HelaBill's calculation follows the tariff
tables listed on the Tariffs page, and every result shows which tariff version it used.

## Billing cycle basis

The PUCSL tariff tables state their rates for a 30-day billing cycle. When a bill covers a
different number of days, HelaBill currently scales the block limits by the number of days
divided by 30. This scaling rule is a HelaBill assumption that has not yet been verified, so
results for periods that are not exactly 30 days are labelled as estimates.

## Consumption blocks and regimes

Domestic consumption is priced in blocks. The first units are charged at the first block rate,
the next units at the next block rate, and so on. Which set of blocks applies depends on the
total consumption in the billing cycle. For example, a household that uses 60 units or fewer is
priced on the low-consumption blocks, while a household that uses more than 60 units is priced
on a different set of blocks. This is why a small increase in units can cause a large increase
in the bill when consumption crosses a regime boundary.

## Fixed charge

HelaBill applies the fixed charge of the highest block that the consumption reaches. This rule
is also recorded as an unverified assumption until it is confirmed against official sources.

## Taxes and levies

Bills may include levies such as the Social Security Contribution Levy (SSCL). The tariff tables
HelaBill uses do not state the current levy rate or the amount it is charged on, so HelaBill does
not add levies yet. If your printed total is higher than HelaBill's calculation, a levy is a
common reason.

## Estimates

A result is labelled an estimate when it relies on a draft tariff version, an unverified rule,
or a billing period that crosses a tariff change date.
