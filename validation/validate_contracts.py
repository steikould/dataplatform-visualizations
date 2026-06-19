import os
import yaml
import json
import jsonschema
import glob
import re

SCHEMA_PATH = "contracts/schema/contract.schema.json"
CONTRACTS_DIR = "contracts"
SEMANTIC_MODELS_DIR = "powerbi/semantic-models"

# 1. Missing column
# 2. Type mismatch
# 3. Missing rls_column
# 4. Masking-key gaps
# 5. Masked-by existence

def load_json(filepath):
    with open(filepath, 'r') as f:
        return json.load(f)

def load_yaml(filepath):
    with open(filepath, 'r') as f:
        return yaml.safe_load(f)

def parse_tmdl_table(model_name, table_map_name):
    # This is a very simple TMDL parser that extracts column names and types.
    # It assumes standard formatting based on what we generated.
    tmdl_path = os.path.join(SEMANTIC_MODELS_DIR, model_name, f"{model_name}.SemanticModel", "definition", "tables", f"'{table_map_name}'.tmdl")
    if not os.path.exists(tmdl_path):
        tmdl_path = os.path.join(SEMANTIC_MODELS_DIR, model_name, f"{model_name}.SemanticModel", "definition", "tables", f"{table_map_name}.tmdl")

    if not os.path.exists(tmdl_path):
        return None

    columns = {}
    with open(tmdl_path, 'r') as f:
        content = f.read()

    current_col = None
    for line in content.split('\n'):
        line = line.strip()
        if line.startswith("column "):
            current_col = line[7:].strip()
            columns[current_col] = None
        elif line.startswith("dataType:") and current_col:
            dt = line[9:].strip()
            # Normalize TMDL types to JSON Schema types approximately
            # In schema: string, int64, double, decimal(18,2), boolean, date, dateTime
            if dt == "string": mapped_dt = "string"
            elif dt == "int64": mapped_dt = "int64"
            elif dt == "double": mapped_dt = "double"
            elif dt == "decimal": mapped_dt = "decimal(18,2)"
            elif dt == "boolean": mapped_dt = "boolean"
            elif dt == "date": mapped_dt = "date"
            elif dt == "dateTime": mapped_dt = "dateTime"
            else: mapped_dt = dt
            columns[current_col] = mapped_dt
            current_col = None

    return columns


def validate_contracts():
    schema = load_json(SCHEMA_PATH)
    contract_files = glob.glob(f"{CONTRACTS_DIR}/*.contract.yaml")

    shared_dims = {}
    if os.path.exists(f"{CONTRACTS_DIR}/_shared-dimensions.contract.yaml"):
       shared_data = load_yaml(f"{CONTRACTS_DIR}/_shared-dimensions.contract.yaml")
       for t in shared_data.get('tables', []):
           shared_dims[t['name']] = t

    failures = []

    for contract_file in contract_files:
        try:
            contract_data = load_yaml(contract_file)
            jsonschema.validate(instance=contract_data, schema=schema)
        except jsonschema.ValidationError as e:
            failures.append(f"{contract_file} schema validation failed: {e.message}")
            continue

        if os.path.basename(contract_file) == "_shared-dimensions.contract.yaml":
            continue

        model_name = contract_data['model']
        tables = contract_data.get('tables', [])

        # Include shared dims for validation
        for s_name, s_table in shared_dims.items():
            tables.append(s_table)

        for table in tables:
            tmdl_cols = parse_tmdl_table(model_name, table['maps_to'])
            if tmdl_cols is None:
                failures.append(f"Model {model_name}: Table '{table['maps_to']}' not found in TMDL.")
                continue

            # c. Missing rls_column
            rls_col = table.get('rls_column')
            if rls_col and rls_col not in tmdl_cols:
                failures.append(f"Model {model_name}: rls_column '{rls_col}' missing from table '{table['maps_to']}'.")

            for col in table.get('columns', []):
                col_name = col['name']

                # a. Missing column
                if col_name not in tmdl_cols:
                    failures.append(f"Model {model_name}: Column '{col_name}' missing from table '{table['maps_to']}'.")
                    continue

                # b. Type mismatch
                expected_type = col['type']
                actual_type = tmdl_cols[col_name]
                if expected_type != actual_type:
                    failures.append(f"Model {model_name}: Column '{col_name}' type mismatch. Expected {expected_type}, got {actual_type}.")

                # d. Masking-key gaps
                if col.get('classification') == 'Restricted-PII':
                    masking = col.get('masking', {})
                    required_roles = ["commissioner", "program_directors", "financial_analysts", "regional_field_staff", "external_auditors"]
                    missing_roles = [r for r in required_roles if r not in masking]
                    if missing_roles:
                        failures.append(f"Model {model_name}: Masking-key gaps in column '{col_name}'. Missing roles: {', '.join(missing_roles)}.")

                # e. Masked-by existence
                if 'masking' in col:
                    needs_masked_by = any(v in ['last_four', 'year_only'] for v in col['masking'].values())
                    if needs_masked_by:
                        masked_by = col.get('masked_by')
                        if not masked_by:
                            failures.append(f"Model {model_name}: Column '{col_name}' requires 'masked_by' because it uses partial masking.")
                        elif masked_by not in tmdl_cols:
                            failures.append(f"Model {model_name}: 'masked_by' column '{masked_by}' for '{col_name}' missing from table '{table['maps_to']}'.")

    if failures:
        print("Validation Failed:")
        for f in failures:
            print(f" - {f}")
        return False

    print("Validation Passed!")
    return True

if __name__ == "__main__":
    import sys
    success = validate_contracts()
    sys.exit(0 if success else 1)
