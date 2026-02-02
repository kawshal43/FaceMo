# facemo/logging_setup.py
import logging
from pathlib import Path

def setup_logging(level=logging.INFO) -> None:
    log_dir = Path("facemo/data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / "facemo.log"

    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
