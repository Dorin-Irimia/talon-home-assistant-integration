# Pași necesari pe TALON (Jetson) înainte de a folosi integrarea HA

Integrarea Home Assistant folosește endpoint-uri noi pe backend-ul TALON
(pentru lista de cumpărături în special). Aceștia sunt pașii pe care
trebuie să-i faci pe Jetson după ce faci `git pull` cu ultimele modificări.

## 1. Pull modificările pe Jetson

```bash
ssh dorin@<jetson-ip>      # sau cum ai obișnuit să intri
cd ~/talon                 # sau path-ul tău spre repo
git pull
```

## 2. Aplică migrările Prisma noi

Sunt **migrări noi** introduse pentru:
* `Reminder.leadMinutes` — multi-select notificări pe reminder vehicul
* `HouseholdEvent.leadMinutes` — același pentru evenimente locuință
* `HouseholdBill.leadMinutes` — același pentru plăți recurente
* **`ShoppingItem`** — modelul nou pentru lista de cumpărături (folosit de
  integrarea HA + mobile + web)

```bash
cd backend
npx prisma migrate deploy
```

Ar trebui să vezi `4 migrations have been applied` (sau câte au fost de la
ultimul tău pull). Mesajul „All migrations have been successfully applied"
înseamnă OK.

## 3. Regenerează clientul Prisma

```bash
npx prisma generate
```

Asta e CRITIC — fără asta, procesul Node nu cunoaște modelul nou
`ShoppingItem` și API-ul va răspunde cu 500 la `/api/shopping-items`.

## 4. Repornește serverul

În funcție de cum îl ții pornit pe Jetson:

### Dacă folosești `systemd`

```bash
sudo systemctl restart talon-backend
# Verifică:
sudo systemctl status talon-backend
sudo journalctl -u talon-backend -n 50 --no-pager
```

### Dacă folosești `nohup`

```bash
# Găsește procesul vechi
ps aux | grep "node.*server.js" | grep -v grep
# Ucide-l:
pkill -f "node.*server.js"
# Pornește din nou (din folderul backend/):
cd ~/talon/backend
nohup node src/server.js > talon.log 2>&1 &
disown
# Verifică:
tail -f talon.log
```

### Dacă folosești `screen`

```bash
# Atașează la sesiunea existentă
screen -r talon
# În interiorul screen:
# Ctrl+C ca să oprești
# Apoi:
cd ~/talon/backend
node src/server.js
# Ctrl+A apoi D ca să detașezi
```

### Dacă folosești `pm2`

```bash
pm2 restart talon-backend
pm2 logs talon-backend
```

### Dacă pornești manual cu `node src/server.js`

Oprești cu `Ctrl+C` și pornești din nou.

## 5. Verifică că totul merge

```bash
# Health check
curl -s http://localhost:3002/api/health
# Așteaptă: {"status":"ok","time":"..."}

# Test endpoint nou pentru shopping (trebuie să întoarcă 401 fără token)
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3002/api/shopping-items
# Așteaptă: 401  (cere autentificare — OK!)
```

Dacă întoarce `404`, atunci ruta nu e înregistrată — verifică log-urile.

## 6. Testează autentificarea ca user

```bash
# Login (înlocuiește credențialele)
TOKEN=$(curl -s -X POST http://localhost:3002/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"dorinirimia40@yahoo.com","password":"YOUR_PASSWORD"}' \
  | jq -r .accessToken)

# Test list shopping items
curl -s http://localhost:3002/api/shopping-items \
  -H "Authorization: Bearer $TOKEN"
# Așteaptă: [] (listă goală, nu eroare)

# Test summary
curl -s http://localhost:3002/api/shopping-items/summary \
  -H "Authorization: Bearer $TOKEN"
# Așteaptă: {"totalItems":0, "plannedCount":0, ...}
```

## 7. Confirmă accesul de pe Home Assistant (Raspberry Pi)

De pe Raspberry Pi unde rulează HA:

```bash
# SSH în HA (cu add-on-ul Terminal & SSH)
curl -s http://<jetson-tailscale-ip>:3002/api/health
# Trebuie să întoarcă {"status":"ok",...}
```

Dacă **nu** ajunge până aici, problema e de **rețea** între HA și Jetson, nu
de integrare. Verifică:
* Ambele în același tailnet (`tailscale status` pe ambele).
* Firewall pe Jetson permite portul 3002.
* IP-ul Tailscale al Jetson-ului în config-ul integrării HA.

## Recovery — dacă ceva merge greșit

| Simptom | Acțiune |
|---|---|
| Server nu pornește după restart | `tail -50 talon.log` — caută erori de Prisma sau import |
| „Unknown argument leadMinutes" | `npx prisma generate` a fost ratat — rulează-l |
| 401 pe toate endpoint-urile | Verifică `JWT_SECRET` din `.env` |
| Migrarea pică | `npx prisma migrate status` să vezi unde s-a oprit |
| DB corupt | Restore din Supabase backups (Settings → Database → Backups) |

## Backup înainte de upgrade (recomandat)

```bash
# Dump local din DB Supabase
cd ~/talon/backend
pg_dump "$(grep '^DATABASE_URL=' .env | cut -d= -f2- | tr -d '"')" \
  --no-owner --no-acl \
  -f "backup-$(date +%Y%m%d-%H%M%S).sql"
```

Apoi continuă cu pașii de mai sus. Dacă ceva pică, restore cu:

```bash
psql "$(grep '^DATABASE_URL=' .env | cut -d= -f2- | tr -d '"')" \
  -f backup-YYYYMMDD-HHMMSS.sql
```

## Verificare finală în HA

După ce ai făcut toți pașii de mai sus pe Jetson:

1. În HA: **Settings → Devices & Services → TALON → CONFIGURE**.
2. Salvează (chiar dacă nu schimbi nimic) — forțează un reload + refresh.
3. Verifică `sensor.talon_cost_estimat_lista_cumparaturi` în Developer Tools → States.
4. Apelează serviciul din Developer Tools → Services:
   * Service: `talon.add_shopping_item`
   * Data:
     ```yaml
     name: Pâine
     quantity: 2
     estimated_price: 5
     category: Alimente
     ```
   * Click **CALL SERVICE**.
5. Verifică în aplicația mobile / web TALON că produsul apare pe listă.

Dacă totul merge → 🎉 integrarea e gata.
