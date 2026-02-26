import os
from dataclasses import dataclass
from dotenv import load_dotenv


@dataclass
class Config:
    bot_token: str
    admin_id: int
    db_path: str
    fsm_db_path: str
    anthropic_api_key: str


def load_config() -> Config:
    load_dotenv()
    return Config(
        bot_token=os.environ["BOT_TOKEN"],
        admin_id=int(os.environ["ADMIN_ID"]),
        db_path=os.environ.get("DB_PATH", "data/app.db"),
        fsm_db_path=os.environ.get("FSM_DB_PATH", "data/fsm.db"),
        anthropic_api_key=os.environ["ANTHROPIC_API_KEY"],
    )
