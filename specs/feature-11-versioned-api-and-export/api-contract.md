# API contract — v1

## Common behavior

- All application endpoints use `/api/v1` and successful JSON responses include `schema_version: "1"`.
- Mutations require a valid Cloudflare Access identity and `X-CSRF-Token` obtained from `GET /api/v1/csrf`.
- Errors use `{ "code": "stable_machine_code", "message": "Readable explanation" }`. Common status codes: 401 unauthenticated, 403 identity/CSRF denied, 409 invalid current state, 422 invalid input/filter, and 503 storage/provider unavailable.
- List endpoints accept bounded `limit` and nonnegative `offset`; paginated responses include `pagination.has_more` and `pagination.next_offset`. The review queue also accepts `status` and `q`.

## Workflow endpoint groups

| Group | Routes |
| --- | --- |
| Telegram settings | `GET /settings/telegram/status`, `POST /settings/telegram/start`, `POST /settings/telegram/verify`, `GET /settings/telegram/dialogs`, `PUT /settings/telegram/source`, `POST /settings/telegram/test`, `PUT /settings/telegram/polling`, `DELETE /settings/telegram/connection` |
| Provider status and usage | `GET /settings/provider`, `GET /settings/provider/usage` |
| Polling and albums | `POST /poll`, `GET /poll/status`, `GET /albums?limit=50&offset=0` |
| Projects | `GET /projects`, `GET /projects/summaries`, `GET /projects/{id}/summary`, `GET /projects/{id}/receipts`, project/alias mutations, `GET /unassigned`, `PUT /media/{id}/project` |
| Extraction and review | `GET /extractions`, `GET /receipts/review-queue`, `GET /receipts/{id}`, `GET /receipts/{id}/image`, `PATCH /receipts/{id}`, and receipt confirm/reject/duplicate actions |
| Export | `GET /exports/receipts.json` |

`POST /settings/telegram/start` returns a safe `delivery_method` indicator (`telegram_app`, `sms`, `call`, `email`, or another supported method) so the UI can tell the reviewer where Telegram routed the login code. It never returns the code or Telegram's `phone_code_hash`.

## JSON export

`GET /api/v1/exports/receipts.json` accepts `project_id`, `date_from`, `date_to`, `status`, `limit` (1–1000), and `offset`.

```json
{
  "schema_version": "1",
  "export_schema_version": "1",
  "exported_at": "2026-11-27T12:00:00+00:00",
  "filters": { "project_id": null, "date_from": null, "date_to": null, "status": "all" },
  "pagination": { "limit": 500, "offset": 0, "total": 1, "has_more": false, "next_offset": null },
  "receipts": [
    {
      "media_id": 42,
      "source": { "chat_id": "-100123", "message_id": 501, "sent_at": "2026-11-27T10:00:00+00:00", "text": "Project name" },
      "project": { "id": 7, "name": "Project name" },
      "receipt": { "document_type": "receipt", "receipt_date": "2026-11-27", "payable_total": "1250.00", "currency": "UAH", "payment_mark": "paid" },
      "review": { "status": "confirmed", "stored_status": "confirmed", "confirmed_at": "2026-11-27T11:00:00+00:00", "duplicate_of_media_id": null, "exact_duplicate_of_media_id": null },
      "extraction": { "model": "gpt-6-luna", "prompt_version": "receipt-v1" }
    }
  ]
}
```

The export deliberately omits API keys, Telegram session material, raw provider responses, storage keys, and filesystem paths. Receipt values use reviewer corrections when a review record exists. For multi-page exports, request each `next_offset` until `has_more` is false.
