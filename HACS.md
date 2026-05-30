# Instalare prin HACS — Raspberry Pi (Home Assistant OS)

Ghid pas-cu-pas pentru a instala integrarea TALON pe Home Assistant care
rulează pe Raspberry Pi.

## Cerințe preliminare

* **Home Assistant** versiunea **2024.1** sau mai nouă (Raspberry Pi).
* **HACS** instalat — dacă nu îl ai încă, vezi secțiunea [Instalare HACS](#instalare-hacs-dac%C4%83-nu-este-deja-prezent).
* **Backend TALON** accesibil din rețeaua HA (același LAN, Tailscale, sau public).
* Datele de autentificare TALON (email + parolă).

## Adăugare ca Custom Repository în HACS

### Pasul 1 — Deschide HACS

În interfața Home Assistant:

1. Sidebar stânga → **HACS**
2. Tab **Integrations** (sau **Integrări**)
3. Click pe meniul ⋮ din colțul dreapta-sus → **Custom repositories**

### Pasul 2 — Adaugă repo-ul TALON

În fereastra care se deschide:

| Câmp | Valoare |
|---|---|
| **Repository** | `https://github.com/Dorin-Irimia/talon-home-assistant-integration` |
| **Category** | `Integration` |

Click **ADD**.

### Pasul 3 — Instalează integrarea

1. Închide fereastra de Custom repositories.
2. În lista de integrări HACS, caută **TALON**.
3. Click pe ea → **DOWNLOAD** → confirmă versiunea (cea mai recentă).
4. La final, HACS îți va cere să **restartezi Home Assistant**:
   * Settings → System → ⋮ → **Restart** → **Restart Home Assistant**.
   * Așteaptă ~30 secunde să repornească.

### Pasul 4 — Configurează integrarea

1. **Settings → Devices & Services → + ADD INTEGRATION**
2. Caută **TALON** → click.
3. Completează:
   * **URL server** — adresa TALON (ex. `http://100.121.100.74:3002` pentru Tailscale, sau `https://talon.dorinirimia.ro` pentru public).
   * **Email** — emailul contului tău TALON.
   * **Parolă** — parola TALON.
4. Click **SUBMIT**.
5. La pasul 2 (opțiuni):
   * **Locuință implicită** — alege dintre locuințele tale.
   * **Interval refresh** — implicit 60s (recomandat: 60-120s).
   * **Module active** — bifează ce vrei: Buget / Cumpărături / Vehicule / Documente / Evenimente / Plăți recurente / Reminder-e.
6. **Submit**.

În ~1 minut entitățile TALON apar în Settings → Devices & Services → TALON.

## Cum verifici că merge

* În **Developer Tools → States**, caută `sensor.talon_` — ar trebui să vezi >10 entități.
* `binary_sensor.talon_*` arată starea atenționărilor.
* `select.talon_locuinta_activa` — poți schimba locuința fără a re-configura.
* Apasă pe `button.talon_refresh_date_talon` pentru a forța refresh.

## Adaugă dashboard-urile

În Lovelace UI:

1. **Sidebar → Edit Dashboard** (creion sus-dreapta).
2. ⋮ → **Raw configuration editor**.
3. Adaugă o nouă **view** copiind conținutul din unul din fișierele:
   * `dashboards/talon_main.yaml` — overview
   * `dashboards/talon_budget.yaml` — buget detaliat
   * `dashboards/talon_shopping.yaml` — listă cumpărături
   * `dashboards/talon_vehicles.yaml` — vehicule (înlocuiește `REPLACE_WITH_VEHICLE_ID`)
   * `dashboards/talon_deadlines.yaml` — scadențe + restanțe
4. **Save**.

> Fișierele YAML sunt în repo, le poți descărca local și copia/paste.

## Adaugă automatizările

Două opțiuni:

**A) Prin UI** (recomandat dacă nu ai folosit `automations.yaml` direct):

1. Settings → Automations & Scenes → Blueprints → **Import** sau scrie manual din UI.

**B) Direct în `automations.yaml`** (mai rapid):

```bash
# SSH pe Home Assistant (de pe Raspberry Pi)
nano /config/automations.yaml
# Lipește conținutul din automations/budget_alerts.yaml, deadline_alerts.yaml, shopping_alerts.yaml
```

Apoi **Settings → Automations → Reload Automations**.

> **ATENȚIE**: în `deadline_alerts.yaml` trebuie să înlocuiești `sensor.talon_vehicul_b_123_abc_rca` cu numele real al vehiculului tău (vezi în Developer Tools → States).

## Update integrare

Când apare versiune nouă:

1. HACS îți afișează badge cu update disponibil.
2. Click pe TALON → **UPDATE**.
3. Restart Home Assistant.

## Dezinstalare

1. Settings → Devices & Services → TALON → ⋮ → **Delete**.
2. HACS → TALON → ⋮ → **Remove**.
3. Restart Home Assistant.

## Instalare HACS (dacă nu este deja prezent)

Pe Raspberry Pi cu HA OS:

```bash
# 1. SSH pe HA cu add-on-ul SSH & Web Terminal
# 2. Rulează:
wget -O - https://get.hacs.xyz | bash -
# 3. Restart Home Assistant
# 4. Settings → Devices & Services → + ADD INTEGRATION → caută "HACS"
# 5. Bifează toate categoriile + auth GitHub
```

Detalii: https://hacs.xyz/docs/setup/download

## Probleme comune

| Eroare | Cauză | Rezolvare |
|---|---|---|
| „Cannot connect" la config | URL greșit sau backend down | Test: `curl http://<url>:3002/api/health` |
| „Invalid auth" | Email/parolă greșite | Verifică contul TALON; resetează parola dacă e nevoie |
| Entități „Unavailable" | Backend pică intermitent | Mărește `refresh_interval` la 120s+ |
| Lista de cumpărături lipsește | Migrarea pe backend nu e aplicată | Rulează pe backend `npx prisma migrate deploy` |
| Restart HA blocat | HACS în mijloc de download | Așteaptă 2-3 min, apoi forțează reboot |

## Network considerations

* **Tailscale**: cel mai simplu. Instalează Tailscale pe Raspberry Pi + Jetson + telefon. URL TALON va fi IP-ul tailnet (`100.x.x.x`).
* **LAN local**: dacă HA și backend sunt în aceeași rețea (acasă), folosește IP-ul local al Jetson-ului (ex. `192.168.1.50`).
* **Public**: dacă ai TALON expus pe internet, folosește URL-ul public. **Obligatoriu** HTTPS.

## Securitate

* Parola TALON este folosită **doar** la primul login. HA salvează apoi `accessToken` + `refreshToken` în storage criptat.
* La logout din TALON din altă parte (mobile, web), tokenurile rămân valide până la expirarea naturală (refresh = 365 zile).
* Pentru maximă securitate, folosește un cont TALON dedicat pentru integrarea HA.
