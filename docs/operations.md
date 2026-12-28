# Operations

How Chilómetro runs and how to maintain it. Instructions for Claude Code are in `CLAUDE.md`.

## How it runs

1. **Pull.** The `bde` GitHub workflow pulls every series in `registry/core_series.csv` from the Banco Central's BDE three times a day (scheduled for 09:17, 11:47 and 21:17 in Santiago in summer; the 11:47 run is a backup, because GitHub delays or drops some scheduled runs: on December 23, 2026 they came 4 to 7 hours late), with a full refresh on Sundays. Since December 24, 2026 a Claude scheduled task on the owner's account ("Chilómetro data pull") also starts the pull at 05:45 and 19:45 Santiago time through the workflow's dispatch API, so GitHub's own schedule is now a backup. A second task, "Chilómetro release-day pull" (created December 24 with the owner's approval), starts task `release` at 9:15 and 11:15 on weekdays; task `release` pulls only when the calendar lists a release out by then that updates the site. Each pull's job summary shows how long recent releases took to reach the BDE (`scripts/release_lags.py`, from `data/series/_arrivals.csv`). Each raw response is archived before it is transformed; tidy files land in `data/series/` and are committed.
2. **Archive.** New raw responses are pushed to a private repository (`chilometro-vintages` by default) and also kept as a 90-day run artifact.
3. **Pages.** Inicio, Actividad, Empleo, Inflación, Mercados, Comercio, Fiscal, Internacional, Calendario, Métodos and Acerca de, in Spanish by default with an English button.
4. **Watch for stale series.** After each pull, `scripts/check_staleness.py` warns (an annotation on the run) about any series whose latest observation is older than its usual lag: the sign that a source discontinued a series or changed its code. Fix it by finding the new code in the catalog (`scripts/find_series.py`), never by guessing.
5. **Check and publish.** When data change, the `site` workflow first rebuilds each house measure on its own (`measures/`, `scripts/check_measures.py`) and compares it with what the site computes; mismatches become warnings in the run and show on the Métodos page. Then it builds the site (`scripts/build_site.py`) and publishes it with GitHub Pages: the home page and ten more pages, each in Spanish by default with a button for English (`?lang=en` links straight to it). After each deploy its `addresses` job (`scripts/check_addresses.py`) checks that the site answers at `SITE` and that its http, www and old github.io addresses lead to it, and says what is off in a warning (a page left on http means Enforce HTTPS is not ticked).
6. **Calendar and INE.** The morning pull also refreshes the release calendar (`registry/calendar.csv`) from the Banco Central's statistical calendar, INE's yearly calendar (a PDF) and INE's agenda page. INE publishes next year's calendar at the end of December (the 2026 one on December 30, 2025); until then the calendar page says INE's dates for that year are missing, and from December 31 the run warns if they still are. The Banco Central's calendar has no times, but its weekly agenda puts its statistics at 8:30, so its rows get that time. Its policy meetings and reports (RPM, IPoM, RPF, IEF) are not in that calendar: they come from `registry/policy_calendar.csv`, kept by hand from the Banco Central's policy calendar, which it publishes a year ahead (2027 entered December 25, 2026). Add the next year's rows when it does. It also checks INE's CPI table by product, the ENE tables on underutilization (SU1 to SU4) and informality, and the pension regulator's files (formal jobs, their taxable pay, accepted unemployment-insurance claims and the trigger for the extra payments of the Fondo de Cesantía Solidario), and rewrites their outputs in `data/ine/` and `data/sp/` only when a file changed. A layout change in the claims, trigger or pay files is reported in the run's annotations and leaves the other outputs alone. The morning pull also checks the list of ENE databases and, when INE has published a new one, recomputes the labor market flows (`data/ine/ene_flows.csv`; task `flows` does only that). Pairs whose files have not changed are kept, so a new month downloads two databases of about 38 MB; nothing is archived but each file's SHA-256. Bumping `FORMAT` in `scripts/pull_ine_ene_flows.py` recomputes every pair (about 30 files, half an hour). On Sundays the workflow checks INE's CPI price microdata and, when INE has published a new file, updates `data/ine/cpi_price_changes.csv`. The morning pull also reads the public-domain Federal Reserve series from FRED, the 10-, 5- and 2-year Treasury yields, the 10-year TIPS yield and the broad dollar index (`data/fred/`; task `global` does only that). It also reads the Dirección del Trabajo's newest monthly report on termination notices (`data/dt/dismissals.csv`; task `dt` does only that) and the Comisión Nacional de Energía's workbook of fuel prices by region, when its name changes (`data/cne/fuel_prices.csv`; task `cne` does only that). It also reads the IMF's World Economic Outlook through the DataMapper API (`data/imf/<indicator>.csv`, one column per economy, and `data/imf/source.json` with the edition and the first projection year; task `imf` does only that). The IMF publishes the WEO in April and October: the file changes then, and the reading on Internacional names the edition. The same script reads, once, the IMF's financial conditions index for Chile from the April 2017 GFSR's figure data (`data/imf/fci_chile.csv` and `fci_source.json`), the second view of the index on Riesgos. To read it again, delete the two files and run task `imf`. It also reads the Banco Central's monetary policy statements and minutes (`data/bcch/rpm.csv`, with each meeting's tones and the options its minutes weighed, `rpm_terms.csv`, `rpm_phrases.csv` and `rpm_source.json`). The tone is off the site since December 25, 2026 (parked, `research/rpm_tone`), but the reader keeps the record current: the documentation page's lists for this year and last, then any statement or minutes not read yet, newest first. A new meeting's statement appears with the first pull after it is published (it comes out at 18:00 Santiago time, before the 19:45 run), and its minutes with the first pull after they are, one or two weeks later. Task `rpm` does only that and reads every year's list since 2015 (`--docs --seconds 1500`). The Banco Central's site is behind a bot check (Incapsula): the reader waits five seconds between requests and, when the check answers, stops for the run and leaves the rest to the next one. It never tries to get past the check. Bumping `FORMAT` in `scripts/pull_rpm.py` reads every document again (about 200 files at five seconds each, some 20 minutes, within the job's 45-minute limit), and a statement the reader failed on is tried again when `READER` changes. After a change to the dictionary alone, bump `FORMAT` and score the archived documents instead, with no request to the Banco Central: `python scripts/pull_rpm.py --rescore <archive>` on a clone of the private archive (or `data/vintages`), with the `pypdf` version the workflow installs (pinned in `pyproject.toml`: older versions split words in the PDFs), then commit the four files in `data/bcch/`. The pulls see the new format in `rpm_source.json` and keep what it wrote.
7. **Licensed market data.** Before each build, the `site` workflow reads the IPSA's official closes from the Santiago exchange's bulletins and the world markets whose owners license their data, the VIX (Cboe), the S&P 500 (FRED) and bitcoin (Coinbase), with `scripts/pull_ipsa.py` and `scripts/pull_global.py --licensed`. They go to `data/licensed/`, kept between runs in the workflow cache and never committed: the site shows them but offers no download.
8. **The weekly email.** The `mail` workflow (Actions > mail > Run workflow, by hand for now) builds "Datos de la semana" for a Saturday (`scripts/build_email.py`, `chilometro/mail/`): the week's releases with the figure before and the survey, two of the site's charts drawn as PNG by the site's own export in headless Chrome (first the charts whose data came out that week, when the news was unusual, at least `INTEREST` standard deviations: a main release's chart from `RELEASE_FIGURES` in `chilometro/mail/weekly.py`, or a chart of general interest whose data moved that much, `DRIVERS`; then the charts of general interest in `FEATURED`, the one sent longest ago first, as the kept issues' `meta.json` show. To add or drop a chart, edit those lists and give the chart its note in `chilometro/mail/explain.py`, which a test requires: one or two short sentences in small type under the image that say only what is plotted, the lines or bars, their unit and source, never how to read it, which is the bullets' job, with no label before it. A chart the site computes also gets its Métodos topic in `METHODS`, linked at the note's end. A chart of general interest goes without a kicker, a chart with this week's news under "Con datos de esta semana"), the week in markets, two studies on Chile and next week's releases, in Spanish and English. The studies come from `registry/research_picks.csv`: only rows marked `approved` for the issue's Saturday go out, so propose a pick as `proposed`, with every number of its headline and summary listed in `figures`, and change it to `approved` once the owner says yes. Mix the sources (the Banco Central and at least one other an issue where possible: CMF, CNEP, CFA, Dipres, the Superintendencia de Pensiones, universities, the IMF, the OECD, NBER) and write summaries a reader with an undergraduate degree in economics can follow: what the authors asked, what they found and why it matters, in plain words. Keep one unit per measure in a summary: if it opens with a rise in basis points, the other countries' rises go in basis points too, not as coefficients or percent (CLAUDE.md, rule 19). A `test` send goes to the testers every time and marks no one, so a rebuilt issue can be tested again. Every email is checked before it is written (no semicolons, no forecast of a policy decision, no number missing from the week's figures). With "keep" ticked, the issue is committed to `emails/semana/<date>/` and the site publishes its web copy at `correo/semana/<date>/`. With "send", the kept issue then goes out through Amazon SES (step 9): `test` to the readers marked as testers, `all` to every confirmed reader once `registry/mail.json` says `sending: true`.
   **The release emails.** `scripts/build_email.py --kind ipc` (or `imacec`, `empleo`, `pib`, `rpm`; the `mail` workflow takes the same kinds) builds "Al publicarse" for the latest release of that kind, or for the one out on `--date` (`chilometro/mail/release.py`): the figure against the survey that asks about it, a table of the release's figures against the period before, three of the site's charts on the release (a decomposition shows its last three years) and the next release's date. A meeting's email adds the vote by name when the statement names the members, and the minutes' date and the next reports and decision. To change an email's charts, edit its `figures` in `KINDS` and give each chart its note in `chilometro/mail/explain.py`, which a test requires. The text written with AI comes from `emails/<kind>/<date>/reading.json` (`chilometro/mail/reading.py`): `reading` for a data release, one to three paragraphs in each language that use only figures the email shows, or `statement` for a meeting, a summary of the statement with every number it takes from the statement listed in `figures`. Check the file with `python scripts/check_reading.py <kind> <file>`, and pass it to the `mail` workflow as its `reading` input, which checks it again and keeps it with the issue. The email's own check refuses any number in the reading that the email does not show. A file that fails is left out and the email goes without the text. They are built by hand for now, and their reader lists (`ipc`, `imacec`, `empleo`, `pib`, `rpm` in `registry/mail_lists.csv`) stay marked "soon" until the owner opens them. Scheduling them, after the release-day pulls and the evening pull of a meeting's day, waits for the owner's go-ahead.
   **The evening close.** `scripts/build_email.py --kind cierre` (and the `mail` workflow with kind `cierre`) builds "Cierre de mercados" for a business day (weekdays less Chile's public and bank holidays, so none on December 31, `chilometro/mail/close.py`): the markets of Chile and the world with their change over one day, a week and the year, a one-paragraph lede on the moves dated that day, the day's news when the news step has written `news.json` in the issue's folder (each item's text in both languages, its outlet, its https link and every number its text quotes, which the check requires), one chart, the day's releases and the next day with releases. The chart is a release's when one came out that day with an unusual figure, else the market chart in `MOVERS` whose series moved most unusually that day, else `MOVERS` in turn, the one sent longest ago in the closes or the weekly first. A row whose last value is older than the day carries its date: in the evening the Banco Central's bonds are the day before's, the EMBI one or two days old, the EIA's WTI weekly, and FRED's S&P 500 and Cboe's VIX come later in the evening. The Santiago exchange posts its bulletin with the IPSA's official close the next morning, so the news step can add the day's close of the IPSA and the S&P 500 as a story reported it (`closes` in `news.json`: the level and the day's change in percent, with the outlet and the link). The row then names the outlet, and the close is used only when the change it implies against the last official close matches the story's within 0.15 points (the build warns otherwise). The news is what the day's market stories say moved the markets, three to five items in Chilómetro's own words, each linked to its story, from the outlets in `chilometro/mail/news.py` (`OUTLETS`). The news step reads them, writes `emails/cierre/<date>/news.json` in both languages with every number its text quotes listed in `figures`, runs `python scripts/check_news.py` on it and passes it to the `mail` workflow (kind `cierre`) as its `news` input, which checks it again, saves it as `emails/cierre/<date>/news.json` and commits it with the issue. A Claude scheduled task on the owner's account, "Chilómetro evening close", does all of this on weekdays at 20:05 Santiago time, after the 19:45 data pull: it stops on days that are not business days, waits for the pull and its site build (starting one when none ran in the last half hour and none is waiting), writes the news, then runs the `mail` workflow with the news, keep and send `test`. Without three good items it builds the close without news. Each close is kept in `emails/cierre/`, published at `correo/cierre/<date>/` and sent to the testers only (test mode reaches every confirmed tester, whatever emails they chose). Its reader list (`cierre` in `registry/mail_lists.csv`) stays marked "soon" until the owner opens it, and `send: all` for it needs the owner's go-ahead like any other.
