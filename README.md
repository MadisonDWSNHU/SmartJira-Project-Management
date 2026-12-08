# SmartJira Project Management

**Track project progress, task dependencies, and sync schedules using local mock Jira data.**

![Nuxt frontend](https://img.shields.io/badge/Frontend-Nuxt-00DC82)
![FastAPI backend](https://img.shields.io/badge/Backend-FastAPI-009688)
![PostgreSQL database](https://img.shields.io/badge/Database-PostgreSQL-4169E1)

![SmartJira portfolio overview with project status, assignees, and trend charts](docs/screenshots/overview.png)

SmartJira pairs a Nuxt dashboard with a FastAPI service that syncs synthetic Jira projects into PostgreSQL. The bundled fixture includes seven projects and 644 issues with task hierarchies, dependencies, and status changes.

## Table of contents

- [Features](#features)
- [Getting started](#getting-started)
  - [1. Start PostgreSQL in Docker](#1-start-postgresql-in-docker)
  - [2. Set up the API and create the tables](#2-set-up-the-api-and-create-the-tables)
    - [Configure the API environment](#configure-the-api-environment)
    - [Create the tables and load demo data](#create-the-tables-and-load-demo-data)
  - [3. Run the backend in the VS Code debugger](#3-run-the-backend-in-the-vs-code-debugger)
    - [Run the scheduler daemon](#run-the-scheduler-daemon)
  - [4. Run the frontend](#4-run-the-frontend)
- [Screenshots](#screenshots)
- [Project layout](#project-layout)

## Features

- **Portfolio overview** with project health, assignee summaries, and completion and duration trends.
- **Project dashboard** with a burnup chart, task status counts, and task-weight comparisons.
- **Task explorer** with searchable issue hierarchies, progress since the last sync, and CSV, text, and PDF exports.
- **T Minus timeline** with a go-live countdown, baselines, milestones, and dependency links.
- **Sync configuration** with manual imports, recurring schedules, and project selections for the portfolio charts.

## Getting started

These commands use **Windows PowerShell**. Install Git, Docker Desktop with Linux containers, Python 3.11, and Node.js 24.11 or newer in the 24.x LTS series. For debugging, install VS Code with Microsoft's Python and Python Debugger extensions. [Docker Desktop setup](https://docs.docker.com/desktop/setup/install/windows-install/) · [Python debugging in VS Code](https://code.visualstudio.com/docs/python/debugging)

Clone the repository.

~~~powershell
git clone https://github.com/MadisonDWSNHU/SmartJira-Project-Management.git
Set-Location .\SmartJira-Project-Management
~~~

### 1. Start PostgreSQL in Docker

Open Docker Desktop and run this once to create a local database named `smartjira`, a database user named `smartjira`, and a persistent Docker volume. The command publishes PostgreSQL on host port `5433` so it can coexist with a local installation on `5432`. [Official PostgreSQL image](https://hub.docker.com/_/postgres) · [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)

~~~powershell
$dbPassword = Read-Host 'Choose a password for the local SmartJira database'

docker volume create smartjira-pgdata

$dockerArgs = @(
    '--detach'
    '--name', 'smartjira-postgres'
    '--publish', '127.0.0.1:5433:5432'
    '--mount', 'type=volume,source=smartjira-pgdata,target=/var/lib/postgresql/data'
    '--env', 'POSTGRES_DB=smartjira'
    '--env', 'POSTGRES_USER=smartjira'
    '--env', "POSTGRES_PASSWORD=$dbPassword"
    'postgres:16'
)
docker run @dockerArgs
~~~

Check that PostgreSQL is ready.

~~~powershell
docker exec smartjira-postgres pg_isready -h 127.0.0.1 -U smartjira -d smartjira
~~~

On later visits, run `docker start smartjira-postgres`. Use `docker stop smartjira-postgres` when you're done. The named volume keeps the database across container restarts.

### 2. Set up the API and create the tables

From the repository root, create a virtual environment in the API folder and install the Python dependencies.

~~~powershell
Set-Location .\SmartJira-API
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
~~~

#### Configure the API environment

Create `SmartJira-API/.env` from this example. Set `DB_PASS` to the password you chose for PostgreSQL. Use the generated value for `SECRET_KEY`, then run the same PowerShell command again for a separate `DAEMON_API_KEY`. Keep `.env` and its credentials out of Git.

~~~dotenv
# PostgreSQL
DB_HOST=127.0.0.1
DB_PORT=5433
DB_NAME=smartjira
DB_USER=smartjira
DB_PASS="replace_with_your_local_database_password"

# Scheduler daemon and API
DAEMON_API_KEY=replace_with_your_generated_daemon_key
DAEMON_PORT=50051
PORT_TO_RUN=8000
FRONTEND_URL=http://localhost:3000

# Authentication
SECRET_KEY=replace_with_your_generated_jwt_secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_MINUTES=30
RESET_TOKEN_EXPIRY_MINUTES=10
LOGIN_WINDOW_SECONDS=900
LOGIN_IP_LIMIT=30
LOGIN_ACCOUNT_LIMIT=10
AUTH_COOKIE_SECURE=false
AUTH_COOKIE_SAMESITE=lax
AUTH_COOKIE_DOMAIN=
COOKIE_SECURE=false

# Gmail SMTP for password reset email
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your.name@gmail.com
SMTP_PASS=replace_with_your_google_app_password
FROM_EMAIL="SmartJira <your.name@gmail.com>"
~~~

If you already have a separate local PostgreSQL database, use its host, port, database name, and credentials instead of the Docker values. Give that role permission to create tables in the database.

**Authentication.** `SECRET_KEY` signs access tokens. The sample sets access and refresh token lifetimes to 30 minutes and password-reset codes to 10 minutes. The login limits allow 30 attempts per IP and 10 per account within a 900-second window. The frontend currently stores tokens in browser local storage. The cookie variables are available in the API configuration, and `COOKIE_SECURE` is a fallback for `AUTH_COOKIE_SECURE`.

**SMTP.** Enable 2-Step Verification on your Google Account and create an app password. Put your full Gmail address in `SMTP_USER` and the app password in `SMTP_PASS`. Use the same address in `FROM_EMAIL`. The API connects to `smtp.gmail.com` on port `587` using STARTTLS. If you only need to sign in and explore the demo, you can omit the SMTP settings. To check email delivery after restarting the backend, use **Reset Password** with a registered email address. [Google app passwords](https://support.google.com/accounts/answer/185833) ? [Gmail SMTP settings](https://support.google.com/mail/answer/7104828)

#### Create the tables and load demo data

With PostgreSQL running, use the same API terminal to create all 14 application tables in the database configured in your local `.env` file.

~~~powershell
.\.venv\Scripts\python.exe -m app.database.setup
~~~

The setup command creates missing tables and can be run again without clearing existing rows. The API also runs this setup at startup.

To populate the project dashboards and task lists with demo data, run a sync against the [mock Jira fixture](SmartJira-API/testing/mock_jira.json).

~~~powershell
.\.venv\Scripts\python.exe -m app.main --mode sync
~~~

### 3. Run the backend in the VS Code debugger

1. Open the **repository root** in VS Code using **File → Open Folder**. You should see both `SmartJira-API` and `SmartJira-UI`.
2. Create a folder named `.vscode` at the repository root. In it, create `launch.json` with the configuration below.
3. Press **Ctrl+Shift+D**, select **Run FastAPI App**, then click the green triangle or press **F5**.
4. Once the API starts, open [Swagger UI](http://localhost:8000/docs). [VS Code launch configurations](https://code.visualstudio.com/docs/debugtest/debugging-configuration)

~~~json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Run FastAPI App",
      "type": "debugpy",
      "request": "launch",
      "module": "app.main",
      "cwd": "${workspaceFolder}/SmartJira-API",
      "python": "${workspaceFolder}/SmartJira-API/.venv/Scripts/python.exe",
      "console": "integratedTerminal",
      "justMyCode": true
    }
  ]
}
~~~

If you prefer to open **`SmartJira-API`** directly in VS Code, put `launch.json` in that folder's `.vscode` directory. Set `cwd` to `${workspaceFolder}` and `python` to `${workspaceFolder}/.venv/Scripts/python.exe`.

You can also start the API from a PowerShell terminal in `SmartJira-API`.

~~~powershell
.\.venv\Scripts\python.exe -m app.main
~~~

#### Run the scheduler daemon

Start the backend with **Run FastAPI App**. The API starts the scheduler daemon automatically on `127.0.0.1:50051` and restores saved schedules from PostgreSQL. In the frontend, use **Sync Configs** to create or edit a project's sync schedule.

To run the daemon in its own PowerShell terminal, start it before the API. From `SmartJira-API`, run the following command and keep the terminal open.

~~~powershell
.\.venv\Scripts\python.exe -m app.scheduler_daemon.schedule_daemon
~~~

The API uses the daemon already listening on `DAEMON_PORT`. Both processes read the same `.env`. Scheduled jobs call the API on `PORT_TO_RUN` using `DAEMON_API_KEY`. Restart both processes after changing these settings.

### 4. Run the frontend

Keep the API running. Open a second PowerShell terminal at the repository root and start the Nuxt development server. [Nuxt development setup](https://nuxt.com/docs/4.x/getting-started/installation) · [npm clean installs](https://docs.npmjs.com/cli/commands/npm-ci/)

~~~powershell
Set-Location .\SmartJira-UI
npm.cmd ci
npm.cmd run dev -- --host localhost --port 3000
~~~

Open [SmartJira](http://localhost:3000), choose **Sign up now**, and create a local demo account. Self-registration grants the Admin role in this project. Open **Overview** to browse synced projects or **Sync Configs** to refresh the data and manage schedules. The checkboxes in **Sync Configs** control which projects contribute to the average charts. Those charts build history as sync snapshots are recorded.

The frontend uses `http://localhost:8000` by default. If you run the API on another port, set `NUXT_PUBLIC_API_BASE` in `SmartJira-UI/.env` and restart Nuxt. If you change the frontend's origin, update `FRONTEND_URL` in `SmartJira-API/.env` to match and restart the API.

## Screenshots

Select a screenshot to view it at full size. The portfolio overview is shown at the top of this README.

<table>
  <tr>
    <td width="50%">
      <strong>Project overview</strong><br>
      <a href="docs/screenshots/project-overview.png"><img src="docs/screenshots/project-overview.png" alt="Project health, burnup chart, assignee counts, and task weights" width="100%"></a>
    </td>
    <td width="50%">
      <strong>Tasks</strong><br>
      <a href="docs/screenshots/tasks.png"><img src="docs/screenshots/tasks.png" alt="Searchable Jira task hierarchy with priorities, statuses, and progress" width="100%"></a>
    </td>
  </tr>
  <tr>
    <td>
      <strong>T Minus Gantt chart</strong><br>
      <a href="docs/screenshots/gantt-chart.png"><img src="docs/screenshots/gantt-chart.png" alt="T Minus timeline with milestones, baseline bars, and dependency links" width="100%"></a>
    </td>
    <td>
      <strong>Sync Configs</strong><br>
      <a href="docs/screenshots/sync-configs.png"><img src="docs/screenshots/sync-configs.png" alt="Mock Jira project sync schedules and manual sync controls" width="100%"></a>
    </td>
  </tr>
  <tr>
    <td>
      <strong>Sign-in page</strong><br>
      <a href="docs/screenshots/sign-in.png"><img src="docs/screenshots/sign-in.png" alt="SmartJira sign-in and registration screen" width="100%"></a>
    </td>
    <td></td>
  </tr>
</table>

## Project layout

| Folder | Includes |
| --- | --- |
| [SmartJira-API](SmartJira-API/) | FastAPI routes, database setup, scheduling, exports, and the mock Jira fixture |
| [SmartJira-UI](SmartJira-UI/) | Nuxt and Vue dashboard, task views, charts, and account controls |
| [docs/screenshots](docs/screenshots) | Screenshots used in this README |
