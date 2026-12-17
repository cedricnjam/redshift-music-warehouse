# Redshift Music Warehouse

[![CI](https://github.com/cedricnjam/redshift-music-warehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/cedricnjam/redshift-music-warehouse/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![AWS](https://img.shields.io/badge/AWS-Redshift%20%7C%20S3%20%7C%20IAM-FF9900)
![License](https://img.shields.io/badge/license-MIT-green)

A cloud data warehouse for music-streaming analytics. JSON song metadata and user activity logs in Amazon S3 are staged into Amazon Redshift with `COPY`, then transformed into a star schema. A boto3 provisioning script creates and tears down the IAM role, security group and cluster.

## Business Context

A streaming startup stores its catalogue and activity logs as JSON in S3. Analysts need a queryable warehouse to understand what users listen to and when. This project loads that data into Redshift and models it for song-play analysis.

## System Architecture

```mermaid
flowchart LR
    S3L[(S3: log_data + jsonpath)] -->|COPY via IAM role| SE[staging_events]
    S3S[(S3: song_data)] -->|COPY via IAM role| SS[staging_songs]
    subgraph Redshift
      SE --> T[SQL transforms]
      SS --> T
      T --> F[songplays]
      T --> U[users]
      T --> SO[songs]
      T --> A[artists]
      T --> TI[time]
    end
    IAC[iac.py - boto3] -.provisions.-> Redshift
```

Staging tables mirror the raw files. The ELT step runs inside Redshift, loading dimensions first and the fact table last.

## Data Modeling

| Table | Distribution | Sort key | Notes |
|---|---|---|---|
| `songplays` (fact) | `DISTKEY(song_id)` | `start_time` | Unmatched events keep `NULL` song and artist ids (left join on title, artist and duration within one second) |
| `songs` | `DISTKEY(song_id)` | `song_id` | Co-located with the fact table on the common join |
| `users` | `DISTSTYLE ALL` | `user_id` | Latest `level` per user |
| `artists` | `DISTSTYLE ALL` | `artist_id` | One row per artist |
| `time` | `DISTSTYLE ALL` | `start_time` | Hour, day, week, month, year, weekday |

Column encodings are left to Redshift. Primary keys are informational in Redshift, so every dimension insert excludes keys that already exist.

## Project Structure

```
.
├── src/redshift_dwh/
│   ├── config.py          # settings loaded lazily; password from environment
│   ├── sql_queries.py     # DDL and ELT SQL, COPY statements built at run time
│   ├── create_tables.py
│   ├── etl.py             # COPY, transform, row-count validation
│   └── iac.py             # IAM role, security group and cluster provisioning
├── tests/
├── dwh.cfg.example
├── cluster.config.example
└── docs/
```

## Configuration

```bash
cp dwh.cfg.example dwh.cfg
cp cluster.config.example cluster.config
export REDSHIFT_MASTER_PASSWORD='<choose a strong password>'
export DWH_DB_PASSWORD="$REDSHIFT_MASTER_PASSWORD"
```

No credentials are stored in files. AWS access uses boto3's default credential chain, and the database password comes from the environment. The security group rule must be restricted to your own IP in `cluster.config`.

## How to Run

Provisioning creates billable AWS resources. Review `cluster.config` first and delete the cluster when finished.

```bash
pip install -e ".[dev]"
make cluster-up     # IAM role, security group and encrypted cluster
make tables         # recreate staging and star-schema tables
make etl            # COPY from S3, transform, validate row counts
make cluster-down   # delete cluster, security group and role
```

## Testing

```bash
make test
make lint
```

The eight unit tests check SQL structure (distribution styles, load order, duplicate guards), that importing the SQL module needs no config file, that `COPY` statements use an IAM role and never access keys, that the password must come from the environment, and that the provisioning script compiles and contains no embedded credentials. The SQL and the provisioning script were not run against a real AWS account while preparing this version, so the Redshift-specific statements remain unverified end to end.

## Changes from the Original Project

- Package layout with lazy configuration. The original read `dwh.cfg` at import time, which made the module untestable.
- Removed plaintext AWS keys and database passwords from configuration files; the cluster is created with encryption enabled and honours the configured port.
- `COPY` uses an IAM role in the configured region.
- Fixed column-name typos (`firsname`) and `EXTRACT(WEEKS ...)`; the fact load now takes the latest user level and de-duplicates artists.
- Revised distribution and sort keys, replaced hard-coded encodings, and added idempotent loads plus a post-load row-count check.

## Limitations

- The source buckets are public Udacity course buckets that may change or disappear. Use your own copy of the data for anything lasting.
- Single-node cluster defaults are for demonstration only.
- Infrastructure is scripted with boto3 rather than Terraform or CloudFormation.

## Credits and License

Derived from [san089/Udacity-Data-Engineering-Projects](https://github.com/san089/Udacity-Data-Engineering-Projects) by Sanchit Kumar (MIT License, 2020), based on a Udacity Data Engineering Nanodegree exercise. The original notice is preserved in [LICENSE](LICENSE). `docs/iac-original-notes.md` is the original provisioning write-up kept for reference.

## Maintainer

Cedric Njamen - [github.com/cedricnjam](https://github.com/cedricnjam) - cedric.njamen.pro@gmail.com
