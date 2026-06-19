import os
import sys
import yaml
from validate_contracts import load_yaml, SCHEMA_PATH, parse_tmdl_table, load_json

def test_negative_fixture(filepath, expected_error_substring):
    schema = load_json(SCHEMA_PATH)
    try:
        contract_data = load_yaml(filepath)
    except Exception as e:
        print(f"Failed to load yaml {filepath}: {e}")
        return False

    failures = []

    model_name = contract_data['model']
    tables = contract_data.get('tables', [])

    for table in tables:
        tmdl_cols = parse_tmdl_table(model_name, table['maps_to'])
        if tmdl_cols is None:
            failures.append(f"Model {model_name}: Table '{table['maps_to']}' not found in TMDL.")
            continue

        rls_col = table.get('rls_column')
        if rls_col and rls_col not in tmdl_cols:
            failures.append(f"Model {model_name}: rls_column '{rls_col}' missing from table '{table['maps_to']}'.")

        for col in table.get('columns', []):
            col_name = col['name']

            if col_name not in tmdl_cols:
                failures.append(f"Model {model_name}: Column '{col_name}' missing from table '{table['maps_to']}'.")
                continue

            expected_type = col.get('type')
            if expected_type:
                actual_type = tmdl_cols[col_name]
                if expected_type != actual_type:
                    failures.append(f"Model {model_name}: Column '{col_name}' type mismatch. Expected {expected_type}, got {actual_type}.")

            if col.get('classification') == 'Restricted-PII':
                masking = col.get('masking', {})
                required_roles = ["commissioner", "program_directors", "financial_analysts", "regional_field_staff", "external_auditors"]
                missing_roles = [r for r in required_roles if r not in masking]
                if missing_roles:
                    failures.append(f"Model {model_name}: Masking-key gaps in column '{col_name}'. Missing roles: {', '.join(missing_roles)}.")

            if 'masking' in col:
                needs_masked_by = any(v in ['last_four', 'year_only'] for v in col['masking'].values())
                if needs_masked_by:
                    masked_by = col.get('masked_by')
                    if not masked_by:
                        failures.append(f"Model {model_name}: Column '{col_name}' requires 'masked_by' because it uses partial masking.")
                    elif masked_by not in tmdl_cols:
                        failures.append(f"Model {model_name}: 'masked_by' column '{masked_by}' for '{col_name}' missing from table '{table['maps_to']}'.")

    found = any(expected_error_substring in f for f in failures)
    if found:
        print(f"PASS: {filepath} correctly failed with expected error: {expected_error_substring}")
        return True
    else:
        print(f"FAIL: {filepath} did not produce expected error '{expected_error_substring}'. Actual failures: {failures}")
        return False

tests = [
    ("validation/fixtures/missing_column.contract.yaml", "Column 'not_in_tmdl_column' missing from table"),
    ("validation/fixtures/type_mismatch.contract.yaml", "Column 'payment_sk' type mismatch"),
    ("validation/fixtures/missing_rls_column.contract.yaml", "rls_column 'wrong_rls_column' missing from table"),
    ("validation/fixtures/masking_key_gaps.contract.yaml", "Masking-key gaps in column 'ssn'"),
    ("validation/fixtures/masked_by_existence.contract.yaml", "requires 'masked_by'")
]

all_passed = True
for f, expected in tests:
    if not test_negative_fixture(f, expected):
        all_passed = False

if not all_passed:
    sys.exit(1)
print("All negative fixtures worked as expected!")
