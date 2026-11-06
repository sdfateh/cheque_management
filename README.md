# Cheque Management

Independent ERPNext cheque lifecycle application using the shared Sanawbar.

## Version 16

This branch targets Frappe/ERPNext `>=16,<17`, Python `>=3.14,<3.15`, and
Sanawbar `>=1,<2`. Install ERPNext and Sanawbar's `version-16` branch first.

```bash
bench get-app --branch version-16 git@github.com:sdfateh/cheque_management.git
bench --site your-site install-app cheque_management
bench build --app cheque_management
```

## Verification

Run the lifecycle suite on a dedicated test site, never a live accounting site.
It creates its own company, accounts, Payment Entries, and Journal Entries,
and checks the resulting accounting entries as well as cheque state.

```bash
bench --site your-test-site set-config allow_tests True --parse
bench --site your-test-site run-tests --app cheque_management
```

The suite uses Frappe v16's `IntegrationTestCase` base class.

## Version 16 migration notes

- GL aggregation uses structured SUM fields while retaining permission-aware
  queries and report filters.
- Freeze preflight delegates to ERPNext's Company-level validator, including
  its Administrator restriction. Reversals follow the immutable-ledger date
  policy, and valid fallback paths do not leak a blocked preflight message.

Validated on Frappe 16.55.2 / ERPNext 16.53.0 with Sanawbar 1.0.0:
45 integration tests passed, including cheque lifecycle/GL-entry assertions
and freeze-policy regressions. Python static checks, the production frontend
build, and frontend lint also passed.

### Independent-review regression fixes

Immutable cheque fields use Frappe's semantic value comparison, so an unchanged
date survives a document JSON roundtrip. Genuine changes and clearing protected
values remain rejected. Dashboard aging buckets include a stable `key` alongside
their localized label; overdue warning icons and colors therefore work in Arabic
and English.

Validation: 24 focused Python tests passed with commits prohibited and final
rollback, covering JSON document saves, immutable-field enforcement, localized
bucket contracts and capture/deposit/clear accounting entries. Four frontend
tests, lint and a production build passed; the real statistics component was
rendered in both languages to verify overdue warnings.
