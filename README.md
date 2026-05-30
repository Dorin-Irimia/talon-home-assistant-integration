# TALON — Home Assistant integration

[![HACS](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1+-blue.svg)](https://www.home-assistant.io/)

Integrare oficială pentru [TALON](../README.md) — platforma de gestionare a
vehiculelor, locuinței, bugetului, cheltuielilor, veniturilor, documentelor,
evenimentelor și plăților recurente. Această integrare îți aduce toate datele
din TALON direct în Home Assistant, sub formă de senzori + servicii + automatizări.

## Ce poți face

* **Buget**: total, venituri, cheltuieli luna curentă, sold cash vs card,
  economii, cashflow, sold după lista de cumpărături.
* **Listă cumpărături** legată de buget: adaugi produse din HA, le marchezi
  cumpărate cu un tap, ele devin automat cheltuieli în TALON.
* **Vehicule**: status, kilometraj editabil, scadențe RCA/ITP/CASCO/Rovinietă
  per vehicul, total cheltuieli, alerte combinate.
* **Documente** care expiră (în 30 zile).
* **Evenimente** locuință + reminder-e vehicul: listă combinată, urmează,
  restanțe.
* **Plăți recurente** (utilități, abonamente): mark-as-paid din HA.
* **Servicii** pentru a adăuga rapid cheltuieli/venituri/evenimente direct
  din automatizări sau scripts.
* **Automatizări preconfigurate** pentru alerte (buget scăzut, RCA expiră,
  document expirat etc.).

## Cuprins

* [Cerințe](#cerințe)
* [Instalare](#instalare)
* [Configurare](#configurare)
* [Entități create](#entități-create)
* [Servicii expuse](#servicii-expuse)
* [Dashboards](#dashboards)
* [Automatizări](#automatizări)
* [Conexiunea cu API-ul TALON](#conexiunea-cu-api-ul-talon)
* [Troubleshooting](#troubleshooting)
* [Roadmap](#roadmap)

## Cerințe

* Home Assistant **2024.1+** (testat pe 2025.x)
* Un cont TALON activ cu acces la backend-ul tău (self-hosted sau cloud)
* Conexiune de rețea de la HA către backend-ul TALON (LAN, Tailscale sau
  internet public)

## Instalare

### Opțiunea 1 — HACS (recomandat)

1. În HACS → Integrations → meniul ⋮ → **Custom repositories**.
2. Adaugă URL-ul `https://github.com/<your-org>/talon-home-assistant-integration`
   cu categoria **Integration**.
3. Caută „TALON" → **Download** → restart Home Assistant.
4. Settings → Devices & Services → **Add Integration** → caută **TALON**.

### Opțiunea 2 — manual

```bash
cd /config
git clone https://github.com/<your-org>/talon-home-assistant-integration.git
cp -r talon-home-assistant-integration/custom_components/talon custom_components/
# Restart Home Assistant
```

După restart: Settings → Devices & Services → Add Integration → **TALON**.

## Configurare

Config flow-ul va cere:

| Câmp | Exemplu | Note |
|---|---|---|
| Server URL | `http://100.121.100.74:3002` sau `https://talon.example.ro` | Fără `/api` la final |
| Email | `dorin@example.ro` | Email-ul contului TALON |
| Parolă | `***` | Parola e folosită doar pentru login; HA salvează doar tokenurile |

După login, alegi:
* **Locuință implicită** (dacă ai mai multe) — pentru cheltuieli, venituri, bills, events
* **Refresh interval** — implicit 60s (minim 15s, maxim 3600s)
* **Module active** — buget, shopping, vehicule, documente, events, bills, reminders

Opțiunile pot fi schimbate oricând din **Settings → Devices & Services → TALON → CONFIGURE**.

## Entități create

### Buget (sensors)

| Entitate | Descriere |
|---|---|
| `sensor.talon_buget_total` | Suma limitelor lunare ale BudgetCategory |
| `sensor.talon_venituri_luna` | Total venituri luna curentă |
| `sensor.talon_cheltuieli_luna` | Total cheltuieli luna curentă |
| `sensor.talon_buget_ramas` | Venituri − Cheltuieli |
| `sensor.talon_disponibil_dupa_cumparaturi` | Buget rămas − cost estimat shopping |
| `sensor.talon_sold_cash` | Cash încasat − Cash cheltuit |
| `sensor.talon_sold_card` | Card încasat − Card cheltuit |
| `sensor.talon_cashflow_luna` | venituri − cheltuieli |
| `sensor.talon_economii_luna` | `max(0, cashflow)` |

### Cumpărături

| Entitate | Descriere |
|---|---|
| `sensor.talon_cost_estimat_lista_cumparaturi` | Sumă estimată produse planificate |
| `sensor.talon_cost_real_cumparaturi` | Cât s-a cheltuit efectiv |
| `sensor.talon_produse_planificate` | Număr produse pe listă |
| `sensor.talon_produse_cumparate` | Număr produse cumpărate |

### Scadențe + documente

| Entitate | Descriere |
|---|---|
| `sensor.talon_urmatoarea_scadenta` | Text + atribute pentru următoarea scadență |
| `sensor.talon_evenimente_apropiate` | Listă în următoarele 30 zile |
| `sensor.talon_restante` | Număr elemente restante |
| `sensor.talon_documente_care_expira` | Documente care expiră în 30 zile |
| `binary_sensor.talon_are_restante` | `on` dacă există ≥1 restantă |
| `binary_sensor.talon_documente_care_expira` | `on` dacă există |
| `binary_sensor.talon_buget_depasit_luna_asta` | `on` dacă cashflow < 0 |
| `binary_sensor.talon_lista_de_cumparaturi_depaseste_bugetul` | `on` dacă buget < listă |

### Per vehicul

Pentru fiecare vehicul din TALON se creează un *device* separat cu:

| Entitate | |
|---|---|
| `sensor.talon_vehicul_<plate>_status` | Disponibil / Indisponibil |
| `sensor.talon_vehicul_<plate>_kilometraj` | Km curent |
| `sensor.talon_vehicul_<plate>_itp` | Zile rămase ITP |
| `sensor.talon_vehicul_<plate>_rca` | Zile rămase RCA |
| `sensor.talon_vehicul_<plate>_casco` | Zile rămase CASCO |
| `sensor.talon_vehicul_<plate>_rovinieta` | Zile rămase Rovinietă |
| `sensor.talon_vehicul_<plate>_cheltuieli_totale` | Sumă cheltuieli pe vehicul |
| `binary_sensor.talon_vehicul_<plate>_disponibil` | `on/off` |
| `binary_sensor.talon_vehicul_<plate>_are_alerte` | `on` dacă scadență ≤14z sau expirată |
| `number.talon_vehicul_<plate>_seteaza_kilometraj` | Setează km direct din HA |

### Comune

| Entitate | |
|---|---|
| `button.talon_refresh_date_talon` | Refresh manual |
| `select.talon_locuinta_activa` | Schimbă locuința fără re-config |

## Servicii expuse

Toate prefixate cu `talon.`. Vezi [`custom_components/talon/services.yaml`](custom_components/talon/services.yaml) pentru semnaturi complete.

| Serviciu | Rol |
|---|---|
| `talon.add_shopping_item` | Adaugă produs pe listă |
| `talon.update_shopping_item` | Modifică un produs |
| `talon.remove_shopping_item` | Șterge un produs |
| `talon.mark_item_bought` | Marchează cumpărat + creează cheltuială |
| `talon.clear_shopping_list` | Curăță toată lista (sau doar un status) |
| `talon.sync_shopping_list` | Refresh manual |
| `talon.add_expense` | Adaugă cheltuială |
| `talon.add_income` | Adaugă venit |
| `talon.update_transaction` | Modifică cheltuială/venit |
| `talon.delete_transaction` | Șterge cheltuială/venit |
| `talon.add_event` | Adaugă eveniment + reminder-e |
| `talon.mark_event_done` | Marchează eveniment finalizat |
| `talon.delete_event` | Șterge eveniment |
| `talon.add_vehicle` | Adaugă vehicul nou |
| `talon.update_vehicle_mileage` | Actualizează km |
| `talon.set_vehicle_available` | Marchează disponibil |
| `talon.set_vehicle_unavailable` | Marchează indisponibil cu motiv |
| `talon.add_vehicle_expense` | Cheltuială pe un vehicul (combustibil etc.) |
| `talon.pay_bill` | Marchează factură plătită |
| `talon.refresh` | Refresh imediat toate datele |

## Dashboards

Exemple YAML în [`dashboards/`](dashboards/):

* [`talon_main.yaml`](dashboards/talon_main.yaml) — overview cu buget, cash/card, scadențe, atenționări
* [`talon_budget.yaml`](dashboards/talon_budget.yaml) — buget detaliat cu gauges + trend
* [`talon_shopping.yaml`](dashboards/talon_shopping.yaml) — listă cumpărături + butoane rapide
* [`talon_vehicles.yaml`](dashboards/talon_vehicles.yaml) — un card per vehicul cu toate scadențele
* [`talon_deadlines.yaml`](dashboards/talon_deadlines.yaml) — toate scadențele + restanțe + documente

Pentru import: copiezi conținutul YAML în Lovelace UI → ⋮ → Edit Dashboard → Raw configuration editor.

## Automatizări

Exemple în [`automations/`](automations/):

* [`budget_alerts.yaml`](automations/budget_alerts.yaml) — alerte buget scăzut, buget depășit, sumar zilnic
* [`deadline_alerts.yaml`](automations/deadline_alerts.yaml) — RCA/ITP/Rovinietă la 30/14/7 zile, document expiră, restanțe noi
* [`shopping_alerts.yaml`](automations/shopping_alerts.yaml) — listă la intrare în magazin, scan NFC pentru adăugare rapidă, alertă la 80% buget

## Conexiunea cu API-ul TALON

Integrarea folosește **REST API-ul TALON** prin HTTPS / HTTP cu autentificare
JWT. Detalii:

* **Login**: `POST /api/auth/login` cu `{email, password}` → primește
  `accessToken` (15 min) + `refreshToken` (365 zile).
* **Refresh automat**: la 401 de pe orice endpoint, clientul cere
  `POST /api/auth/refresh` cu refresh token-ul, primește pereche nouă, reia
  cererea originală. Tokenurile rotite sunt salvate înapoi în `config_entry.data`.
* **Coordinator**: la fiecare interval configurat (60s default), face GET pe
  toate endpoint-urile modulelor active într-un singur batch async.
* **Erori parțiale**: dacă un endpoint pică (timeout, 500), restul datelor
  continuă să fie populate; entitățile pentru modulul afectat rămân cu ultima
  valoare cunoscută.
* **Reconectare**: HA auto-retentă la pickup-ul următor.

Vezi [`examples/api_payloads.md`](examples/api_payloads.md) pentru exemple de
payload-uri brute.

## Troubleshooting

### „Cannot connect"
* Verifică URL-ul (fără `/api` la final).
* Pe Tailscale, asigură-te că HA și TALON sunt în același tailnet.
* Test rapid din consola HA: `curl http://<talon-url>/api/health` trebuie să
  întoarcă `{"status":"ok"}`.

### „Invalid auth"
* Email + parolă greșite.
* Dacă ai schimbat parola TALON, șterge integrarea și reconfigurează.

### Entitățile devin „Unavailable"
* Verifică log-urile HA: `grep talon /config/home-assistant.log`.
* Mărește `refresh_interval` dacă serverul e lent.
* Asigură-te că modulele dorite sunt activate în Options.

### Nu pot adăuga cheltuieli din HA
* Verifică că ai cel puțin o locuință în TALON.
* Selecteaz-o ca implicită din selector-ul `select.talon_locuinta_activa`.

## Roadmap

* [ ] Suport WebSocket pentru update-uri în timp real (acum doar polling)
* [ ] Senzor per BudgetCategory cu procent consumat (template-able)
* [ ] Tracker pentru atașamente noi pe vehicul
* [ ] Calendar entity (pentru afișarea evenimentelor în Calendar HA)
* [ ] Suport voice assist (Adaugă cumpărături prin Assist: „Adaugă lapte pe listă")
* [ ] Sensor cu lista celor mai recente 5 tranzacții
* [ ] Statistici lunare (history graph)

## Licență

[MIT](LICENSE)
