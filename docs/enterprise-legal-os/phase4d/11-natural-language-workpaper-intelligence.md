# Natural-language queries

The bilingual intent endpoint recognizes a small allowlist of read-only Arabic and English patterns and returns the resulting typed query. Field scope, sort, group, limits and source permissions run through the same validated query route. Unrecognized requests return an explicit error. The feature uses deterministic parsing and executes no model-supplied SQL.
