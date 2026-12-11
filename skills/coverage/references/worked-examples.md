# Worked Examples — Who's On First? (`/coverage`)

## Example 1: Primary synthetic workflow (`missing_backup.json`)

```bash
python skills/coverage/scripts/coverage.py inspect --fixture fixtures/missing_backup.json --verbose
```

- Verifies tenant isolation and SHA-256 source record provenance.
- Builds typed KG nodes and role-labelled `QualifiedRelation` hyperedges.
- Returns explicit gate status (`draft` or `review`) with owner accountability.

## Example 2: JSON-LD dry-run export

```bash
python skills/coverage/scripts/coverage.py explain --fixture fixtures/vacation_week.json --format jsonld --dry-run
```

- Emits local-context JSON-LD 1.1 (`@context` + `@graph`) validated against `ontology/shapes.ttl`.
