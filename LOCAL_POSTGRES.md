# Vellora: Local PostgreSQL on Windows

This guide runs Vellora against PostgreSQL installed on your Windows laptop. It does not change the Render deployment. Render remains available when your laptop is off; the laptop database is for local development and data work.

## 1. Install PostgreSQL

1. Install a supported PostgreSQL release for Windows using the official PostgreSQL Windows installer: https://www.postgresql.org/download/windows/
2. During setup, keep the default port `5432` and remember the password you set for the `postgres` administrator.
3. Install pgAdmin if offered; it makes creating the local database straightforward.
4. Open PowerShell and check that PostgreSQL's command-line tools are available:
   `psql --version`
   If Windows cannot find `psql`, add the PostgreSQL `bin` directory (usually `C:\Program Files\PostgreSQL\<version>\bin`) to your PATH, then reopen PowerShell.

## 2. Create a dedicated Vellora database user and database

Open pgAdmin, connect to your local server, open **Tools → Query Tool** on the `postgres` database, and run the following SQL after replacing the example password with a strong password of your own:

```sql
CREATE ROLE vellora_local LOGIN PASSWORD 'REPLACE_WITH_A_LONG_RANDOM_PASSWORD';
CREATE DATABASE vellora_local OWNER vellora_local;
```

Run these statements once only. Do not use the PostgreSQL `postgres` superuser account from the Flask application.

## 3. Prepare the Python environment

From the Vellora repository folder in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, run this for the current terminal only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

The project already includes `psycopg2-binary` and Flask-Migrate.

## 4. Start Vellora using the local PostgreSQL database

Run:

```powershell
.\scripts\start_local_postgres.ps1
```

The script asks for the database password without echoing it, creates a stable development secret under your Windows user profile if one does not already exist, sets the connection string only for that PowerShell process, applies existing migrations, and starts Flask on http://127.0.0.1:5000.

The script does not create, delete, or overwrite a database. The database and role must already exist from step 2.

## 5. Back up and restore

Create a compressed PostgreSQL backup:

```powershell
.\scripts\backup_local_postgres.ps1
```

Backups are written outside the Git repository to `%USERPROFILE%\VelloraBackups`. Keep a second copy on an external drive or another secure location; a backup on the same laptop is not protection against laptop failure.

To restore, first make sure the dump is the one you intend to use:

```powershell
.\scripts\restore_local_postgres.ps1 -BackupFile "$env:USERPROFILE\VelloraBackups\vellora_YYYYMMDD_HHMMSS.dump"
```

The restore script requires you to type `RESTORE` and replaces objects in the target Vellora database. It is destructive. Do not restore over a database containing newer data unless you have separately backed it up.

## Important boundaries

- This local database is available only while the laptop and PostgreSQL service are running.
- The public Render website continues to use its own configured database; local changes do not automatically sync to Render.
- Do not point the public Render service at `localhost`: localhost on Render means the Render container, not your laptop.
- Do not commit database passwords, secret keys, database dumps, or local environment files.
- Before switching the live website to a permanent database, plan and perform a deliberate data migration and a tested restore.
