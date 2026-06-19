# DECAL Data Platform - Visualization Repo

This repository (`decal-data-platform-viz`) contains the Power BI applications (semantic models), connectors, and data schema contracts for the DECAL Azure Lakehouse engagement.

**Companion Repositories:**
- `decal-data-platform-docs`
- `decal-data-platform-skills`

## Architecture & Conventions

### PBIP and TMDL
All semantic models are developed using the Power BI Project (PBIP) format with Text in Model Definition Language (TMDL). This format is plain-text, developer-friendly, and diff-able.
**No binary `.pbix` files are to be committed.**

### Canonical RLS Roles
The file `powerbi/rls/roles.tmdl` is the **canonical SOURCE OF TRUTH** for all role intents and the masking matrix. It specifies the 5 overarching roles and masking rules.

**Rule for developers:** Roles are canonical in *intent* and the masking matrix, but each model's specific `roles/` folder must bind *only* to that model's actual tables.
*Note:* The canonical file references tables like `'Fact CAPS Payments'` and `'Dim Program'`. If an Operational or Provider model does not contain a fact table, blindly copying the canonical role verbatim into that model will cause a table reference error and break it. You must copy the roles into each semantic model but scope the role filters appropriately to the tables that actually exist in that model.

### Data Schema Contracts
Producer-consumer contracts govern what the semantic models expect from the upstream Gold layer. Every semantic model has a corresponding contract in `contracts/<model>.contract.yaml`.
These contracts are validated against the master JSON schema located at `contracts/schema/contract.schema.json`.

### Connectors
Connectors (`powerbi/connectors/`) are environment-parameterized. There are **NO secrets** hardcoded. DirectLake-over-Gold is the primary profile. Placeholders are maintained in `parameters.template.json`.

## Validating Contracts Locally

We maintain a strict CI pipeline to enforce that semantic models match their YAML contracts. You can run these validations locally before opening a Pull Request.

1. Install Python dependencies:
   ```bash
   pip install jsonschema pyyaml
   ```
2. Run the validation script from the root of the repository:
   ```bash
   python validation/validate_contracts.py
   ```

The script will fail if any model table's columns or keys drift from its defined contract. It performs the following drift checks:
- Missing columns
- Type mismatches
- Missing RLS columns
- Masking key gaps (missing role definitions on Restricted-PII fields)
- `masked_by` existence checks
