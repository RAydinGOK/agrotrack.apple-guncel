# AgroTrack Global — Product Architecture

## Product direction
AgroTrack Global is a harvest-to-market quality and cold-chain traceability platform. The first vertical is Apple (Starking pilot in Türkiye). The design must support additional cultivars, crops, countries, languages, units and customer organizations without embedding those assumptions in the data model.

## Current release: validated pilot foundation
- Streamlit operator interface for batch, environmental and quality records.
- SQLite local prototype database.
- UTC timestamps in storage; local entry defaults to `Europe/Istanbul`.
- Experimental batch-aware shelf-life model with grouped validation and explicit non-food-safety disclaimer.
- CSV export and persistent local model artifact.
- GitHub Actions test and compile workflow.

## Target commercial architecture

```text
Web dashboard / Mobile app / Sensor gateways
                 |
          HTTPS API (v1)
                 |
      Identity + Tenant boundary
                 |
       Domain services / events
        |          |          |
    Traceability  Quality   Cold-chain alerts
        |          |          |
      PostgreSQL + object storage + audit log
                 |
       Analytics / model registry
```

### Production services to implement before multi-customer launch
1. API: FastAPI, versioned REST endpoints, OpenAPI contract, idempotency keys for sensor ingestion.
2. Database: PostgreSQL, migrations, tenant_id on all customer-owned records, enforced tenant isolation and backup/restore drills.
3. Identity: managed OIDC, MFA for privileged roles, role-based access (platform admin, organization admin, agronomist, operator, read-only buyer).
4. Sensor ingestion: authenticated device credentials, device registry, calibration metadata, unit/time validation, duplicate detection, offline buffering and replay.
5. Audit and security: append-only audit events, encryption in transit/at rest, secret manager, retention/deletion policy, rate limits and security monitoring.
6. Mobile: offline-first capture, QR/barcode batch lookup, queued sync and conflict handling.
7. Reporting: multilingual PDF/CSV/XLSX reports with traceable source measurements and protocol version.
8. Model governance: model registry, training-data snapshot, feature schema, validation by independent batch/season/site, drift monitoring and rollback.

## Internationalization and units
- Store timestamps as UTC; render in each user's IANA timezone.
- Store canonical numeric values in SI units; show localized units and decimal separators in the UI.
- Use ISO 3166-1 country codes and ISO 4217 currencies where commercial values are added.
- Keep UI text in translation catalogs (`tr-TR`, `en`, then other locales); do not encode translated labels as database values.
- Store cultivar, grade, packaging and quality protocol as versioned reference data rather than hard-coded assumptions.

## Data model evolution
Current SQLite tables are a prototype. Before production add organizations, users, memberships, facilities, devices, sensor_calibrations, batch_events, attachments, audit_events, protocol_versions, model_versions and tenant-scoped permissions. All timestamps should be UTC with original timezone metadata retained where needed.

## Release gates
- Pilot: verified measurement protocol, calibrated sensors, independent batch dataset, operator acceptance and backup/restore test.
- Commercial beta: tenant isolation, authentication, API, PostgreSQL migrations, audit trail, incident process and privacy/legal review.
- Global GA: localization, regional hosting/data-transfer review, accessibility, security assessment, service monitoring, support process and documented SLAs.

## Explicit non-goals of this prototype
No live IoT connectivity, food-safety certification, legal expiry determination, multi-tenant production security or validated universal shelf-life promise is claimed.
