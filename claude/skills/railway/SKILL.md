---
name: railway
description: 'Operate Railway projects — list services, deploy status, logs, variables, usage, create/configure services. Trigger: "railway"/deploy failed/check the deploy/set env var on a service/railway logs/railway bill/add a railway service.'
---

# Railway

Two ways in. Prefer the CLI for anything project-scoped; drop to GraphQL for
what the CLI cannot do (cross-project listing, usage, bulk reads).

## Auth

- Token: `RAILWAY_API_TOKEN` in `~/.claude/.env.local` (mode 600). Load it
  without printing it:

  ```bash
  set -a; . ~/.claude/.env.local; set +a
  ```

- It is a **workspace token**. Consequences, all verified 2026-09-19:
  - `railway whoami`, `railway list`, and the GraphQL `me` query return
    `Unauthorized` / `Not Authorized`. That is expected, not a bad token.
  - Project-scoped CLI commands work with it **in a linked directory**.
  - It is not a project token: the `Project-Access-Token` header fails.
  - It can see every project in the workspace, and workspace tokens carry
    write access. Treat every mutation as production.
- The cockpit machine also has an interactive `railway login` session, so the
  CLI works there with no token. Lanes and scripts should export the token.
- Never echo the token, never put it in a commit, brief, or log line.

## CLI (pin 4.33.0)

Project link is per directory and resolves by walking up parents, so any
subdirectory or worktree under a linked repo inherits it. Check with
`railway status`. Not linked: `railway link -p <projectId> -e production`.

```bash
railway status
railway deployment list -s <service> --limit 5 [--json]
railway logs -s <service> -n 200            # deploy logs
railway logs -s <service> -b -n 200         # build logs
railway logs -s <service> --latest -f "error"
railway variable list -s <service> -k       # PRINTS VALUES - pipe through: | cut -d= -f1
railway variable set -s <service> KEY=value [--skip-deploys]
railway variable delete -s <service> KEY
railway redeploy -s <service>               # rebuild latest
railway restart -s <service>                # restart without rebuild
railway add                                 # new service (interactive; prefer GraphQL in lanes)
```

`variable set` and `variable delete` trigger a redeploy unless
`--skip-deploys`. Batch several changes with `--skip-deploys`, then one
`railway redeploy`.

### ssh into a running container

`railway ssh -s <service> "<cmd>"` executes a command in the live container. It
is the only way into Postgres on this project (no public TCP proxy is enabled)
and it is what the secret-rotation runbook in `flashcastr.services/CLAUDE.md`
relies on. Nested quotes get mangled and leave `psql` waiting on stdin — base64
the script instead:

```bash
S=$(printf '%s' 'psql -U postgres -h 127.0.0.1 -d railway -tAc "select 1"' | base64)
railway ssh -s Postgres "echo $S | base64 -d | sh"
```

### Version choice depends on the task — the 4.33.0 pin is about `ssh` only

**IaC (`railway config plan` / `apply`) needs 5.x.** The `config` subcommand
does not exist in 4.x. Verified 2026-11-30 on **5.77.0** against project
`job-radar`: `config plan` read `.railway/railway.ts`, reported
`variables: unmanaged · 10 on Railway not managed`, and correctly said
`Your Railway configuration is already up to date`. `railway config --help`
lists `plan`, `apply`, `init`, `pull`, `migrate`, `partials`.

So the two needs conflict and there is no single good version:

| Task | Version |
| --- | --- |
| `config plan` / `apply`, and anything IaC | **5.x** (5.77.0 verified) |
| `railway ssh` | **4.33.0** — 5.x refuses without a registered SSH key |

Do not "fix" a 5.x install by downgrading unless the task is `ssh`; that
silently removes IaC support. Check `railway --version` before concluding a
`config` command is broken.

Also on 5.x, verified same session:
- `railway link -p <name> -e <env>` accepts the project **name**, not just the
  id, and prints `Multiple services available — use --service <name>` as a
  notice, not an error. The link succeeds without a service.
- A repo is **not** linked just because `.railway/railway.ts` exists. An
  unlinked directory fails every project-scoped command with
  `No linked project found`, including `config plan`. Link first.
- `railway variable list -s <svc> -k` still prints values. Pipe through
  `sed 's/=.*/=<set>/'` when the output will be shown to anyone.
