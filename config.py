import os
import logging
from pathlib import Path
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class Config:
    env_path = Path(__file__).parent / '.env'
    load_dotenv(dotenv_path=env_path)

    TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
    DB_FILE = os.getenv('DB_FILE', 'sales_bot.db')
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    ADMIN_IDS = [int(id.strip()) for id in os.getenv('ADMIN_IDS', '').split(',') if id.strip()]
    DEFAULT_POSITIONS = os.getenv('DEFAULT_POSITIONS', 'Manager,Director,Analyst').split(',')

    @classmethod
    def check_config(cls):
        errors = []

        if not cls.TOKEN:
            errors.append("Telegram bot token not found")

        if not cls.DB_FILE:
            errors.append("Database file path not specified")
        else:
            cls.DB_FILE = str(Path(cls.DB_FILE).absolute())
            db_dir = os.path.dirname(cls.DB_FILE)
            if db_dir and not os.access(db_dir, os.W_OK):
                errors.append(f"No write permission: {db_dir}")

        if errors:
            for error in errors:
                logger.critical(error)
            raise EnvironmentError("Configuration error")

        logging.basicConfig(
            level=cls.LOG_LEVEL,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),
                logging.FileHandler('bot.log', encoding='utf-8')
            ]
        )

        logger.info("Configuration validated")
        logger.debug(f"Database path: {cls.DB_FILE}")
        logger.debug(f"Admin IDs: {cls.ADMIN_IDS}")

        return True

    @classmethod
    def get_db_uri(cls):
        return f"sqlite:///{cls.DB_FILE}"
