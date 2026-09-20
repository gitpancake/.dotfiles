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

## CLI (v4.33)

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
- Observability (repo `gitpancake/flashcastr-grafana-stack`): `Grafana`
  (`grafana.flashcastr.app`), `Prometheus`, `Loki`. Deleted 2026-09-19:
  `Tempo`, `loki-gateway`, `prom-gateway`, `tempo-gateway`,
  `database.engine.9091`.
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
- Delete a service: `mutation { serviceDelete(id: "<serviceId>",
  environmentId: "<envId>") }` returns `true`. Irreversible; confirm first.

The same token also reaches project `open-fi`. Out of scope unless asked.

## Rules

- Read first. Before any mutation state the service, the change, and whether
  it redeploys; confirm with the user unless the brief already authorises it.
- Deleting a service, volume, or database: always confirm, every time.
- After a merge to main, verify the deploy of every touched service:
  `railway deployment list -s <svc> --limit 1`, then logs if not `SUCCESS`.
