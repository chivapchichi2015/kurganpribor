import logging
import sys
from telebot import TeleBot
from telebot.apihelper import ApiException
from config import Config
from handlers import setup_handlers
from sales_database import Database

logger = logging.getLogger(__name__)


def main():
    try:
        logger.info("=" * 50)
        logger.info("Starting sales bot")
        logger.info("=" * 50)

        Config.check_config()

        bot = TeleBot(
            Config.TOKEN,
            parse_mode='HTML',
            threaded=True,
            num_threads=5
        )

        bot.user_data = {}

        logger.info(f"Initializing database: {Config.DB_FILE}")
        try:
            db = Database(Config.DB_FILE)
            logger.info("Database initialized successfully")
        except Exception as db_error:
            logger.critical(f"Database initialization error: {db_error}")
            raise

        logger.info("Registering command handlers...")
        setup_handlers(bot, db)
        logger.info("Handlers registered successfully")

        try:
            bot_info = bot.get_me()
            logger.info(f"Bot running: @{bot_info.username} ({bot_info.id})")
            logger.info(f"Token: {Config.TOKEN[:5]}...{Config.TOKEN[-3:]}")
        except ApiException as e:
            logger.warning(f"Failed to get bot info: {e}")

        logger.info("Bot entering polling mode...")
        bot.infinity_polling(
            skip_pending=True,
            restart_on_change=True,
            logger_level=logging.WARNING
        )

    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.critical(f"CRITICAL ERROR: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if 'db' in locals():
            db.close()
        logger.info("=" * 50)
        logger.info("Bot stopped")
        logger.info("=" * 50)


if __name__ == "__main__":
    main()