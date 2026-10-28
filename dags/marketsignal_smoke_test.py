
from datetime import datetime, timezone

from airflow.sdk import dag, task


@dag(
    dag_id="marketsignal_smoke_test",
    schedule=None,
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    tags=["MarketSignal", "testing"],
)
def marketsignal_smoke_test():

    @task
    def check_environment():
        print("MarketSignal Airflow environment is working!")
        return "SUCCESS"

    check_environment()


smoke_test_dag = marketsignal_smoke_test()
