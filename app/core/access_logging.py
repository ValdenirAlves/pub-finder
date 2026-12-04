import logging


class OmitAccessQueryString(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Uvicorn passes the request target as the third access-log argument.
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, target, version, status = record.args
            if isinstance(target, str):
                record.args = (client, method, target.partition("?")[0], version, status)
        return True