9. **Sending and the reader list.** Readers sign up on `correo/` (`chilometro/site/mailpages.py`). The form posts to the reader API, a Lambda function in the owner's AWS account (`chilometro/mail/readers.py`, made by `aws/chilometro-mail.yaml`), which keeps readers in DynamoDB and sends one confirmation email (double opt-in: nothing else goes to an address until its owner opens the link). The emails' links lead to `correo/confirmar/`, `correo/preferencias/` and `correo/baja/`, which read the reader's token after the # and call the API, and every email carries the one-click List-Unsubscribe header (RFC 8058). SES publishes bounces and complaints to SNS, and the API takes those addresses off every list. A first confirmation also sends one note to the site's own address, which forwards to the owner, naming the reader's address, emails and language (by email only: the function logs no address), and the AWS console's DynamoDB table `chilometro-readers` lists every reader. The `mail` workflow's send job (`scripts/send_email.py`, `chilometro/mail/send.py`) and the `mail-api` workflow, which deploys the API's code when it changes, assume the role `chilometro-github` with GitHub's OIDC token: there are no AWS keys anywhere. The public logs show counts, never addresses. Two switches in `registry/mail.json`, set only with the owner's go-ahead: `signup` opens the form to everyone (on since December 27, 2026, reachable with `?prueba=1` while off) and `sending` allows `send: all`. The emails come from `datos@` the sending domain, planned as the site's own domain (`chilometro.cl`), and replies go to that address, which the domain's DNS host forwards to the owner's inbox for free (no Reply-To, so no personal address appears). The API's code carries the site's address (`SITE` in `chilometro/site/fmt.py`, packaged as `site.txt`), so moving the site to its own domain moves the emails' links with one edit, and the template's `SiteOrigins` already lists the new domain. Setup, the domain and costs: `aws/README.md`.

