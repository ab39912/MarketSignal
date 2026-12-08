# MarketSignal

**An SEC EDGAR data pipeline for company research.** MarketSignal turns public financial disclosures into two things an analyst can use together: structured financial metrics and searchable filing sections.

## Why I built it

SEC filings have the numbers and the narrative, but getting them into the same analysis takes work. Company Facts provides structured financial disclosures; the filings themselves add context that doesn’t fit in a table. I built MarketSignal to collect both, organize them by company and reporting period, and make the results reusable across research questions.

**Example research question:** How did a group of companies’ operating margins change over time, and what explanations did management give in its filings? The financial tables support the comparison; the filing sections provide the source text to investigate it. This is an example workflow, not a published investment analysis.

## Architecture

```mermaid
flowchart LR
    A["SEC EDGAR<br/>Company Facts API"] --> B["Python<br/>Fetch structured facts"]
    C["SEC EDGAR<br/>Company filings"] --> D["Python<br/>Download, parse, extract sections"]
    B --> E["Amazon S3<br/>Raw and processed data"]
    D --> E
    E --> F["Snowflake<br/>Raw tables"]
    F --> G["dbt<br/>Staging and cleanup"]
    G --> H["dbt<br/>Company and research tables"]
    H --> I["SQL analysis<br/>Financial comparisons and filing review"]
    J["Apache Airflow<br/>Local orchestration development"] -.-> B
```

The solid arrows show the data path. The dotted arrow marks local orchestration work, not a hosted production scheduler.

## How the pipeline works

| Stage | What it does | Where to look |
| --- | --- | --- |
| SEC ingestion | Fetches structured company facts and finds, downloads, and parses selected filings. | [`ingestion/sec/`](ingestion/sec/) |
| Object storage | Stores source data and processed filing text in Amazon S3. | [`storage/s3.py`](storage/s3.py) |
| Warehouse loading | Creates Snowflake stages and raw tables and loads the two data streams. | [`snowflake/sql/`](snowflake/sql/) |
| Transformation | Uses dbt to stage the raw data and build research-ready tables. | [`dbt/marketsignal/models/`](dbt/marketsignal/models/) |

## Research tables

| Model | What it lets you do |
| --- | --- |
| `dim_company` | Use a common company dimension when joining data across sources. |
| `fact_company_fundamentals` | Query reported financial facts by company and period. |
| `fact_filing_sections` | Retrieve the filing text that provides context alongside the numbers. |

## Data quality and interpretation

- Keep the raw, staging, and research layers separate so transformation logic is easier to inspect.
- Run dbt tests against the modeled data. Six tests passed in a development run; this is not a claim of full data coverage.
- Compare units and reporting periods before comparing companies. A quarterly fact and a year-to-date fact are not interchangeable.
- Treat filing text as evidence of what a company disclosed, not as independent proof of the cause of a financial change.

## How to review or run it

**Review the code:** Start with [company facts ingestion](ingestion/sec/company_facts.py), then [filing section extraction](ingestion/sec/filing_sections.py), and finally the [dbt research models](dbt/marketsignal/models/).

**Run against your own infrastructure:** Configure the company universe in [`config/companies.yml`](config/companies.yml), set up an S3 bucket and Snowflake environment, and review the [Snowflake setup and loading scripts](snowflake/sql/). After the raw tables are loaded, configure your own dbt profile and run the following from `dbt/marketsignal/`:

```bash
dbt debug
dbt build
```

Reproducing the pipeline requires your own AWS and Snowflake access. The code can be reviewed without either.

## Scope

This is a development project, not a live market data service. It uses a configured company universe and selected filings rather than a complete historical EDGAR backfill. Airflow runs locally for development. The core work shown here is the ingestion, warehouse loading, and transformation of SEC data.

**Stack:** Python · Amazon S3 · Snowflake · dbt · Apache Airflow  
**Source:** [SEC EDGAR](https://www.sec.gov/edgar/search/)