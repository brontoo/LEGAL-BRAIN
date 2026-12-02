# Safe formula engine

Structured expressions allow arithmetic, conditional operations, field lookups, aggregates, rounding and dates. The validator rejects unknown operations, cyclic dependency graphs and restricted dependencies. Decimal inputs and currency-separated totals avoid binary floating-point application arithmetic. Null, divide-by-zero and missing values retain explicit uncertainty. Formula compatibility is specific to the allowlist. [Executed cases](formula-evaluation-results.json)
