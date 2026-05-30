# Payload-uri API TALON folosite de integrarea Home Assistant

Documentație rapidă pentru endpoint-urile pe care le folosește integrarea
TALON pentru HA. Toate cer header `Authorization: Bearer <accessToken>` și
întorc JSON. Erorile au structura `{ error: "Mesaj în română" }`.

## Auth

### `POST /api/auth/login`

Request:
```json
{ "email": "user@example.ro", "password": "***" }
```

Response 200:
```json
{
  "accessToken": "eyJhbGciOi...",
  "refreshToken": "eyJhbGciOi...",
  "user": { "id": "...", "email": "user@example.ro", "name": "Dorin" }
}
```

### `POST /api/auth/refresh`

```json
{ "refreshToken": "eyJ..." }
```

Răspunsul conține pereche nouă; refreshToken-ul vechi devine invalid (rotație).

## Vehicule

### `GET /api/vehicles`

Răspuns:
```json
[
  {
    "id": "c8de9f87-...",
    "plate": "IS41URB",
    "brand": "Skoda",
    "model": "Octavia",
    "year": 2012,
    "fuel": "Motorina",
    "km": 245000,
    "itpDate": "2026-09-01",
    "rcaDate": "2026-08-15",
    "cascoDate": null,
    "rovDate": "2026-12-01",
    "isAvailable": true,
    "unavailableReason": null
  }
]
```

### `PUT /api/vehicles/:id`

```json
{ "km": 245500 }
```

## Locuințe

### `GET /api/households`

```json
[
  { "id": "...", "name": "Casa Bucuresti", "isOwner": true, "memberCount": 2 }
]
```

## Cheltuieli & venituri

### `GET /api/household-expenses?householdId=...`

```json
[
  {
    "id": "...",
    "title": "Curent",
    "amount": 145.50,
    "currency": "RON",
    "category": "utilitati",
    "date": "2026-05-26",
    "paymentMethod": "card",
    "fromIncomeId": null,
    "attachments": []
  }
]
```

### `POST /api/household-expenses` (cu sau fără atașamente)

JSON (fără fișiere):
```json
{
  "householdId": "...",
  "title": "Test",
  "amount": 10,
  "currency": "RON",
  "category": "utilitati",
  "date": "2026-05-30",
  "paymentMethod": "card",
  "splitMode": "single"
}
```

Multipart (cu fișiere) — folosit din mobile, NU din HA integration.

### `GET /api/household-incomes?householdId=...` / `POST /api/household-incomes`

```json
{
  "householdId": "...",
  "title": "Salariu",
  "amount": 5000,
  "currency": "RON",
  "category": "salariu",
  "date": "2026-05-01",
  "paymentMethod": "card",
  "recurring": "monthly"
}
```

## Plăți recurente

### `GET /api/household-bills?householdId=...`

```json
[
  {
    "id": "...",
    "provider": "Enel",
    "name": "Curent",
    "icon": "⚡",
    "amount": 150,
    "currency": "RON",
    "dueDate": "2026-06-10",
    "status": "due",
    "recurring": "lunar",
    "leadMinutes": [60, 1440]
  }
]
```

### `POST /api/household-bills/:id/pay`

Body gol. Marchează ca plătit + `paidDate = today`.

## Evenimente locuință

### `GET /api/household-events?householdId=...`

```json
[
  {
    "id": "...",
    "title": "Vizită părinți",
    "type": "vizita",
    "startDate": "2026-06-15",
    "startTime": "18:00",
    "location": "Acasă",
    "leadMinutes": [60, 1440],
    "isDone": false
  }
]
```

### `POST /api/household-events`

```json
{
  "householdId": "...",
  "title": "Cumpărături Lidl",
  "type": "altele",
  "startDate": "2026-06-01",
  "startTime": "10:00",
  "leadMinutes": [30, 1440]
}
```

### `PUT /api/household-events/:id`

```json
{ "isDone": true }
```

## Reminder-e (vehicul)

### `GET /api/reminders`

```json
[
  {
    "id": "...",
    "title": "ITP Skoda",
    "dueDate": "2026-09-01",
    "type": "itp",
    "repeat": "yearly",
    "isDone": false,
    "vehicleId": "...",
    "leadMinutes": [1440, 4320, 10080]
  }
]
```

## Documente

### `GET /api/documents`

```json
[
  {
    "id": "...",
    "name": "Talon Skoda",
    "type": "talon",
    "fileUrl": "/uploads/doc-...",
    "fileName": "talon.pdf",
    "mimeType": "application/pdf",
    "fileSize": 234567,
    "expiryDate": null,
    "vehicleId": "...",
    "folderId": "..."
  }
]
```

## Buget categorii

### `GET /api/budgets/categories?householdId=...`

```json
[
  {
    "id": "...",
    "householdId": "...",
    "key": "utilitati",
    "label": "Utilități",
    "icon": "💡",
    "color": "#3B82F6",
    "monthlyLimit": 500
  }
]
```

## Listă cumpărături

### `GET /api/shopping-items?status=planned`

```json
[
  {
    "id": "...",
    "name": "Lapte",
    "quantity": 2,
    "unit": "buc",
    "estimatedPrice": 6.50,
    "actualPrice": null,
    "currency": "RON",
    "category": "Alimente",
    "status": "planned",
    "store": null,
    "linkedBudgetCategoryKey": "mancare"
  }
]
```

### `GET /api/shopping-items/summary`

```json
{
  "totalItems": 12,
  "plannedCount": 8,
  "boughtCount": 4,
  "cancelledCount": 0,
  "estimatedCost": 145.50,
  "actualCost": 89.00,
  "pendingValue": 145.50
}
```

### `POST /api/shopping-items`

```json
{
  "name": "Pâine",
  "quantity": 1,
  "estimatedPrice": 5,
  "category": "Alimente",
  "linkedBudgetCategoryKey": "mancare"
}
```

### `POST /api/shopping-items/:id/buy`

```json
{
  "actualPrice": 6,
  "store": "Kaufland",
  "paymentMethod": "card",
  "createExpense": true
}
```

Răspuns: item-ul cu `status: "bought"`, `boughtAt`, `linkedExpenseId` (dacă
locuința exista + crearea cheltuielii a reușit).

### `POST /api/shopping-items/clear`

```json
{ "status": "bought" }
```

Șterge doar produsele „bought". Fără `status` în body → curăță toată lista.

## Notificări

### `GET /api/notifications`

```json
[
  {
    "id": "...",
    "title": "RCA expiră curând",
    "body": "RCA Skoda · în 7 zile",
    "type": "warn",
    "readAt": null,
    "createdAt": "2026-05-29T08:00:00Z"
  }
]
```

## Diferențe HTTP status

| Status | Înseamnă | Acțiune din HA |
|---|---|---|
| 200 | OK | Update state |
| 201 | Created | La POST |
| 400 | Date invalide | Notify error |
| 401 | Token expirat / invalid | Retry cu refresh token automat |
| 403 | Acces refuzat (nu ești owner/member) | Notify error |
| 404 | Inexistent | Notify error |
| 413 | Fișier prea mare | Notify error |
| 429 | Rate limit | Notify + retry mai târziu |
| 5xx | Eroare server | Marchează ca „Unavailable", retry next interval |