The site shows a curated set: fifteen headline figures, the four questions, section pages and short tables. The registry is what gets pulled and archived; the 25,875-series catalog is only a lookup table for codes.

## One-time setup on GitHub

1. **Token.** Settings > Secrets and variables > Actions > New repository secret, named `BCCHAPI_TOKEN`.
2. **Private archive.**
   - Create a private repository named `chilometro-vintages`, with a README so it is not empty.
   - Create a fine-grained personal access token (Settings > Developer settings > Personal access tokens > Fine-grained tokens) with access to that repository only and Contents set to Read and write.
   - Save it in this repository as the secret `VINTAGES_TOKEN`. To use another name for the archive, set the repository variable `VINTAGES_REPO` to `owner/name`.
3. **Pages.** Settings > Pages > Build and deployment > Source: GitHub Actions. The site appears at `https://<owner>.github.io/Chilometro/`. Since December 27, 2026 it is served at its own domain, https://chilometro.cl/ (Settings > Pages > Custom domain, with Enforce HTTPS, and the records in `registry/dns.csv` at Cloudflare as DNS only), and the github.io address redirects there. `SITE` in `chilometro/site/fmt.py` names it for canonical links, the sitemap, robots.txt, the calendar file and the emails, and the `mail-api` workflow redeploys the reader API when that file changes.

