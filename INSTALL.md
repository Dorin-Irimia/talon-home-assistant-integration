# Instalare TALON în Home Assistant

## 1. Instalare integrare

### Via HACS (recomandat)

1. Asigură-te că ai HACS instalat: https://hacs.xyz/docs/setup/download
2. HACS → meniul ⋮ → **Custom repositories**
3. Adaugă: `https://github.com/<your-org>/talon-home-assistant-integration`
   * Categorie: **Integration**
4. Caută „TALON" în lista de integrări → **Download**
5. **Restart Home Assistant**

### Manual

```bash
# pe serverul Home Assistant, în folderul /config
mkdir -p custom_components
cd custom_components
git clone https://github.com/<your-org>/talon-home-assistant-integration.git
cp -r talon-home-assistant-integration/custom_components/talon ./
# Restart Home Assistant
```

## 2. Configurare

1. **Settings → Devices & Services → + Add Integration**
2. Caută **TALON**
3. Introdu:
   * **Server URL** — URL-ul TALON (ex. `http://100.121.100.74:3002` pentru
     Tailscale local; `https://talon.example.ro` pentru public)
   * **Email** + **Parolă** ale contului tău TALON
4. Pasul 2: opțiuni
   * **Locuință implicită** — dacă ai mai multe, alege una
   * **Refresh interval** — implicit 60s
   * **Module active** — bifează ce vrei să vezi în HA (poți schimba ulterior)
5. **Finish** → entitățile apar imediat după primul refresh

## 3. Adăugare dashboards

În Lovelace UI:

1. Deschide dashboard-ul în care vrei să adaugi TALON
2. ⋮ → **Edit Dashboard** → ⋮ → **Raw configuration editor**
3. Adaugă o nouă view: copiază conținutul din [`dashboards/talon_main.yaml`](dashboards/talon_main.yaml)
4. Salvează

Repetă pentru `talon_budget.yaml`, `talon_shopping.yaml`, etc.

## 4. Adăugare automatizări

```bash
# editor-ul de fișiere File Editor / Studio Code Server
# deschide /config/automations.yaml
# adaugă conținutul fișierelor din automations/

cat /config/custom_components/talon/../automations/budget_alerts.yaml >> /config/automations.yaml
# (sau copy/paste manual)
```

Apoi **Settings → Automations & Scenes → Reload Automations**.

## 5. Verificare

* Settings → Devices & Services → TALON → trebuie să arate „Connected"
* Caută entități cu prefix `sensor.talon_` în Developer Tools → States
* Apasă pe `button.talon_refresh_date_talon` pentru un fresh fetch

## 6. Dezinstalare

* Settings → Devices & Services → TALON → ⋮ → **Delete**
* Dacă vrei să cureți și fișierele:
  ```bash
  rm -rf /config/custom_components/talon
  ```
* Restart HA

## Probleme

Vezi secțiunea [Troubleshooting](README.md#troubleshooting) din README.

## Update

Via HACS: vine notificarea automat. Click → Download → Restart HA.

Manual: re-clone + re-copy `custom_components/talon`.
