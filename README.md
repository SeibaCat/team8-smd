# FlexPay: flexible compensation for Spanish companies

Team 8 group project for **Software Management and Development** (IE University).

## Theme

In Spain, employees can receive part of their salary as benefits: a meal card, a transport pass, health insurance, childcare or training. Up to legal limits, that money is **not taxed**. An employee who earns €2,500 a month and puts €200 into benefits pays income tax on €2,300 only: the total salary stays the same and they take home more.

**FlexPay** lets a company:

- manage its employees and the benefits each one chooses;
- record what they spend on each benefit;
- calculate payroll with the tax savings applied;
- show a dashboard with how much each employee, each department and the whole company saves.

## Team, modules and shared jobs

| Member | GitHub | Module | Shared job |
|---|---|---|---|
| Nicolas Montero | [@SeibaCat](https://github.com/SeibaCat) | 6 · Savings & budgets report | Frontend layout and dashboard |
| Alifa Hasnanda | [@alifahasnanda](https://github.com/alifahasnanda) | 1 · Employees | README, architecture diagram, project board and code review rules |
| Pablo Chivite | [@pablochivite](https://github.com/pablochivite) | 5 · Payroll | Continuous integration (GitHub Actions) |
| Raul Gurdian | [@raulgurdian](https://github.com/raulgurdian) | 2 · Benefits catalogue | Database setup, shared rules and sample data |
| Eric Ulgen | [@ericgames234](https://github.com/ericgames234) | 4 · Benefit spending | Docker and configuration |
| Leonid Fedorov | [@leofedie](https://github.com/leofedie) | 3 · Benefit plans | Azure deployment |

## Modules

Each module has its own database table, API router under `/api/<module>/`, page in the frontend, tests, and at least one calculated result. **Every module can be built on its own**: it stores the inputs it needs and uses the shared rules below, so nobody waits for another member's code to build, test or merge their module.

| # | Module | Main entity | Calculated result (works alone) | Connects to (Milestone 3) | Issue |
|---|---|---|---|---|---|
| 1 | Employees | Employee (and user): name, department, gross annual salary | Total cost per employee: salary + employer social security (flat 30 %) | Every module uses its `employee_id` | #1 |
| 2 | Benefits catalogue | Benefit offered by the company: code, provider, monthly price | Tax-free and taxable part of a benefit for a given amount | Plans and Spending read the catalogue | #2 |
| 3 | Benefit plans | BenefitPlan: `employee_id`, benefit code, monthly amount | Check against the caps and the 30 % limit; amount moved out of the taxable salary | Payroll reads the plan total | #3 |
| 4 | Benefit spending | Transaction: `employee_id`, benefit code, date, merchant, amount | Split of spending into tax-free and taxable, per month | The dashboard reads the totals | #4 |
| 5 | Payroll | Payslip: `employee_id`, month, gross salary, flexible amount | Gross → taxable base → income tax → net pay | Salary from Employees, flexible amount from Plans | #5 |
| 6 | Savings & budgets report | SavingsScenario (salary, flexible amount) and DepartmentBudget | Tax with the plan vs without it; budget vs actual | The dashboard combines Employees, Plans, Spending and Payroll | #6 |

**Cross-module feature:** at Milestone 3, Payroll takes the salary from Employees and, from Benefit plans, the total of the employee's plan and its tax-free part (only that part comes off the taxable base), instead of the client typing them, and the dashboard combines all modules into the savings per employee, per department and for the whole company.

## Working independently

- **One folder, one router, one table per module.** You only edit your own module's files, so two people never change the same file.
- **Links are IDs.** Modules refer to an employee with an integer `employee_id` and to a benefit with its code: `meal`, `transport`, `health`, `childcare`, `training`. Foreign keys and calls between modules are added at Milestone 3, when the modules are put together; the copies a module keeps until then are replaced by the real data. A copy stays only where it records the past: a payslip keeps the salary and the flexible amount of its month, so it doesn't change when the employee's salary or plan changes later.
- **Shared rules in one place.** The values below go in a single shared `rules.py`, added in the first pull request of Milestone 2 (Raul). Every module imports them from there; nobody copies them.
- **Your own sample data.** Tests and pages use the module's own sample rows, so no module waits for another to be finished.
- **Money:** `Decimal` in Python, whole cents (or `NUMERIC`) in the database, never a float. **Dates:** ISO `YYYY-MM-DD`.

## Shared rules (simplified)

Tax-free limit of each benefit (Spanish IRPF, simplified for this project):

| Code | Benefit | Tax-free limit |
|---|---|---|
| `meal` | Meal card | €11 per working day (we assume 20 working days a month: €220) |
| `transport` | Public transport | €136.36 per month, €1,500 per year |
| `health` | Health insurance | €500 per insured person per year |
| `childcare` | Childcare | No limit |
| `training` | Job-related training | No limit |

All benefits together can't exceed **30 % of the gross annual salary**.

Income tax (IRPF), simplified: one national scale, no regions or personal allowances, applied to the yearly taxable base:

| Taxable base (€/year) | Rate |
|---|---|
| 0 – 12,450 | 19 % |
| 12,450 – 20,200 | 24 % |
| 20,200 – 35,200 | 30 % |
| 35,200 – 60,000 | 37 % |
| 60,000 – 300,000 | 45 % |
| over 300,000 | 47 % |

## Conventions

**Stack.** Python 3.12+, managed with `uv`; FastAPI; SQLAlchemy with SQLite
on a laptop and PostgreSQL in Docker Compose (set through a `DATABASE_URL`
environment variable); pytest; Ruff; Docker Compose with nginx.

**Layout.** One package per module under `src/flexpay/`:

| Module | Package | API route |
|---|---|---|
| Employees | `employees` | `/api/employees/` |
| Benefits catalogue | `catalogue` | `/api/catalogue/` |
| Benefit plans | `plans` | `/api/plans/` |
| Benefit spending | `spending` | `/api/spending/` |
| Payroll | `payroll` | `/api/payroll/` |
| Savings & budgets report | `savings` | `/api/savings/` |

Each package has `models.py` (the table), `schemas.py` (request and response)
and `router.py` (the endpoints). `main.py` includes every router. Shared code
lives in `database.py` and `rules.py` (owner: Raul).

**Money.** `Decimal` in Python; whole cents in the database (an integer column
named `*_cents`). Never float.

**Dates.** ISO `YYYY-MM-DD`.

**Endpoints.** `POST /api/<module>/` creates an item and `GET /api/<module>/`
lists items. Both read and write the database.

## Working in one repository

- `main` is protected: nobody pushes to it directly.
- One short-lived branch per task, named `feature/<module>` or `docs/<topic>`.
- Small pull requests. Each one needs **one approval from another member**
  before it is merged.
- Merge into `main` with a **merge commit**.
- Bring `main` into your branch often.
- Only edit your own module's files. Shared files (`database.py`, `rules.py`)
  go through their owner.
- Review other people's pull requests within 24 hours.

## Architecture

FlexPay is three services that run together with Docker Compose. The browser talks to one address: nginx serves the pages of `frontend/` and sends everything under `/api/` to the API, which is the only service that talks to the database.

```mermaid
flowchart LR
    browser["Browser"]

    subgraph compose["Docker Compose"]
        web["web<br/>nginx 1.29 image<br/>built from Dockerfile.web<br/>port 8080"]
        api["api<br/>FastAPI, Python 3.12<br/>port 8000"]
        db[("db<br/>PostgreSQL 18<br/>volume pgdata")]
    end

    browser -->|"pages: /, /employees/, /plans/ ..."| web
    browser -->|"/api/..."| web
    web -->|"/api/, /docs (API_UPSTREAM)"| api
    api -->|"SQLAlchemy"| db

    subgraph routers["API routers, one per module"]
        r1["/api/employees/"]
        r2["/api/catalogue/"]
        r3["/api/plans/"]
        r4["/api/payroll/"]
        r5["/api/spending/"]
        r6["/api/savings/"]
    end

    api --- routers
```

| Part | What it does |
|---|---|
| `web` | an nginx image built from `Dockerfile.web`: it contains the pages of `frontend/` and sends `/api/` and `/docs` to the API at the address in `API_UPSTREAM` (`http://api:8000` in Compose) |
| `api` | the FastAPI application: one router per module, all in one app; `/api/health` is used for health checks; the database is chosen by `DATABASE_URL`: SQLite (local), PostgreSQL (Compose) or Azure SQL Database (`mssql+pyodbc`) |
| `db` | one PostgreSQL database shared by all modules; its data survives `docker compose down` |

## Run everything with Docker

You need [Docker](https://docs.docker.com/get-started/get-docker/) with Compose
(Docker Desktop, or Docker Engine on Linux). From a fresh clone:

    cp .env.example .env         # once; then choose a password in .env
    docker compose up --build    # builds the API and web images and starts the three services

| Service | What it is | Address |
|---|---|---|
| `web` | an nginx image built from `Dockerfile.web`: the pages of `frontend/`, and `/api/` sent to the API | <http://localhost:8080> |
| `api` | the FastAPI application, built from the `Dockerfile` | <http://localhost:8000/docs> |
| `db` | PostgreSQL 18; its data is kept in the volume `pgdata` | only inside Compose |

The pages and the API share one address (`localhost:8080`), so the pages call
`/api/<module>/` without any CORS setting. The API waits until the database is
ready, creates the tables that don't exist yet, and the web service waits until
the API answers `/api/health`.

- `docker compose up --build` again after changing Python code, dependencies, `nginx.conf` or anything in `frontend/`: the pages are copied into the web image, so a change in `frontend/` is not seen until the image is rebuilt.
- `docker compose down` stops everything and keeps the data;
  `docker compose down -v` also deletes the database.
- `docker compose logs -f api` shows the API's log.

Settings come from environment variables (`src/flexpay/config.py`). Compose sets `DATABASE_URL` to PostgreSQL and `API_UPSTREAM` (the address nginx sends `/api/` to) to `http://api:8000`; without Docker `DATABASE_URL` is a SQLite file, and for Azure SQL it is a `mssql+pyodbc` URL. Secrets, like `POSTGRES_PASSWORD`, live only in `.env`, which is never committed; the Azure values live in the GitHub Actions secrets of the repository.

## Deployment on Azure

FlexPay runs in the Azure resource group `rg-smd-g8` (West Europe) as two Container Apps, each with its own public address, and an Azure SQL database. The images are built by GitHub Actions and pulled from the GitHub Container Registry.

| What | Address |
|---|---|
| Frontend | <https://flexpay-g8-web.wittycliff-bf941df2.westeurope.azurecontainerapps.io> |
| API documentation | <https://flexpay-g8-api.wittycliff-bf941df2.westeurope.azurecontainerapps.io/docs> |
| API health check | <https://flexpay-g8-api.wittycliff-bf941df2.westeurope.azurecontainerapps.io/api/health> |

```mermaid
flowchart LR
    user["Browser"] --> web

    subgraph azure["Azure: resource group rg-smd-g8 (West Europe)"]
        subgraph env["Container Apps environment flexpay-g8-env"]
            web["flexpay-g8-web<br/>nginx image, public address"]
            api["flexpay-g8-api<br/>FastAPI image, public address"]
        end
        db[("Azure SQL Database flexpay<br/>free serverless")]
        id["Managed identity smd-g8-github"]
    end

    web -->|"/api/ (API_UPSTREAM)"| api
    api -->|"mssql+pyodbc, ODBC Driver 18"| db

    repo["GitHub repository"] --> actions["GitHub Actions"]
    actions -->|"build and push the images"| ghcr["GitHub Container Registry<br/>ghcr.io/seibacat/team8-smd-api and -web"]
    actions -->|"OIDC login"| id
    ghcr -.->|"images"| web
    ghcr -.->|"images"| api
```

### Resources

The deployment is live since 14 December 2026.

| Resource | Name | What it does |
|---|---|---|
| Resource group | `rg-smd-g8` | holds everything below |
| SQL server | `sql-flexpay-g8-18166e9d` | the logical server of the database |
| SQL database | `flexpay` | the database of the API |
| Managed identity | `smd-g8-github` | lets GitHub Actions sign in to Azure without a password (OIDC, for the branch `main`) |
| Container Apps environment | `flexpay-g8-env` | runs the two Container Apps |
| Container App | `flexpay-g8-api` | the FastAPI image, port 8000, with a public address |
| Container App | `flexpay-g8-web` | the nginx image, port 80, with a public address |

Each Container App has 0.25 vCPU and 0.5 GiB of memory, and between 0 and 1 replicas.

### How it is deployed

- **Images:** when the code changes on `main`, the workflow `publish-images.yml` builds the API image (`Dockerfile`) and the web image (`Dockerfile.web`) and pushes them to `ghcr.io/seibacat/team8-smd-api` and `ghcr.io/seibacat/team8-smd-web`, with the tags `latest` and `sha-<commit>`. Both packages are public.
- **Deployment:** the workflow `deploy-azure.yml` is started by hand (Actions, "Deploy FlexPay to Azure Container Apps", "Run workflow") with the full commit SHA of the published images and the confirmation `DEPLOY`. It creates or updates the two Container Apps, waits until both answer, and then tests Employees → Benefit plans → Payroll through the public frontend with temporary data, which it deletes. A merge to `main` publishes images but doesn't deploy them.
- **First deployment:** Azure needed more than 20 minutes to create the environment, and the workflow failed with `ManagedEnvironmentNotProvisioned` until it was ready. If that happens, wait and run the workflow again with the same SHA: it continues with what already exists.
- **Web to API:** the web image reads the address of the API from the variable `API_UPSTREAM`. In Azure it is `http://flexpay-g8-api`, the name of the API Container App inside the environment.
- **Database:** the API chooses its database from `DATABASE_URL`; in Azure it is a `mssql+pyodbc` URL to the database above.
- **Secrets:** no secret is in the repository. The repository has the GitHub Actions secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` and `AZURE_SQL_DATABASE_URL`. The connection string is kept as the secret `database-url` of the API Container App.
- **Database access:** the firewall of the SQL server lets in connections from Azure services (rule `AllowAllWindowsAzureIps`), also from other customers of Azure, so the password is what protects the database. A production system would use a private network.
- **Cold start:** the Container Apps scale to zero and the serverless database pauses when nobody uses them, so the first request after a pause is slow. Open a page a few minutes before a demo.

### Cost

We could not read the real cost of the resource group in the Azure portal: Cost analysis returns "Customer does not have the privilege to see the cost", because the subscription belongs to the university. The costs below come from the configuration of each resource, not from an invoice.

| Resource | Cost |
|---|---|
| Azure SQL Database `flexpay` | Free offer, General Purpose serverless (Gen5, 2 vCores). €0 within the free monthly vCore seconds (98,505 remaining on 14 December, 13:54). Overage billing is disabled, so there are no extra charges. |
| Managed identity `smd-g8-github` | no extra cost, according to the Microsoft Learn page on managed identities |
| Container Apps (`flexpay-g8-api`, `flexpay-g8-web`) | Consumption plan: no usage charge while an app is scaled to zero. Each month the [free grant](https://learn.microsoft.com/en-us/azure/container-apps/billing) covers 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests: about 100 hours with both apps running. The grant is per subscription, so it is shared with whatever else runs in the university's subscription. |
| GitHub Container Registry | no charge for container images at the moment, according to the GitHub Docs page on billing for GitHub Packages. Both packages are public. |

### Cleanup after the course

1. Delete the two Container Apps and the environment `flexpay-g8-env`.
2. Delete the firewall rule `AllowAllWindowsAzureIps`, and then the database and the SQL server.
3. Delete the managed identity `smd-g8-github` and the Azure secrets and variables of the repository.
4. Delete the two packages from the GitHub Container Registry.

## How to run the API without Docker

You need [uv](https://docs.astral.sh/uv/getting-started/installation/). From the
root of the repository:

    uv sync                                   # Python 3.12 and the dependencies
    uv run fastapi dev src/flexpay/main.py    # the API, restarted on every change

The API runs at <http://127.0.0.1:8000>, and its interactive documentation, where
you can try every endpoint, at <http://127.0.0.1:8000/docs>. When it starts, it
creates the tables that don't exist yet in `flexpay.db` (SQLite, not committed).

To change a setting, copy `.env.example` to `.env`, edit it, and start the API
with `uv run --env-file .env fastapi dev src/flexpay/main.py`.

Before opening a pull request:

    uv run ruff format .    # formats the code
    uv run ruff check .     # the linter
    uv run pytest           # the tests

### Layout

    src/flexpay/
        main.py          the FastAPI application: includes the router of every module
        config.py        settings from environment variables (Eric)
        database.py      engine, Base, Money, SessionDep (Raul)
        rules.py         the shared rules above (Raul, first PR of Milestone 2)
        employees/  catalogue/  plans/  spending/  payroll/  savings/
            models.py    the module's table
            schemas.py   what its API receives and returns
            router.py    its endpoints, under /api/<module>/
    tests/
        conftest.py      fixtures: an empty database in memory, an API client on it
        test_<module>.py the tests of each module
    Dockerfile           the image of the API, with the ODBC driver for Azure SQL (Eric, Leo)
    Dockerfile.web       the image of the web service: the pages and nginx.conf (Leo)
    compose.yaml         the services web, api and db (Eric)
    nginx.conf           template of the web service: pages, and /api/ sent to API_UPSTREAM (Eric)
    .github/workflows/   ci.yml (ruff and tests), publish-images.yml (container images),
                         deploy-azure.yml (Azure deployment), azure-oidc-smoke.yml (Azure login test)

### Adding your module

Every module already has its package, and `main.py` already includes its router,
so you only edit the files of your own package and add `tests/test_<module>.py`:

1. `git switch main && git pull && git switch -c feature/<module>`
2. `models.py`: your main entity, a class that inherits `Base`. Money is a `Money`
   column named `<name>_cents`:
   `amount: Mapped[Decimal] = mapped_column("amount_cents", Money)`.
3. `schemas.py`: `<Entity>In`, what `POST` receives and validates, and
   `<Entity>Out`, what the API returns, with the `id`.
4. `router.py`: `POST /` creates a row, `GET /` lists them, both with a
   `session: SessionDep` parameter.
5. Run the three commands above, push the branch and open a pull request to `main`.

The Benefit spending module (`src/flexpay/spending/`) is the worked example.

## Web frontend

Plain HTML and JavaScript in `frontend/`, one folder per module page, served on the
same address as the API: the pages call `/api/<module>/` directly, so in Docker
Compose the web service must send `/api/` to the API container.

    frontend/
        index.html  dashboard.js   the dashboard (the cross-module feature)
        shell.js    shell.css      the navigation bar of every page
        common.css                 the shared look of the dashboard and Savings pages
        employees/  plans/  savings/  spending/  ...   one page per module

**Adding your page to the navigation** (owner: Nicolas, frontend shell and dashboard):
add one line to `PAGES` in `frontend/shell.js`, and load the shell in your page's `<head>`:

    <script src="/shell.js" defer></script>

**The dashboard** (`/`) reads `GET /api/savings/dashboard?year=YYYY`, which combines
Employees (salary, department), Benefit plans (the yearly amount and its tax-free part),
Benefit spending (what was spent that year) and Payroll (net pay of that year's payslips):
the income tax saved per employee, per department and for the whole company, and each
department's benefit budget against what its plans add up to.

**Savings & budgets** (`/savings/`, module 6):

| Endpoint | What it does |
|---|---|
| `POST/GET /api/savings/`, `GET/PUT/DELETE /api/savings/{id}` | savings scenarios ("what if" an employee took this much as benefits); without a salary, the employee's salary from Employees is used |
| `GET /api/savings/{id}/result` | the calculated result: income tax without the plan and with it, and the saving (never more than the 30 % cap is tax free) |
| `GET /api/savings/employees/{employee_id}` | the real saving of an employee, from their salary and the tax-free part of their benefit plan |
| `POST/GET /api/savings/budgets/`, `PUT/DELETE /api/savings/budgets/{id}` | the yearly benefit budget of each department (one per department and year) |
| `GET /api/savings/dashboard` | the dashboard above |

**Benefit spending** (`/spending/`, module 4):

| Endpoint | What it does |
|---|---|
| `POST/GET /api/spending/`, `GET/PUT/DELETE /api/spending/{id}` | purchases paid with a benefit; the employee must exist in Employees. The list can be filtered by `employee_id`, `benefit` and `year` |
| `GET /api/spending/employees/{employee_id}/split?year=YYYY` | the calculated result: what the employee spent, month by month, split into tax-free and taxable. A benefit is tax free up to its monthly limit while its yearly limit lasts (transport: €136.36 a month, €1,500 a year) |

**Payroll** (`/payroll/`, module 5): make a payslip by choosing an employee and a month.
The page lists the payslips, filtered by employee or month, and shows how each one is
calculated: gross salary, what is paid as benefits, taxable base, income tax and net pay.

| Endpoint | What it does |
|---|---|
| `POST/GET /api/payroll/`, `GET/PUT/DELETE /api/payroll/{id}` | payslips: the client sends only `employee_id` and `month`; the salary comes from Employees and the plan's total and tax-free part from Benefit plans, as they are when the payslip is made or updated (422 if the employee doesn't exist or the plan is over the 30 % cap, 409 for a second payslip in the same month) |


## Project board

Tasks are GitHub issues on the [Team 8 board](https://github.com/users/SeibaCat/projects/1), one issue per module with each being assigned to its owner. The board has the columns Todo, In Progress and Done: an issue moves to In Progress when its branch is opened and to Done when its pull request is merged. Each milestone also has an issue with the checklist of what is left, for example the Milestone 4 issue for the Azure deployment.
