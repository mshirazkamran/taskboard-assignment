# Jenkins CI/CD Assignment: Full Walkthrough and Explanation Guide

Author: M. Shiraz Kamran, FA23-BSE-077
App: **Study Board** (Flask + PostgreSQL task board), built, tested and deployed by Jenkins on your laptop.

Contents
1. [The big picture](#1-the-big-picture)
2. [Concepts you must be able to explain](#2-concepts-you-must-be-able-to-explain)
3. [What we did in the first lab (explanation only)](#3-what-we-did-in-the-first-lab-explanation-only)
4. [What changed for this assignment](#4-what-changed-for-this-assignment)
5. [The project files, one by one](#5-the-project-files-one-by-one)
6. [Part A: run every stage by hand first](#6-part-a-run-every-stage-by-hand-first)
7. [Part B: GitHub](#7-part-b-github)
8. [Part C: Jenkins setup](#8-part-c-jenkins-setup)
9. [Part D: the webhook](#9-part-d-the-webhook)
10. [Part E: run the pipeline (success and failure)](#10-part-e-run-the-pipeline-success-and-failure)
11. [Screenshot checklist for the report](#11-screenshot-checklist-for-the-report)
12. [If you had done this on EC2](#12-if-you-had-done-this-on-ec2)
13. [Exam questions you should be able to answer](#13-exam-questions-you-should-be-able-to-answer)
14. [Troubleshooting](#14-troubleshooting)
15. [What was verified and what was not](#15-what-was-verified-and-what-was-not)

---

## 1. The big picture

You push code to GitHub. GitHub tells Jenkins (webhook). Jenkins runs a **pipeline** with five stages. Every stage runs inside Docker containers, so nothing needs installing on the machine except Docker and Jenkins.

```
 git push ──▶ GitHub ──webhook──▶ Jenkins
                                    │
   1 Code Linting   ruff checks the code, report saved
   2 Code Build     install dependencies, compile, import check
   3 Deployment     web container + database container, health check on :8083
   4 Selenium       test image runs 5 browser tests, writes report.xml, archived
   5 Email          build number, status, URL + report.xml (on success AND failure)
```

The five stages match the marks split of the brief: linting 1.5, build 1.5, containerized deployment 2.5, Selenium 3.5, email 1.

## 2. Concepts you must be able to explain

**Continuous Integration (CI).** Every code change is automatically built and tested, so a bug is caught minutes after it is pushed. Stages 1, 2 and 4 are CI.

**Continuous Deployment/Delivery (CD).** Code that passes is automatically released. Stage 3 (deployment) is the CD part.

**Jenkins.** An automation server. It watches for a trigger, checks out your code and runs the steps in your `Jenkinsfile`.

**Declarative Pipeline.** The `Jenkinsfile` format with `pipeline { stages { stage { steps { } } } }`. It is "pipeline as code": the pipeline lives in Git next to the app.

**Webhook.** GitHub sends an HTTP POST to a URL you give it whenever something happens (a push). It replaces polling ("Jenkins, check every minute if anything changed") with a push notification, which is faster and wastes nothing.

**Linting.** A tool reads source code without running it and reports syntax errors, style violations and likely bugs. We use **Ruff**. It is a fast linter for Python (it replaces flake8, isort and others).

**Docker image vs container.** An image is a read-only template (the app and everything it needs). A container is a running instance of an image.

**Docker network and service names.** Containers on the same Docker network can reach each other by name. The web app connects to `db:5432`, never `localhost:5432`, because inside the web container `localhost` is the web container itself. This is the most common mistake in this assignment.

**Healthcheck and `--wait`.** The database takes a few seconds to accept connections. A healthcheck is a command Docker runs repeatedly (`pg_isready`). `docker compose up --wait` blocks until the containers report healthy, so the next stage never starts too early.

**Selenium.** Controls a real browser from code. Our tests drive headless Chrome that runs in its own `selenium/standalone-chrome` container, reached over the network at `http://selenium:4444` with `webdriver.Remote(...)`.

**JUnit XML.** A standard file format for test results. Jenkins understands it: the `junit` step turns `report.xml` into the "Tests" page and the trend graph. pytest writes it with `--junitxml=/reports/report.xml`.

**Build artifacts.** Files a build produced that Jenkins stores with the build record (`archiveArtifacts`). They stay downloadable after the workspace is cleaned.

**SMTP and Mailpit.** SMTP is the protocol mail servers speak. Mailpit is a fake SMTP server with a web inbox. It accepts any email and shows it on `http://localhost:8025`, so you can test email without a real account.

## 3. What we did in the first lab (explanation only)

**Goal:** a CI/CD pipeline for a static web page.

**The app.** A single `index.html` (heading, a "Click Me" button, a text box with Submit). No database.

**The Dockerfile.** Three lines: `FROM nginx:alpine`, `COPY index.html /usr/share/nginx/html/index.html`, `EXPOSE 80`. It packages the page into a web server image.

**docker-compose.yml.** Three services:
- `web`: the website image,
- `selenium`: a Chrome browser in a container (with a healthcheck so tests only start when it is ready),
- `test-agent`: a stock Maven image that mounted the `tests/` folder and ran `mvn clean test`.

**The tests.** Four Java JUnit 5 tests in `WebsiteTest.java` using `RemoteWebDriver`, covering title, heading, the button message and text submission. Maven's Surefire plugin wrote `TEST-WebsiteTest.xml` to `tests/target/surefire-reports/`.

**The Jenkinsfile.** Stages: Checkout, Package (`docker build`), Start Staging (remove old containers and `docker compose up -d web selenium`), Test (`docker compose run --rm test-agent`), Publish Results (`junit` step), Deploy (`docker run -d -p 8083:80 --name cicd-production`). Post action printed "Pipeline execution finished".

**How it ran.** Jenkins ran from `java -jar jenkins.war` on your laptop under your own user, which is why it could call `docker` directly. The job used "Pipeline script from SCM" pointing to your GitHub repo, and you started builds manually with **Build Now**. The sample report used `powershell 'wsl docker ...'` because it was written on Windows. On Linux it is just `sh 'docker ...'`.

**What it did not have:** no database, no linting, no webhook, no email, no test image of its own, no archived report.

## 4. What changed for this assignment

| | First lab | This assignment |
|---|---|---|
| App | Static Nginx page | Flask app **plus PostgreSQL** in a second container |
| Trigger | Build Now | **GitHub webhook** (`githubPush()`) |
| Lint | none | **Stage 1**: Ruff, report archived |
| Build | `docker build` only | **Stage 2**: install dependencies, compile, import check |
| Deploy | one container | **Stage 3**: web + db containers, network, health check, port 8083 |
| Tests | Java/Maven in a stock image with a mounted folder | **Stage 4**: Python/pytest in **its own image**, 5 tests |
| Report | Surefire XML | `report.xml`, published **and archived** |
| Email | none | **Stage 5**: status mail with `report.xml` attached, always |
| Where | Laptop | Laptop (the brief says EC2; see section 12 for the differences) |

## 5. The project files, one by one

```
lab-assign-3-taskboard/
├── app/main.py             Flask app + database code
├── app/templates/index.html  the page
├── app/static/style.css    the design
├── pyproject.toml, uv.lock   app dependencies (uv) + Ruff settings
├── Dockerfile              image for the web app
├── docker-compose.yml      db, web, selenium, tests
├── tests/
│   ├── Dockerfile          image for the Selenium tests
│   ├── conftest.py         starts a remote Chrome for each test
│   ├── test_taskboard.py   the 5 test cases
│   └── pyproject.toml, uv.lock   test dependencies
├── Jenkinsfile             the pipeline
└── sample-screenshots/     what the site and the email look like (headless Chrome)
```

**`app/main.py`.** `create_app()` is a factory: it creates the table (retrying up to 30 s while the DB starts) and registers routes `/` (list), `/add`, `/toggle/<id>`, `/delete/<id>` and `/health`. Every database call uses parameters (`%s`), so there is no SQL injection. The connection string comes from the `DATABASE_URL` environment variable.

**`Dockerfile` (web).** Copies `pyproject.toml` and `uv.lock` first and runs `uv sync --frozen --no-dev`, then copies the code. Dependencies change rarely, so Docker reuses that cached layer. It runs as the unprivileged user `nobody` and starts **gunicorn** (a production server) with `--preload`, so the table is created once before workers fork.

**`docker-compose.yml`.**
- `db`: `postgres:18` with `pg_isready` healthcheck.
- `web`: built from the Dockerfile, `DATABASE_URL=postgresql://taskboard:taskboard@db:5432/taskboard` (note `db` = service name), published as `8083:8000`, starts only when `db` is healthy.
- `selenium`: Chrome with a grid healthcheck.
- `tests`: has `profiles: ["test"]`, so it only runs when you ask for it with `docker compose --profile test run ...`. It gets `BASE_URL=http://web:8000` and `SELENIUM_URL=http://selenium:4444`, and mounts `./reports` as `/reports`.

**`tests/`.** `conftest.py` provides a `driver` fixture that opens a fresh headless Chrome for each test and quits it afterwards. Tests use unique task titles (a short random id), so reruns never clash. After a click the page reloads, so the tests use `WebDriverWait` to poll until the result appears (this fixed two real failures while building).

The five tests:
1. title and heading are correct, and the byline carries your name;
2. adding a task shows it in the list;
3. a task is still there after reloading (proves it is stored in PostgreSQL);
4. ticking a task marks it done;
5. removing a task deletes it.

**`uv`.** The `uv.lock` files pin exact dependency versions. `uv sync --frozen` installs exactly those and fails if the lock is out of date, which makes builds repeatable.

## 6. Part A: run every stage by hand first

Do this before touching Jenkins. If a stage fails here, Jenkins will fail the same way, and it is easier to debug in a terminal. Run everything from the project folder:

```bash
cd ~/coding-files/uni-code/PNDC/lab-assign-3-taskboard
```

(The commands use the same container flags Jenkins' Docker Pipeline plugin uses: your user id, the workspace mounted, and a writable `HOME`.)

**Stage 1: lint**
```bash
mkdir -p reports
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD":/w -w /w -e HOME=/w -e UV_CACHE_DIR=/w/.uv-cache \
  ghcr.io/astral-sh/uv:python3.14-bookworm-slim \
  sh -c 'uv run --frozen --only-dev ruff check app tests --output-format=full > reports/lint-report.txt; s=$?; cat reports/lint-report.txt; exit $s'
```
Expected: `All checks passed!`. 📸 Screenshot.

*See it fail (for the failure demo):* add a line longer than 100 characters, or `import os` that you never use, to `app/main.py` and rerun. Ruff prints the rule (`E501`, `F401`), the file, the line and an arrow pointing at the problem, and the command exits with 1. Remove your change afterwards.

**Stage 2: build**
```bash
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD":/w -w /w -e HOME=/w -e UV_CACHE_DIR=/w/.uv-cache \
  ghcr.io/astral-sh/uv:python3.14-bookworm-slim \
  sh -c 'uv sync --frozen --no-dev && uv run --frozen --no-dev python -m compileall -q app && uv run --frozen --no-dev python -c "import app.main; print(\"Build check OK\")"'
```
Expected: it lists the installed packages (`flask`, `gunicorn`, `psycopg`...) and prints `Build check OK`. 📸

**Stage 3: containerized deployment**
```bash
docker compose down -v --remove-orphans
docker compose up -d --build --wait db web
curl -fsS http://localhost:8083/health
docker compose ps
```
Expected: `{"status":"ok"}` and both `taskboard-db` and `taskboard-web` showing `(healthy)`. Open http://localhost:8083 and add a task. 📸 `docker compose ps` and the browser.

*Prove the app really talks to the database:*
```bash
docker compose exec db psql -U taskboard -d taskboard -c "SELECT id, title, done FROM tasks;"
```
📸 This is strong evidence for "the application can communicate with its Database Server".

**Stage 4: containerized Selenium testing**
```bash
mkdir -p reports && rm -f reports/report.xml
docker compose up -d --wait selenium
docker compose build tests
docker compose --profile test run --rm --user "$(id -u):$(id -g)" tests
```
Expected: five `PASSED` lines, `5 passed`, and `reports/report.xml` created. 📸 Then `ls -l reports/` and `head -c 600 reports/report.xml`. 📸

**Stage 5: email (Mailpit)**
```bash
docker run -d --name mailpit -p 8025:8025 -p 1025:1025 axllent/mailpit:v1.34.1
```
Open http://localhost:8025 (empty inbox). 📸 Jenkins will send mail to port **1025** (SMTP) and you read it on **8025** (web).

**Clean up when done**
```bash
docker compose --profile test down -v --remove-orphans
```

## 7. Part B: GitHub

You chose a new folder, so use a **new repository** (suggested name `jenkins-taskboard`).

1. On github.com create the repo (Public makes it simplest for Jenkins to clone). Do not add a README there.
2. In the project folder:
```bash
git init -b main
git add .
git commit -m "Study Board: Flask + PostgreSQL app, Selenium tests and Jenkinsfile"
git remote add origin git@github.com:mshirazkamran/jenkins-taskboard.git
git push -u origin main
```
(`.gitignore` already excludes `.venv`, `reports/` and caches.) 📸 The repo page showing all files.

## 8. Part C: Jenkins setup

Start Jenkins from **your own terminal** so it can use Docker (the same way as the first lab):
```bash
cd ~/jenkins && java -jar jenkins.war --httpPort=8080
```
Open http://localhost:8080 and log in.

### 8.1 Install the plugins
**Manage Jenkins → Plugins → Available plugins.** Search for and tick:

| Plugin | Why |
|---|---|
| **Docker Pipeline** | the `agent { docker { ... } }` blocks in Stages 1 and 2 |
| **GitHub** | the `githubPush()` trigger and the `/github-webhook/` endpoint |
| **Email Extension** (`emailext`) | rich email with attachments |

These are probably already installed from "suggested plugins": Git, Pipeline, JUnit, Email Extension, Pipeline Graph View. Click **Install**. If it says some are already installed, that is fine. Restart Jenkins when asked. 📸 Installed plugins list showing these.

### 8.2 Configure email (Mailpit)
**Manage Jenkins → System**:
1. **Jenkins Location:** set *Jenkins URL* to `http://localhost:8080/` and *System Admin e-mail address* to `jenkins@taskboard.test`. (Without the URL, `BUILD_URL` in emails is wrong. Without the admin address, sending fails with an invalid sender.)
2. **Extended E-mail Notification:**
   - SMTP server: `localhost`
   - SMTP Port: `1025`
   - leave credentials empty, leave "Use SSL" and "Use TLS" **unticked**.
3. Save. 📸 The Extended E-mail section.

Optional check: in the same section tick *Test configuration by sending test e-mail* and send one. It appears in Mailpit.

### 8.3 Create the job
1. **New Item** → name `taskboard-pipeline` → **Pipeline** → OK.
2. **Build Triggers:** tick **GitHub hook trigger for GITScm polling**.
3. **Pipeline → Definition:** *Pipeline script from SCM*; SCM: *Git*; Repository URL: `https://github.com/mshirazkamran/jenkins-taskboard.git`; Branch: `*/main`; Script Path: `Jenkinsfile`.
4. Save. 📸 The configuration page.

The `Jenkinsfile` also has `triggers { githubPush() }`. It takes effect after the first run, and the checkbox in the UI does the same job.

## 9. Part D: the webhook

On GitHub: **repo → Settings → Webhooks → Add webhook**
- Payload URL: `http://<address-GitHub-can-reach>:8080/github-webhook/` (the trailing slash matters)
- Content type: `application/json`
- Events: *Just the push event*

**The laptop problem.** GitHub's servers cannot reach `localhost:8080`, so on a laptop you need a public tunnel (for example Cloudflare Tunnel, ngrok or smee.io) that gives you a public URL forwarding to port 8080, and you paste that URL into the webhook. I have not installed any of them; say so if you want help choosing one. After the first push GitHub shows a green tick next to the delivery under *Recent Deliveries*. 📸

**On EC2 none of this is needed:** the instance has a public IP, so the payload URL is simply `http://<elastic-ip>:8080/github-webhook/` (see section 12).

**Without a tunnel** (what you can still show): the trigger is configured in the job, and you can fake GitHub's call from your own terminal. This is a rough simulation and may need tweaking:
```bash
curl -X POST http://localhost:8080/github-webhook/ \
  -H "Content-Type: application/json" -H "X-GitHub-Event: push" \
  -d '{"ref":"refs/heads/main","repository":{"clone_url":"https://github.com/mshirazkamran/jenkins-taskboard.git","html_url":"https://github.com/mshirazkamran/jenkins-taskboard"}}'
```
A new build starting with "Started by GitHub push" is the proof. If it does not start, explain the webhook configuration instead and use **Build Now**.

## 10. Part E: run the pipeline (success and failure)

### Before the first run: free the ports
The first lab left containers that use the same ports. Remove them, or Stage 3 fails with "port is already allocated":
```bash
docker rm -f cicd-production cicd-web selenium-browser 2>/dev/null
docker ps --format '{{.Names}}\t{{.Ports}}'
```
Nothing should be using 8083 afterwards. Also stop the Part A containers (`docker compose --profile test down -v --remove-orphans`) and, if you plan to take the email screenshots from Jenkins mails, keep only the Mailpit container running.

### Run 1: success
Click **Build Now** (or push a commit). Open the build, then:
- **Stages / Pipeline Overview**: all five stages green. 📸
- **Console Output**: scroll to the lint result, the `Build check OK` line, `docker compose ps`, the five `PASSED` lines and the email line. 📸
- **Tests** (left menu): "All 5 tests are passing". 📸
- **Artifacts** on the build page: `reports/report.xml` and `reports/lint-report.txt`. 📸
- http://localhost:8083 : the deployed app, with your name in the header. 📸
- http://localhost:8025 : the email `[Jenkins] taskboard-pipeline #1 - SUCCESS` with `report.xml` attached. 📸

### Run 2: lint failure (proves the pipeline stops)
Add an unused import (`import os`) to `app/main.py`, commit and push (or Build Now after committing). Stage 1 fails (red), Stages 2 to 4 are skipped, and **the email still arrives** with status `FAILURE` (no attachment, because the test stage was never reached). 📸 Failed stage view, lint output, failure email. Then revert the change and push.

### Run 3: test failure (email with the report attached)
Change an assertion in `tests/test_taskboard.py` (for example `"Study Board"` to `"Study Boards"`), commit and push. Stage 4 fails, Jenkins shows the failed test in the **Tests** page, and the failure email **has `report.xml` attached**. 📸 Test failure page and email. Revert afterwards.

Runs 2 and 3 are what the brief means by "emails sent for both successful and failed pipeline executions".

## 11. Screenshot checklist for the report

Save each one in the `screenshots/` folder with the file name shown, then run `python3 build_report.py` to build the report.

| File name | Screenshot | Where |
|---|---|---|
| `01-website.png` | Website at port 8083, your name visible (a sample is already used) | http://localhost:8083 |
| `02-github-repo.png` | Repo on GitHub with all files | github.com |
| `03-plugins.png` | Installed plugins: Docker Pipeline, GitHub, Email Extension | Jenkins |
| `04-email-settings.png` | Extended E-mail Notification settings | Jenkins, Manage Jenkins, System |
| `05-job-config.png` | Job configuration (GitHub hook trigger and SCM) | Jenkins |
| `06-webhook.png` | The webhook page (a green tick delivery if you use a tunnel, otherwise just the saved webhook) | GitHub |
| `07-stage-view.png` | Stage view, all green | Jenkins, build, Stages |
| `08-lint.png` | Stage 1 lint output | Jenkins, Console Output |
| `09-build.png` | Stage 2 build output (`Build check OK`) | Jenkins, Console Output |
| `10-deploy.png` | Stage 3 output with `docker compose ps`, both healthy | Jenkins, Console Output |
| `11-selenium.png` | Stage 4 output, 5 PASSED | Jenkins, Console Output |
| `12-test-results.png` | Tests page, 5 passed | Jenkins, build, Tests |
| `13-artifacts.png` | Archived artifacts (`report.xml`, `lint-report.txt`) | Jenkins, build page |
| `14-deployed.png` | Deployed app after the pipeline | http://localhost:8083 |
| `15-database.png` | `docker exec taskboard-db psql -U taskboard -d taskboard -c "SELECT id, title, done FROM tasks;"` | terminal |
| `16-email-success.png` | Success email with `report.xml` attached (a sample is already used) | Mailpit |
| `17-email-inbox.png` | Inbox with the success and failure emails (a sample is already used) | Mailpit |
| `18-failed-run.png` | Stage view of the lint failure run (Run 2) | Jenkins |

The brief also requires you to **include**, in the submission: the Selenium test script (`tests/test_taskboard.py`, `conftest.py`), the Dockerfiles (`Dockerfile`, `tests/Dockerfile`) and the `Jenkinsfile`.

## 12. If you had done this on EC2

| Topic | Laptop (what we did) | EC2 |
|---|---|---|
| Machine | your laptop | Ubuntu instance, at least 2 vCPU / 4 GB RAM (Jenkins + Chrome + two containers are memory hungry), 20 GB disk |
| Network access | `localhost` | a **security group** opening 22 (SSH, your IP only), 8080 (Jenkins), 8083 (the app); an **Elastic IP** so the address doesn't change on restart |
| Installing | Docker and Java already here | install Docker, Java 21 and Jenkins from the official apt repo; Jenkins runs as the `jenkins` service user |
| Docker access | Jenkins runs as you | `sudo usermod -aG docker jenkins`, then `sudo systemctl restart jenkins` |
| Plugins | same | same |
| Webhook URL | needs a tunnel | `http://<elastic-ip>:8080/github-webhook/` straight from GitHub |
| Email | Mailpit on localhost:1025 | a real SMTP: for Gmail, `smtp.gmail.com`, port 465 with SSL (or 587 with TLS), credentials = an **app password** stored in Jenkins credentials |
| URLs in the email | `http://localhost:8080/...` | `http://<elastic-ip>:8080/...` (set the Jenkins URL accordingly) |
| Cost | free | pay per hour: **stop the instance** when done |
| The Jenkinsfile | unchanged | unchanged. The pipeline doesn't know or care where it runs |

## 13. Exam questions you should be able to answer

**Why a webhook and not polling?** Polling asks every minute even when nothing changed and reacts late. A webhook is pushed by GitHub the moment code lands, so builds start immediately and the server isn't busy asking.

**Why does the app connect to `db` and not `localhost`?** Each container has its own network namespace, so `localhost` inside the web container is the web container. Docker's internal DNS resolves the service name `db` to the database container's address.

**Why a healthcheck?** The database container is "started" long before PostgreSQL accepts connections. Healthchecks plus `depends_on: condition: service_healthy` and `up --wait` make the next stage wait for real readiness. Our app also retries the connection for 30 s as a second safety net.

**Why is the Selenium test its own image?** The tests and their dependencies are versioned, reproducible and isolated: no Python or browser setup on the Jenkins machine, and the same image runs anywhere. They join the app's Docker network and drive the Chrome container remotely.

**Why `post { always { ... } }` for the email?** `always` runs whether the build succeeded, failed or was unstable, so you get a notification in every case. `currentBuild.currentResult` holds the status.

**Difference between `junit` and `archiveArtifacts`?** `junit` parses the XML and shows results (counts, failures, trend graph). `archiveArtifacts` just stores the files so they can be downloaded after the workspace is gone.

**What does `agent { docker { image ...; reuseNode true } }` do?** It runs that stage's steps inside the given container on the same Jenkins node and in the same workspace, so tools like `uv` and `ruff` don't have to be installed on the machine.

**Why `--frozen` with uv?** It installs exactly what `uv.lock` records and errors if the lock is stale, so every build gets identical dependency versions.

**Lint vs test?** Linting inspects code without running it (style, syntax, unused imports). Tests run the app and check its behaviour.

**Why does the first build take longer?** Docker pulls images and builds layers, and uv downloads packages. Later builds reuse the cache.

**Draw the pipeline from memory.** Lint → Build → Deploy (web + db) → Selenium tests → email, with the webhook starting it.

## 14. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `permission denied ... docker.sock` in Jenkins | Jenkins isn't running as a user in the `docker` group. Start it from your terminal, or add the user to the group and restart. |
| `docker: unknown flag --wait` | Old Docker Compose. Check `docker compose version` (this laptop has v5, fine). |
| Docker Pipeline error `No such DSL method 'docker'` | The **Docker Pipeline** plugin is not installed. |
| Lint stage: uv "permission denied" creating a cache | `HOME` / `UV_CACHE_DIR` must point inside the workspace (already set in the Jenkinsfile). |
| Port already allocated (8083, 8025, 1025) | Another container is using it: `docker ps`, then `docker rm -f <name>`. |
| `connection refused` to the database | The app is using `localhost` instead of `db`, or started before the DB was ready. |
| Selenium: `StaleElementReferenceException` | The test checked before the page finished reloading. Use `WebDriverWait`, as in the current tests. |
| No email arrives | The SMTP port is 1025, not 8025. Check *Jenkins URL* and *System Admin e-mail address* are set. Check the Jenkins log for `emailext`. |
| Email arrives without `report.xml` | The pipeline stopped before Stage 4 created it (expected for a lint failure). |
| `report.xml` not found by `junit` | Check `reports/report.xml` exists in the workspace and the tests ran with `--junitxml=/reports/report.xml`. |
| Webhook shows a red cross on GitHub | GitHub can't reach the URL (laptop without a tunnel, or EC2 port 8080 closed), or the trailing `/` is missing. |

## 15. What was verified and what was not

Verified here on your laptop, by running the exact commands the pipeline uses:

| Item | Result |
|---|---|
| Stage 1: Ruff lint | Found 2 real issues on the first run, passes after the fix |
| Stage 2: build | `uv sync --frozen`, compile and import check pass |
| Stage 3: deploy | db and web healthy, `/health` returns `{"status":"ok"}` on 8083 |
| Stage 4: Selenium | 5 tests pass (run twice); `report.xml` created. The first run found 3 real test bugs, now fixed |
| Stage 5: email transport | Mail with a `report.xml` attachment accepted by Mailpit on port 1025 and shown on 8025 |
| The website | Rendered in headless Chrome; sample images are in `sample-screenshots/` |

**Not verified** (needs your Jenkins and GitHub accounts, which I can't log in to):
- the `Jenkinsfile` running inside Jenkins itself (syntax is standard declarative, and each command inside is verified above),
- the Docker Pipeline `agent docker` blocks (I reproduced the flags it uses),
- the `emailext` step itself and the plugin settings,
- the GitHub webhook delivery.

If a Jenkins stage fails when you run it, send me the **Console Output** and I will fix it.
