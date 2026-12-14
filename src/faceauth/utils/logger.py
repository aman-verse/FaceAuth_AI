import logging


def configure_logging() -> None:
    """Keep diagnostic events on the console only."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
