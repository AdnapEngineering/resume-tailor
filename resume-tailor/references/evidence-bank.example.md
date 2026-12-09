<!--
WORKED EXAMPLE (a fictional software engineer). Your own evidence bank lives in
~/.config/resume-tailor/evidence-bank.md, drafted from your resume by
scripts/init_profile.py. Use this file to see what a filled-in entry looks like:
the same Claim / Ceiling / Do-not-write shape works for any career.
-->
# Evidence bank — verified claims and their locked attribution

Every factual sentence in a resume variant (or cover letter) comes from this
file. If a claim isn't here, it doesn't go in the document. This exists
because the failure mode under drafting pressure is upgrading language —
"contributed to" becomes "built," "the frontend of X" becomes "X" — and a
hiring manager who probes a resume's claims in a screen will find the gap.

## Contents
- [How to use this](#how-to-use-this)
- [Company A — Role / Team](#company-a--role--team)
- [Company B — Earlier Role](#company-b--earlier-role)
- [Off-resume evidence (swap-in pool)](#off-resume-evidence-swap-in-pool)
- [Skills and years](#skills-and-years)
- [Company / industry exclusions](#company--industry-exclusions)
- [Open metric gaps — never fill these](#open-metric-gaps--never-fill-these)
- [Angles: one fact, several true framings](#angles-one-fact-several-true-framings)
- [Requirement → evidence map](#requirement--evidence-map)

---

## How to use this

Each entry gives the **claim**, the **attribution ceiling** (the strongest
honest phrasing), and where relevant a **do not write** line showing the
overreach to avoid. Rephrase freely for clarity — but never past the ceiling.
Quoted phrasings are ceilings.

**Dates & Titles:**
- **[Company A]:** `[MM/YYYY - MM/YYYY]`, `[Official Title(s)]`.
- **[Company B]:** `[MM/YYYY - MM/YYYY]`, `[Official Title(s)]`.

---

## Company A — Role / Team

**Project 1: [e.g. Event Streaming Pipeline]**
- **Claim:** Designed and built the shipment-tracking pipeline on Kafka and Go
  that ingests carrier GPS and EDI updates, handling 40M+ events per day with
  exactly-once writes to PostgreSQL and replacing a 15-minute polling job with
  sub-minute status updates for 2,300+ shipper accounts.
- **Ceiling:** Designed and built end to end. The 40M+ figure is a daily peak
  from the Kafka consumer-lag dashboard, not an average. "Exactly-once"
  applies to the PostgreSQL writes only, not to the carrier feeds.
- **Do not write:** "processes 40M events per second," "real-time" (it is
  sub-minute), or "exactly-once delivery end to end."

**Project 2: [e.g. API Latency Work]**
- **Claim:** Cut p99 latency on the rate-quote API from 850ms to 190ms by
  moving lane pricing into a Redis read-through cache, batching carrier
  lookups over gRPC, and rewriting 6 hot PostgreSQL queries.
- **Ceiling:** Both numbers were measured in Grafana over the same 30-day
  window, so "from 850ms to 190ms" is allowed. The cut applies to the
  rate-quote API only, not the platform.
- **Do not write:** "cut platform latency 78%" or "sub-200ms APIs."

**Project 3: [e.g. Database Sharding Migration]**
- **Claim:** Led the migration of a 4TB shipments table to hash-partitioned
  PostgreSQL shards (team of 3), using Debezium change data capture and dual
  writes to cut over with zero downtime and no lost events.
- **Ceiling:** "Led" a 3-person workstream. Keep `(team of 3)` whenever the
  migration is claimed. Never "managed."
- **Do not write:** "Architected the company's data platform" or "managed a
  team of 3."

**Project 4: [e.g. Reliability & Platform Migration]**
- **Claim:** Defined SLOs and error budgets for 9 platform services and ran
  blameless incident reviews that cut Sev-2 pages 45% over two quarters.
  Moved 14 services from EC2 to Kubernetes (EKS) with Terraform, Helm, and
  Argo CD, cutting deploy time from 40 minutes to 8 minutes.
- **Ceiling:** The 45% is a relative drop with no recorded baseline count.
  The Kubernetes move followed a cluster design by the infrastructure team;
  the candidate migrated the services, not the cluster.
- **Do not write:** "Designed the Kubernetes platform" or "cut pages from
  40 to 22 per month."

---

## Company B — Earlier Role

**Project 5: [e.g. Clinical Data Ingestion]**
- **Claim:** Built a Python and FastAPI service that ingests HL7 and FHIR
  records from 60+ hospital partners, normalizing 3M+ patient encounters per
  month. Rebuilt the nightly claims ETL in Airflow with incremental Snowflake
  loads, cutting runtime from 6 hours to 70 minutes.
- **Ceiling:** Sole backend owner of the ingestion service. This is the only
  production Python experience; Company A work is Go.

---

## Off-resume evidence (swap-in pool)

Real work that didn't fit on the base resume. A variant can swap one of
these in for a weaker bullet when a posting asks for it; the gate accepts
its figures because they're recorded here.

**Company A: Internal developer CLI**
- **Claim:** Built a Go CLI that scaffolds new services from a template
  repo, adopted by 5 product teams and cutting new-service setup from two
  days to under an hour.
- **Ceiling:** Built and maintained it alone. "Adopted by 5 teams" means 5
  teams used it for at least one new service, not that it became the
  company standard.
- **Do not write:** "company-wide developer platform" or "standardized
  service creation across engineering."

---

## Skills and years

<!-- CUSTOMIZE: Categorize every technology into one of three tiers:
1. Verified production surface (can appear in summary, bullets, and skills table)
2. Skills-list-only (light exposure, scripting, or personal projects — listed in
   skills_only in your config.json so they never creep into work bullets)
3. Off-surface (technologies you have NOT used — listed in off_surface in
   your config.json so the gate fails if an LLM hallucinates them onto your resume)
-->

**Total experience:** `[X]` years total (`[Y]` years at Company A, `[Z]` years
at Company B).

### 1. Verified production stack (bullets, summary, and skills table)
- **Languages:** Go (`[X]` yrs, Company A only), Python (`[X]` yrs, Company B only), Java (`[X]` yrs, earliest role), SQL.
- **APIs & Services:** REST, gRPC & Protocol Buffers, OpenAPI, FastAPI, Spring Boot, idempotency keys.
- **Data & Streaming:** PostgreSQL (partitioning, sharding), Redis, Kafka, Debezium, Airflow, Snowflake.
- **Infrastructure:** AWS (EKS, RDS, SQS, S3), Kubernetes, Docker, Terraform, Helm, Argo CD, GitHub Actions.
- **Reliability:** Prometheus, Grafana, OpenTelemetry, SLOs & error budgets, PagerDuty.

### 2. Skills-list-only (`skills_only` in `config.json` — never in bullets or summary)
- `Bash (scripting)` — always include `(scripting)` qualifier
- `Lambda`, `k6`, `Vault`, `Rust (personal projects)`, `ClickHouse (personal projects)`

### 3. Off-surface (`off_surface` in `config.json` — never anywhere on the page)
- `Scala`, `Spark`, `Flink`, `Cassandra`, `MongoDB`, `DynamoDB`, `GCP`, `Azure`, `Istio`, `Pulsar`, `RabbitMQ`, `Elixir`, `C++`, `Datadog`.

---

## Company / industry exclusions

<!-- CUSTOMIZE: Note any companies or industries you skip in step 2 of the workflow,
or write "None." -->
- Defense contractors (e.g. `Acme Defense`): mirrored in `excluded_companies`
  in `config.json`. The skill flags a hit and asks before building a
  variant, unless the user explicitly queued that job.

---

## Open metric gaps — never fill these

Flag them to the user instead of estimating. A resume is a document the
candidate will be asked to defend out loud.

- Baseline Sev-2 page count behind the 45% drop
- Exact row count moved in the sharding migration (only the 4TB size is recorded)
- Dollar amount behind the 22% compute-spend reduction
- Measured MTTR change from the SLO work (if only a target exists, keep `"designed for"`)
- Average (not peak) daily event volume on the tracking pipeline

---

## Angles: one fact, several true framings

Pick the framing the posting values (step 5). Each angle stays inside the
item's ceiling; none adds a fact.

| Item | Angle → what leads |
|---|---|
| Shipment-tracking pipeline | **Scale** → 40M+ events per day. **Event-driven design** → Kafka consumers, exactly-once PostgreSQL writes. **Customer impact** → 15-minute polling replaced with sub-minute updates for 2,300+ accounts. |
| Sharding migration | **Data/storage** → 4TB table, hash-partitioned PostgreSQL. **Migration/reliability** → Debezium CDC, dual writes, zero downtime. **Leadership** → led a 3-person workstream. |
| Rate-quote API | **Performance** → p99 from 850ms to 190ms. **Caching** → Redis read-through cache. **Query tuning** → 6 hot queries rewritten against composite indexes. |

---

## Requirement → evidence map

Fast lookup when mapping a JD's bullets to verified material.

| JD asks for | Reach for |
|---|---|
| Distributed systems, event streaming, Kafka | 40M+ events/day shipment-tracking pipeline (Kafka, Go, exactly-once PostgreSQL writes) |
| API performance, caching, latency | Rate-quote API p99 from 850ms to 190ms (Redis cache, gRPC batching, query rewrites) |
| Databases at scale, migrations | 4TB PostgreSQL sharding migration with Debezium CDC, zero downtime `(team of 3)` |
| Reliability, SRE, on-call | SLOs and error budgets for 9 services; Sev-2 pages cut 45%; Prometheus, Grafana, OpenTelemetry |
| Kubernetes, infrastructure as code | 14 services moved to EKS with Terraform, Helm, Argo CD; deploys from 40 to 8 minutes |
| Data pipelines, ETL | Airflow claims ETL from 6 hours to 70 minutes; FHIR/HL7 ingestion for 60+ hospitals |
| Security, compliance, regulated data | HIPAA audit logging and field-level encryption; closed SOC 2 Type II backend findings; ACH reconciliation |
| Mentorship, technical leadership | Mentored 4 engineers; authored API design guidelines; 30+ backend interviews |
