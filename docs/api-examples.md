# SEBMS API examples

Source-reviewed examples for five endpoints, not a complete API specification and not a live API service. Example users, tokens and records are synthetic. The companion OpenAPI file documents this subset.

## Authenticate

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/login/ \
  -H 'Content-Type: application/json' \
  -d '{"email":"staff@example.test","password":"YOUR_LOCAL_PASSWORD"}'
```

Successful response (200):

```json
{"success":true,"data":{"refresh":"<refresh-token>","access":"<access-token>"},"error":null}
```

Use `Authorization: Bearer <access-token>` for protected requests. `POST /api/v1/auth/refresh/` accepts `{"refresh":"<refresh-token>"}`; token rotation is enabled, so store the newly returned refresh token. Logout uses `POST /api/v1/auth/logout/` with the refresh token.

## Current user

```bash
curl http://127.0.0.1:8000/api/v1/auth/me/ \
  -H 'Authorization: Bearer YOUR_ACCESS_TOKEN'
```

Synthetic response (200):

```json
{"success":true,"data":{"id":1,"email":"staff@example.test","role":"office_staff","is_active":true,"is_superuser":false},"error":null}
```

## Generate bills

```bash
curl -X POST http://127.0.0.1:8000/api/v1/bills/generate/ \
  -H 'Authorization: Bearer YOUR_ACCESS_TOKEN'
```

No request body is required. Office staff, SDO or superuser access is required. This endpoint completes generation synchronously; it does not return a Celery task ID. A separate Celery task is available for background execution.

Synthetic response (200):

```json
{"success":true,"data":{"status":"COMPLETED","processed":2,"bills_created":1,"bills_updated":0,"skipped":0},"error":null}
```

Counters depend on unprocessed readings and existing bills. Additional readings can update an unpaid monthly bill; paid bills and invalid readings are skipped.

## List bills

```bash
curl 'http://127.0.0.1:8000/api/v1/bills/?paid=false&page_size=20' \
  -H 'Authorization: Bearer YOUR_ACCESS_TOKEN'
```

Success payloads use `{"success":true,"data":...,"error":null}`. The cursor-paginated `data` contains `next`, `previous`, and `results`. Consumers only see bills for their own meters. Filters include `paid`, `meter` and `billmonth`.

## Error responses

The custom exception handler wraps DRF errors:

```json
{"success":false,"data":null,"error":{"code":"permission_denied","message":"Office staff role required.","details":null}}
```

This is the 403 permission-denied example for an authenticated user without the required role. Other status/code pairs: 400/validation_error, 401/unauthenticated, 404/not_found, 409/conflict and 429/throttled. Validation details may be an object or list; message text can depend on the authentication exception and localization.

## Source of truth

- `users/urls.py`, `users/views.py`, `users/serializers.py`
- `bill/urls.py`, `bill/views.py`, `bill/serializers.py`
- `core/exceptions.py`, `core/pagination.py`, `core/services/meter_readings.py`
