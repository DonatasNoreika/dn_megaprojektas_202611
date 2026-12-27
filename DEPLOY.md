# Įkėlimas į PythonAnywhere (https://donoras.pythonanywhere.com/)

## Kaip veikia nustatymai

`config/settings.py` nustatymus skaito iš **`.env`** failo projekto šaknyje (jis į git'ą neįtraukiamas):

| Kur | `.env` turinys |
|---|---|
| Jūsų kompiuteris | `DJANGO_DEBUG=1` (jau sukurtas) |
| PythonAnywhere | `DJANGO_DEBUG=0` ir `DJANGO_SECRET_KEY=…` – paruoštas faile **`.env.pythonanywhere`** |

Jei `.env` nėra, `DEBUG` būna **išjungtas**, o be `DJANGO_SECRET_KEY` serveris tiesiog nepasileidžia
(geriau klaida nei nesaugus režimas). Pavyzdys – `.env.example`.

## Pirmas įkėlimas

1. **Kodas.** PythonAnywhere → *Consoles* → *Bash*:
   ```bash
   git clone <jūsų-repozitorijos-adresas> dn_megaprojektas
   ```
   (arba įkelkite ZIP per *Files* ir išarchyvuokite).

2. **Virtuali aplinka** (tame pačiame Bash):
   ```bash
   mkvirtualenv --python=python3.13 megaprojektas
   cd ~/dn_megaprojektas
   pip install -r requirements.txt
   ```
   Pasirinkite naujausią PythonAnywhere siūlomą Python versiją.

3. **`.env` failas.** *Files* skiltyje atidarykite `/home/donoras/dn_megaprojektas/`, įkelkite
   **`.env.pythonanywhere`** ir pervadinkite į **`.env`**.

4. **Duomenų bazė ir statiniai failai:**
   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py createsuperuser
   ```
   Duomenų bazė serveryje bus tuščia (`db.sqlite3` į git'ą neįtraukiamas). Savo duomenis perkelsite
   per **👤 → Duomenų eksportas / importas**: kompiuteryje eksportuokite `.sqlite` + `.zip`, serveryje importuokite.

5. **Web programa.** *Web* → *Add a new web app* → *Manual configuration* → ta pati Python versija. Tada:
   - **Source code:** `/home/donoras/dn_megaprojektas`
   - **Virtualenv:** `/home/donoras/.virtualenvs/megaprojektas`
   - **WSGI configuration file** – ištrinkite visą turinį ir įrašykite:
     ```python
     import os
     import sys

     path = "/home/donoras/dn_megaprojektas"
     if path not in sys.path:
         sys.path.insert(0, path)

     os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"

     from django.core.wsgi import get_wsgi_application
     application = get_wsgi_application()
     ```
   - **Static files** (išjungus DEBUG, Django pats jų nebeatiduoda):

     | URL | Directory |
     |---|---|
     | `/static/` | `/home/donoras/dn_megaprojektas/staticfiles` |
     | `/media/` | `/home/donoras/dn_megaprojektas/media` |

   - **Security** → **Force HTTPS: Enabled**.
   - Spauskite **Reload**.

6. **Patikrinimas:**
   ```bash
   python manage.py check --deploy
   ```
   Ir naršyklėje: https://donoras.pythonanywhere.com/ ,
   https://donoras.pythonanywhere.com/manifest.webmanifest ,
   https://donoras.pythonanywhere.com/.well-known/assetlinks.json .
   Tada galima kurti APK – žr. `mobile_app/README.md`.

## Atnaujinimas

```bash
cd ~/dn_megaprojektas
git pull
workon megaprojektas
python manage.py migrate
python manage.py collectstatic --noinput
```
ir *Web* → **Reload**.

## Administravimas (/admin/) be dizaino arba nesimato nuotraukų

Serveryje paleiskite (projekto aplanke, su `workon megaprojektas`):

```bash
python manage.py collectstatic --noinput
python manage.py deploy_info
```

`deploy_info` parodo **tikslius** kelius, kuriuos reikia įrašyti *Web* → **Static files**
(`/static/` → `…/staticfiles`, `/media/` → `…/media`), ir patikrina, ar `staticfiles/admin/css/base.css` yra.
Dažniausia klaida – kitas projekto aplanko vardas (pvz. `dn_megaprojektas_202611`, jei klonuota be vardo)
arba kelias į `static` vietoj `staticfiles`. Pakeitus – **Reload**.

Patikrinimas naršyklėje: https://donoras.pythonanywhere.com/static/admin/css/base.css turi rodyti CSS, ne 404.

Jei susiejimas nesukonfigūruotas, failus atiduoda pats Django (atsarginis variantas, `DJANGO_SERVE_FILES_FALLBACK`,
numatytai įjungtas) – veikia, bet lėčiau. Teisingai nustačius *Static files*, juos atiduoda PythonAnywhere.

## Registracija su kvietimo kodu

Registruotis galima tik įvedus kvietimo kodą. Nustatoma `.env` faile:

```
DJANGO_REGISTRATION_CODE_REQUIRED=1    # 0 – registracija be kodo
DJANGO_REGISTRATION_CODE=XXXX-XXXX-XXXX
```

Kodas tikrinamas neatsižvelgiant į raidžių dydį ir tarpus. Jei kodas privalomas, bet nenurodytas, registracija
uždaryta. Pakeitus `.env` serveryje – *Web* → **Reload**.

## Pastabos

- **Vieta diske.** Nemokamas PythonAnywhere planas turi nedaug vietos (apie 512 MB) – dideli WAV failai ją greitai užpildys.
- **HSTS.** Kai įsitikinsite, kad HTTPS veikia gerai, `.env` galite pridėti `DJANGO_SECURE_HSTS_SECONDS=31536000`
  (`check --deploy` tada nebeįspės). Iš pradžių paliekama išjungta, nes klaidingai įjungto HSTS greitai atšaukti negalima.
- **Slaptas raktas** turi būti tik serverio `.env` faile. Senasis raktas yra git istorijoje, todėl serveryje naudojamas naujas.