- The workspace token in `~/.claude/.env.local` returned `Not Authorized` for
  the GraphQL `projects` query on this date, while the cockpit's interactive
  `railway login` session worked for everything. Prefer the interactive session
  on the cockpit; `unset RAILWAY_API_TOKEN RAILWAY_TOKEN` first, because an
  exported token takes precedence and fails.

**Keep this CLI pinned at 4.33.0** — `npm i -g @railway/cli@4.33.0`. It installs
into the *active* nvm Node's global bin, so removing that Node version deletes
the CLI with it. Verified 2026-11-06, both newer and older break `ssh`:

- **5.x** (tested 5.71.0) refuses `ssh` outright without a registered key:
  `No registered SSH keys found. Register one with: railway ssh keys add`. It
  also accepts `-s` alone, so the failure looks like a permissions problem
  rather than a version one.
- **Older 4.x** (tested 4.9.0) demands `-p` and `-e` whenever `-s` is passed,
  and once satisfied the handshake is rejected anyway:
  `Your application is not running or in a unexpected state` — for every
  service, including a Postgres that is demonstrably healthy.

Newest 4.x is 4.68.0 (untested here). Beware when picking a version: the
registry's `versions` keys sort lexicographically, which makes 4.9.0 look like
the newest 4.x when it is not — sort by semver components.

## GraphQL

Endpoint `https://backboard.railway.com/graphql/v2`, header
`Authorization: Bearer $RAILWAY_API_TOKEN`. Pipe straight into `jq`; never
round-trip the JSON through `echo` (zsh mangles escapes).

```bash
rw() { curl -s -m 30 https://backboard.railway.com/graphql/v2 \
  -H "Authorization: Bearer $RAILWAY_API_TOKEN" -H 'Content-Type: application/json' \
  -d "$(jq -n --arg q "$1" '{query:$q}')"; }

# projects, environments, services, source, latest deploy
rw 'query { projects { edges { node { id name
      environments { edges { node { id name } } }
      services { edges { node { id name serviceInstances { edges { node {
        environmentId source { repo image } latestDeployment { status createdAt } } } } } } } } } } }' \
  | jq '.data.projects.edges[].node'

# variable NAMES for one service (the query returns values; keep only keys)
rw "query { variables(projectId: \"$P\", environmentId: \"$E\", serviceId: \"$SID\") }" \
  | jq -r '.data.variables | keys[]'
```

Errors come back as HTTP 200 with `.errors[].message`; always check it.
Anything beyond the queries above (mutations, usage) — introspect or read
https://docs.railway.com/reference/public-api first. Do not guess field names.

## Billing model (checked 2026-09-19)

RAM $10/GB/month, CPU $20/vCPU/month, both per-minute on actual use. Egress
$0.05/GB. Ingress and private networking free. Volumes $0.15/GB/month.
Bucket storage $0.015/GB/month with free bucket egress, but a service
uploading to a bucket still pays service egress. Plans: Hobby $5 incl. $5
usage, Pro $20 incl. $20.

Cost levers in that order: idle RAM of always-on services, then egress.
Use `*.railway.internal` hostnames between services so traffic stays private
and free.

## Known projects

### flashcastr (`a8fe4735-4878-4218-ac1a-2093af330d8e`, env `production` `7b9a0be3-cf9a-4988-a95b-b8545d150ad7`)

- Pipeline (repo `gitpancake/flashcastr.services`, auto-deploy on main,
  Dockerfile per app): `flashes.9090` (flash-engine), `images.9093`
  (image-engine), `neynar.9092` (neynar-engine), `flashcastr.api.9094`,
  `agent-invaders`. All five now run the Postgres `flash_jobs` pipeline
  unconditionally — epic `postgres-job-pipeline` shipped 2026-09-20 (PR #29),
  RabbitMQ and the DigitalOcean image-engine droplet are gone. Renamed
  2026-09-19 from `flash.engine.9090` / `image.engine.9093` /
  `neynar.engine.9092`; older tickets and notes use the old names. Private DNS
  and variable references survived the rename.
- Infra: `Postgres`. `RabbitMQ` and `RabbitMQ Web UI` deleted 2026-09-20 after
  PR #29 deployed clean (0 connections, all queues empty, no service still
  carried `RABBITMQ_URL`).
