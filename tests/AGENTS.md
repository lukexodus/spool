# Spool Tests Micro-Rules (`tests/`)

1. **Stdlib `unittest` Offline Only:** Use stdlib `unittest` with temporary directories and mock AnkiConnect/Shuttle harnesses. Never touch live Anki or user vaults in tests.
2. **One Call per `assertRaises`:** Never stack multiple call/await statements inside a single `with self.assertRaises(...)` block.
3. **No Vacuous Tests:** Never leave `pass`-only `test_*` methods or boolean `self.assertX(...) and self.assertY(...)` expressions.
4. **Verification Gate:** Run `python3 scripts/audit_hygiene.py`, `bash scripts/run-tests.sh`, and `python3 -m unittest discover -s tests -v`.