## Running things by hand

- Actions > bde > Run workflow: task `pull` (update the data; tick "full" to re-pull daily series in full), `smoke` (check the token), `catalog` (rebuild `registry/bde_catalog.csv`), `ine` (INE's CPI microdata), `cpi` (INE's CPI by product), `ene` (INE's ENE tables), `sp` (formal jobs), `cmf` (the IPSA index fund's daily value and bank delinquency), `global` (the FRED series), `imf` (the IMF's World Economic Outlook), `dt` (the Dirección del Trabajo's termination notices), `cne` (the CNE's fuel prices), `rpm` (the Banco Central's statements and minutes, every year since 2015) or `inspect` (fetch official pages or files and summarize them on the `inspect-output` branch).
- Actions > site > Run workflow: rebuild and publish the site.
- Actions > mail > Run workflow: build the weekly email for a Saturday (empty: the latest), keep it and publish its web copy, and send it (`send`: none, test or all).
- Actions > mail-api > Run workflow: deploy the reader API's code again, check that it answers and sends as `registry/mail.json` says, see in its notice whether SES is still in its sandbox, and whether the domain's DNS records (`registry/dns.csv`, SES's and the site's) answer as expected.
- Runs share one concurrency group, so they never overlap. GitHub keeps only one waiting run: starting a third run while one runs and one waits cancels the waiting one. Start them one at a time.
- Results appear as annotations and in the job summary. Runs stop before uploading or committing anything if the token appears in an output. The repository is public, so its run logs are too; GitHub hides the secret's value in them.

