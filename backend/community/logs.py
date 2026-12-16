import json
import logging
import time

RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime"}


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)),
            "level": record.levelname,
            "bot": "auxbot",
            "logger": record.name,
            "msg": record.getMessage(),
        }
        data.update({k: v for k, v in vars(record).items() if k not in RESERVED and k != "request"})
        if "user_name" in data:
            data["name"] = data.pop("user_name")
        if record.exc_info:
            data["exc_type"] = record.exc_info[0].__name__
            data["exc_msg"] = str(record.exc_info[1])
            data["traceback"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False, default=str)
