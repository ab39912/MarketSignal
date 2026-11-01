
"""
MarketSignal SEC -> S3 -> Snowflake -> dbt pipeline.
Manual execution for initial validation.
"""

from datetime import datetime, timezone
from pathlib import Path
import os
import subprocess
import sys
import pendulum
from datetime import timedelta

from airflow.sdk import dag, task


ROOT = Path("/opt/airflow/marketsignal")
DBT_DIR = ROOT / "dbt" / "marketsignal"


def execute_command(command, working_directory=ROOT):
    """Execute a command and fail the task if it fails."""

    environment = os.environ.copy()
    environment["PYTHONPATH"] = (
        str(ROOT)
        + os.pathsep
        + environment.get("PYTHONPATH", "")
    )

    subprocess.run(
        command,
        cwd=str(working_directory),
        env=environment,
        check=True,
    )


@dag(
    dag_id="marketsignal_sec_pipeline",
    description="SEC EDGAR to S3, Snowflake, and dbt",
    schedule="0 8 * * *",
    start_date=pendulum.datetime(
        2026, 10, 29, 8, 0,
        tz="America/New_York"
    ),
    catchup=False,
    max_active_runs=1,
    tags=["MarketSignal", "SEC", "Snowflake", "dbt"],
)
def marketsignal_sec_pipeline():

    @task(retries=1)
    def ingest_sec_company_facts():
        execute_command([
            sys.executable,
            "-m",
            "ingestion.sec.ingest_all_companies",
        ])

    @task(retries=1)
    def refresh_snowflake_raw():
        execute_command(
            ["dbt", "run-operation", "refresh_company_facts"],
            working_directory=DBT_DIR,
        )

    @task(retries=1)
    def run_dbt_build():
        execute_command(
            ["dbt", "build"],
            working_directory=DBT_DIR,
        )

    @task(retries=1)
    def verify_pipeline():
        execute_command(
            ["dbt", "run-operation", "verify_marketsignal_pipeline"],
            working_directory=DBT_DIR,
        )


    ingestion = ingest_sec_company_facts()
    raw_refresh = refresh_snowflake_raw()
    dbt_build = run_dbt_build()
    validation = verify_pipeline()

    ingestion >> raw_refresh >> dbt_build >> validation


marketsignal_sec_pipeline()