## On your computer

1. Install (Python 3.11 or later):

   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -e ".[dev]"
   ```

2. Put your BDE API Key Token in the environment, never in code or chat:

   ```bash
   export BCCHAPI_TOKEN="paste-token-here"   # add this line to ~/.zshrc to keep it
   ```

   Or copy `.env.example` to `.env` (git ignores it), paste the token there, and run `set -a; source .env; set +a`.

3. Useful commands:

   ```bash
   python scripts/smoke_test.py                       # check the token
   python scripts/pull_registry.py                    # update data/series and the local archive
   python scripts/build_site.py --out _site           # build the site into _site/
   python scripts/build_email.py --site _site         # build the latest Saturday's weekly email into emails/
   python scripts/build_email.py --site _site --kind cierre   # build the latest business day's evening close
   python scripts/build_email.py --site _site --kind ipc      # the latest CPI's release email (imacec, empleo, pib, rpm)
   python scripts/send_email.py --mode dry            # count who would get the newest issue (needs AWS credentials)
   python scripts/package_mail_api.py --out readers.zip   # the reader API's deploy package
   python scripts/find_series.py imacec "no minero"   # search the catalog
   python scripts/add_series.py KEY CODE --indicator "Name" --block activity   # add a registry row
   pytest -q                                          # offline tests
   ```

   To change the code of a key already in `registry/core_series.csv`, edit its `bde_code` (and the catalog's title in `notes`): the next pull sees that `_meta.csv` holds another code and pulls the new series in full, replacing the old file instead of merging into it.

## Token facts

- Free. Enable the API once in the BDE, then copy the token from Mi Cuenta > Apikey Token.
- Valid one year from when you enabled the API. "Renovar Token" renews it; "Extender fecha expiración" extends it. When it expires, update the `BCCHAPI_TOKEN` secret.
- Limit: 5 distinct series per second per account, no daily cap.
- Reuse of the data is allowed with credit to the Banco Central de Chile, stating that transformations are yours.

## Layout

```text
chilometro/        bde.py (BDE API client), vintage.py (raw archive), pull.py (registry pull), tidy.py (data/series
                    files), metrics.py (growth rates, labels), seasonal.py (the CPI's seasonal adjustment),
                    calendar.py (release calendars), releases.py (release dates), surprises.py (forecast surprises),
                    web.py (official pages and files), ine.py (INE listings, CPI tables and microdata, ENE tables),
                    ene_flows.py (labor flows from ENE microdata), sp.py (pension regulator's files), cmf.py (IPSA
                    index fund), bolsa.py and markets.py (the IPSA's official closes), bcrp.py (EMBIG spreads), banks.py (bank delinquency, CMF),
                    dipres.py (structural balance, public finance reports), dt.py (termination notices), cne.py (fuel prices),
                    globalmarkets.py (VIX, S&P 500, bitcoin, FRED), imf.py (World Economic Outlook), cen.py (the CEN's API, on hold)
chilometro/site/   fmt.py (languages and formats), data.py (reads the data), charts.py (chart specs), home.py and
                    front.py (front page), sections.py (section pages), pages.py (menu, calendar, methods, about,
                    rendering), search.py, ics.py, measures.py (house measures as the site computes them), and one
                    module per topic: trackers.py, tracker_panels.py, demand.py,
                    households.py, productivity.py, composite.py, sentiment.py, labor_panels.py, labor_costs.py,
                    cpi_parts.py, momentum.py, underlying.py, sticky.py, surveys.py, long_rates.py, fiscal.py,
                    fiscal_parts.py, trade.py, capital.py, trade_credit.py, world.py, weo.py, currencies.py,
                    peso_drivers.py, dismissals.py, consumption.py (supermarkets, tourism), fuel.py, taxable_pay.py,
                    fci.py (the financial conditions index), policy_rules.py (the TPM against Taylor rules),
                    surprise_index.py (surprise indices and policy surprises), tools.py (the calculators:
                    forms whose arithmetic runs in the browser, in site/static/tools.js), debt_simulator.py (the
                    debt simulator, a tool of the same kind), regions.py (the region picker of the regional
                    charts on Actividad and Empleo), sector_spread.py (the breadth and dispersion of employment
                    across sectors)
chilometro/mail/   weekly.py (the weekly email's figures), render.py (HTML and text), images.py (charts as PNG),
                    guard.py (checks before sending), archive.py (issues in emails/, web copies in correo/),
                    readers.py (the reader API: sign-up, confirmation, preferences, unsubscribing, bounces),
                    send.py (sending an issue through SES)
aws/                chilometro-mail.yaml (the AWS side of the emails, deployed once from CloudShell) and its README
scripts/            command-line entry points, listed in scripts/README.md
measures/           one folder per house measure: build.py (independent rebuild), check.json, README.md; the index
                    is measures/README.md
research/           work that is not on the site yet (the next-IMACEC estimate, the Consejo's tone) and the research
                    behind the financial conditions index, each with its own README
emails/             issued emails, one folder per issue: web copies, the emails with readers' links as placeholders,
                    charts, meta.json
site/               templates (base, macros, index, section, calendar, methods, correo, mail/), static/style.css, static/charts.js,
                    static/search.js, static/tools.js (the calculators), static/correo.js (the email pages), static/fonts (Archivo, SIL OFL)
registry/           core_series.csv (what we track), bde_catalog.csv (generated lookup table), calendar.csv,
                    fiscal_targets.csv (the fiscal decrees' targets), neutral_rate.csv (the Banco Central's neutral
                    TPM by IPoM revision, for the policy rules), mail.json (where the AWS side of the emails is,
                    and the signup and sending switches), mail_lists.csv (the emails readers can choose: active
                    lists are sent, soon ones are offered with a "Pronto" mark before their first email, group
                    rows are headings such as Al publicarse, and checked ticks a list on the sign-up form)
data/series/        tidy CSV per registry key plus _meta.csv (committed by the bde workflow)
data/ine/           CPI by product and its trend measures, the microdata price changes, the ENE tables and labor
                    flows, and the source records
data/sp/            formal jobs, their taxable pay, unemployment-insurance claims and the extra-payments trigger
                    (pension regulator)
data/cmf/           the IPSA index fund's daily value (CMF), for the daily IPSA estimate, and bank delinquency by
                    portfolio from the CMF's monthly workbooks
data/bcrp/          EMBIG sovereign spreads (Peru's central bank)
data/dipres/        the structural balance by year and the public finance reports' projections (Dipres)
data/fred/          the 10-year and 2-year Treasury yields, the 10-year TIPS yield and the broad dollar indexes
                    (DTWEXBGS, and DTWEXB before 2006; public domain, FRED)
data/global/        the Federal Reserve Board's excess bond premium and the OFR's financial stress index (public)
data/imf/           the IMF's World Economic Outlook, one file per indicator, and source.json (edition); fci_chile.csv,
                    the IMF's financial conditions index for Chile (GFSR April 2017), and fci_source.json
data/dt/            termination notices from the Dirección del Trabajo's monthly reports, and source.json
data/bcch/          the Banco Central's monetary policy statements and minutes: decisions, votes, tone, scored words and phrases
data/cne/           fuel prices at the pump by region (Comisión Nacional de Energía), and source.json
data/licensed/      the IPSA's official daily closes, the VIX, the S&P 500 and bitcoin (gitignored; site workflow cache)
data/vintages/      raw responses and run logs (gitignored; archived in the private repository)
.github/workflows/  tests.yml (offline tests), bde.yml (data pulls), site.yml (checks, build, publish and the addresses check)
tests/              offline tests and synthetic fixtures
```
