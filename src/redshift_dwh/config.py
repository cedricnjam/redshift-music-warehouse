"""Settings for the ETL scripts, loaded lazily so modules can be imported without a config file."""

from __future__ import annotations

import configparser
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    host: str
    db_name: str
    db_user: str
    db_password: str
    db_port: int
    iam_role_arn: str
    log_data: str
    log_jsonpath: str
    song_data: str
    region: str

    @classmethod
    def load(cls, path: str | Path | None = None) -> Settings:
        cfg = configparser.ConfigParser()
        cfg.read(path or os.getenv("DWH_CONFIG", "dwh.cfg"), encoding="utf-8")
        return cls(
            host=cfg["CLUSTER"]["HOST"],
            db_name=cfg["CLUSTER"]["DB_NAME"],
            db_user=cfg["CLUSTER"]["DB_USER"],
            # The password never lives in the file; it comes from the environment.
            db_password=os.environ["DWH_DB_PASSWORD"],
            db_port=int(cfg["CLUSTER"].get("DB_PORT", "5439")),
            iam_role_arn=cfg["IAM_ROLE"]["ARN"],
            log_data=cfg["S3"]["LOG_DATA"],
            log_jsonpath=cfg["S3"]["LOG_JSONPATH"],
            song_data=cfg["S3"]["SONG_DATA"],
            region=cfg["S3"].get("REGION", "us-west-2"),
        )

    def connect_kwargs(self) -> dict:
        return {
            "host": self.host,
            "dbname": self.db_name,
            "user": self.db_user,
            "password": self.db_password,
            "port": self.db_port,
        }