- Observability: none on Railway. `Grafana`, `Prometheus`, `Loki` and their
  volumes deleted 2026-12-03, `LOKI_URL` removed from the four pipeline
  services, `grafana.flashcastr.app` DNS record deleted. Repo
  `gitpancake/flashcastr-grafana-stack` is kept but not deployed. Deleted
  2026-09-19: `Tempo`, `loki-gateway`, `prom-gateway`, `tempo-gateway`,
  `database.engine.9091`.
- Verified 2026-12-03 on CLI 5.77.0 with the interactive session:
  - `railway variable delete -s <svc> KEY` has no `--skip-deploys` and starts
    no deployment. `railway redeploy -s <svc> --from-source -y` then gives a
    real deploy that boots with the new variables (checked inside the
    container with `railway ssh`).
  - `railway ssh` works on 5.77.0 here; it picks up `~/.ssh/id_ed25519.pub`.
  - `railway service delete --service <name> --environment production --yes
    --json` deletes a service and detaches its volume. `railway volume delete
    --volume <name> --yes --json` then soft-deletes the volume: it stays in
    `railway volume list` with a `deletedAt` two days out.
  - `railway usage`, `railway usage projects --project <name> [--period
    previous] [--json]` give the bill, the estimate and per-service cost.
    `railway metrics -s <svc> --since 7d --memory --raw --json` gives the
    time series.
- Built-in observability, set up 2026-12-03 (workspace is Pro: 30-day logs
  and metrics). Monitors on the production dashboard: memory above 2.5 GB,
  CPU above 1 vCPU, volume disk above 40 GB. `flashcastr.api.9094` has a
  deploy healthcheck (`/health`, 120s; it listens on `PORT=8080`). Railway
  healthchecks run at deploy time only, and it collects no app metrics. No
  webhook notification rule exists for this project.
- `railway api '<graphql>'` runs GraphQL on the interactive session;
  `railway api search <term>` / `describe <Type>` inspect the schema. Monitors:
  `observabilityDashboards(environmentId)` lists widgets,
  `observabilityDashboardMonitorCreate(dashboardItemId, input: {config: {type:
  threshold, threshold: {condition: above, threshold: <float>}}})` returns a
  bare Boolean. `serviceInstanceUpdate(serviceId, environmentId, input:
  {healthcheckPath, healthcheckTimeout})` starts no deploy.
- `~/Documents/code/invaders/flashcastr.services` is linked to this project.
- Service names contain dots, so a variable reference must quote the name:
  `${{"flashes.9090".PROXY_LIST}}`. Unquoted, it renders empty with no error.
- `serviceCreate` with a repo source deploys immediately, before
  `dockerfilePath` is set, and that build fails under Railpack. A failed build
  cannot be `railway redeploy`ed; use GraphQL `serviceInstanceDeploy(
  environmentId, serviceId, latestCommit: true)`.
- A variable change can produce a `SKIPPED` deployment (watch patterns): the
  running container keeps its old env. Follow with `railway redeploy -s <svc>
  -y`, and treat `SKIPPED` / `REMOVED` as terminal states in any wait loop.
- Shared (project-level) variables: read with the `variables` query and no
  `serviceId`; write with `variableUpsert` / `variableDelete` and no
  `serviceId` (the CLI cannot). A shared variable CANNOT resolve references to
  a service: `${{Loki.RAILWAY_PRIVATE_DOMAIN}}` inside a shared value renders
  empty with no error (tested 2026-09-19, got `http://:`). Shared values must
  be literals. Always set with `skipDeploys`, then compare the rendered value
  before redeploying anything.
- Delete a service: `mutation { serviceDelete(id: "<serviceId>",
  environmentId: "<envId>") }` returns `true`. Irreversible; confirm first.

The same token also reaches project `open-fi`. Out of scope unless asked.

## Rules

- Read first. Before any mutation state the service, the change, and whether
  it redeploys; confirm with the user unless the brief already authorises it.
- Deleting a service, volume, or database: always confirm, every time.
- After a merge to main, verify the deploy of every touched service:
  `railway deployment list -s <svc> --limit 1`, then logs if not `SUCCESS`.
