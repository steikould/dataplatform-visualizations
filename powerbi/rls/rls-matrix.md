# DECAL RLS Masking Matrix

| Role | Domain / Scope | Direct PII (SSN, Case) | Secondary Details | Access Type |
|---|---|---|---|---|
| **Commissioner** | Executive (Aggregates) | Hidden | Hidden | Row-level false for facts |
| **Program Directors** | Program Area(s) | Full | Full | Dynamic by Program Area |
| **Financial Analysts** | Finance | Last-four (via `_masked`) | Full | Row-level Domain filter |
| **Regional Field Staff**| Regional Scope | Hidden | Full | Dynamic by Region |
| **External Auditors** | All | Full | Full | Time-limited |
