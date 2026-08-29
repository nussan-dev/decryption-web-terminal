# DECRYPT//CONFIG Web

Features:
- Terminal-style UI
- Existing decryptor modules remain separate/unchanged
- Per-session success/failure statistics only
- SQLite persistence
- User can retrieve only their own records
- Admin login/dashboard
- Admin can inspect/delete records, open structured per-record details, and copy analysis output
- Automatic retention cleanup (default 30 days)
- Success/failure statistics

## Install

```bash
python -m pip install -r requirements.txt
```

## Run

Set an admin password before exposing the service:

```bash
export DECRYPT_ADMIN_PASSWORD='use-a-long-random-password'
export DECRYPT_WEB_SECRET='use-another-long-random-secret'
python app.py
```

Open `http://127.0.0.1:8080`.

The app stores uploaded decrypt results in SQLite so the user can revisit their own result and the admin can investigate failures. For a public deployment, use HTTPS and a production WSGI server/reverse proxy. Do not use the default admin password.

## UI asset
The landing page uses a soft technical circuit-board hero image from Unsplash, with the product title overlaid for a compact modern layout. The image is used under the Unsplash License.

Image source: Brecht Corbeel, “A glowing green circuit board with a central processor.”

## Privacy and retention
Users do not see a recent-activity/history list. Each session only receives its own success/failure counters and the result of the current operation. Successful and failed attempts are stored server-side so the administrator can inspect and remove them. Uploaded source files are not stored. Records are automatically removed after the configured retention period (`DECRYPT_RETENTION_DAYS`, default 30 days).

## Local network access

The server binds to `0.0.0.0:8080`. Use the STB's LAN IP from another device:

```text
http://<STB-IP>:8080/
http://<STB-IP>:8080/admin
```

`127.0.0.1:8080` is only the local loopback address and does not need to be used by other devices.

## Decryptor integration

The web app uses the supplied `DECRYPTION_SCRIPTS` modules directly.
Supported automatic mappings:
- `.hc` → `HTTPCUSTOM`
- `.ehi` → `HTTPINJECTOR`
- `.ssc` → `SSCCUSTOM`
- `.npv` / `.npvt` → `NPVTUNNEL`
- Dark Tunnel content is detected automatically by the web app.

The decryptor algorithms are kept unchanged. Only visible output branding was changed to Nussan Dev.
