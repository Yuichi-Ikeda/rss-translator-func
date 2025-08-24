import logging
import azure.functions as func
from datetime import datetime, timezone, timedelta
from rss_reader import fetch_updates_since

app = func.FunctionApp()

@app.timer_trigger(schedule="0 2 0 * * *", arg_name="myTimer", run_on_startup=False, use_monitor=False) 
def timer_trigger(myTimer: func.TimerRequest) -> None:
    if myTimer.past_due:
        logging.info('The timer is past due!')

    since = datetime.now(timezone.utc) - timedelta(days=1)
    logging.info(f'Fetch RSS Feeds - published since {since.strftime("%Y-%m-%dT00:00:00Z")}')
    fetch_updates_since(since)
    logging.info('timer trigger RSS Feeds function executed.')