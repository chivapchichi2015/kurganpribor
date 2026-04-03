import logging
from telebot import TeleBot, types
from telebot.types import Message, CallbackQuery

logger = logging.getLogger(__name__)


def setup_handlers(bot: TeleBot, db):
    if not hasattr(bot, 'user_data'):
        bot.user_data = {}

    def is_admin(telegram_id: int) -> bool:
        try:
            employee = db.get_employee_by_telegram_id(telegram_id)
            return employee and employee['is_admin'] == 1
        except Exception as e:
            logger.error(f"Admin check error: {e}")
            return False

    @bot.message_handler(commands=['start'])
    def start(message: Message):
        user_id = message.from_user.id
        employee = db.get_employee_by_telegram_id(user_id)

        if employee:
            bot.reply_to(message, f"Hello, {employee['full_name']}! You are already registered. Use /help")
        else:
            bot.reply_to(message, "Welcome! To register, use /register")

    @bot.message_handler(commands=['help'])
    def help_cmd(message: Message):
        help_text = (
            "Available commands:\n"
            "/start - Start working\n"
            "/register - Register in the system\n"
            "/add_sale - Add a sale\n"
            "/my_stats - My statistics\n"
            "/my_bonuses - My bonuses\n"
            "/leaderboard - Employee rating\n\n"
            "Admin commands:\n"
            "/add_bonus - Add bonus to employee\n"
            "/report - Sales report\n"
            "/set_admin - Assign/remove admin\n"
            "/list_employees - List of employees"
        )
        bot.reply_to(message, help_text)

    @bot.message_handler(commands=['register'])
    def register(message: Message):
        user_id = message.from_user.id
        if db.get_employee_by_telegram_id(user_id):
            bot.reply_to(message, "You are already registered")
            return

        positions = db.get_positions()
        position_names = [pos['name'] for pos in positions]

        if not position_names:
            bot.reply_to(message, "No positions in system. Contact administrator")
            return

        bot.user_data[message.chat.id] = {'position_names': position_names}

        msg = bot.reply_to(message, "Enter your full name:")
        bot.register_next_step_handler(msg, process_name_step)

    def process_name_step(message: Message):
        try:
            full_name = message.text.strip()
            if len(full_name.split()) < 2:
                bot.reply_to(message, "Please enter full name (at least 2 words)")
                bot.register_next_step_handler(message, process_name_step)
                return

            user_data = bot.user_data.get(message.chat.id, {})
            user_data['full_name'] = full_name
            bot.user_data[message.chat.id] = user_data

            markup = types.ReplyKeyboardMarkup(
                one_time_keyboard=True,
                resize_keyboard=True,
                row_width=2
            )

            for position in user_data.get('position_names', []):
                markup.add(types.KeyboardButton(position))

            msg = bot.reply_to(
                message,
                "Select your position:",
                reply_markup=markup
            )
            bot.register_next_step_handler(msg, process_position_step)
        except Exception as e:
            logger.error(f"Error in name step: {e}")
            bot.reply_to(message, "Error processing data. Try /register")

    def process_position_step(message: Message):
        try:
            position_name = message.text
            user_data = bot.user_data.get(message.chat.id, {})
            position_names = user_data.get('position_names', [])

            if position_name not in position_names:
                bot.reply_to(message, "Select position from the list")
                return

            position_id = db.get_position_id(position_name)
            if not position_id:
                bot.reply_to(message, "Position not found")
                return

            full_name = user_data['full_name']
            user_id = message.from_user.id

            employee_id = db.register_employee(user_id, full_name, position_id)

            if employee_id:
                bot.reply_to(
                    message,
                    f"Registration successful\n"
                    f"ID: {employee_id}\n"
                    f"Name: {full_name}\n"
                    f"Position: {position_name}",
                    reply_markup=types.ReplyKeyboardRemove()
                )
            else:
                bot.reply_to(message, "Registration failed")

            if message.chat.id in bot.user_data:
                del bot.user_data[message.chat.id]

        except Exception as e:
            logger.error(f"Error in position step: {e}")
            bot.reply_to(message, "Error processing data")

    @bot.message_handler(commands=['add_sale'])
    def add_sale(message: Message):
        user_id = message.from_user.id
        employee = db.get_employee_by_telegram_id(user_id)

        if not employee:
            bot.reply_to(message, "You are not registered. Use /register")
            return

        msg = bot.reply_to(message, "Enter sale amount:")
        bot.register_next_step_handler(msg, process_sale_step, user_id)

    def process_sale_step(message: Message, user_id: int):
        try:
            amount = float(message.text.replace(',', '.'))
            if amount <= 0:
                bot.reply_to(message, "Amount must be positive")
                bot.register_next_step_handler(message, process_sale_step, user_id)
                return
            success, response = db.add_sale(user_id, amount)

            if success:
                bot.reply_to(message, response)
            else:
                bot.reply_to(message, response)
        except ValueError:
            bot.reply_to(message, "Please enter a number (e.g., 15000 or 12500.50)")
            bot.register_next_step_handler(message, process_sale_step, user_id)
        except Exception as e:
            logger.error(f"Error adding sale: {e}")
            bot.reply_to(message, "Error adding sale")

    @bot.message_handler(commands=['my_stats'])
    def show_stats(message: Message):
        user_id = message.from_user.id
        stats = db.get_stats(user_id)

        if not stats:
            bot.reply_to(message, "Statistics not found. You may not be registered")
            return

        positions = {pos['id']: pos['name'] for pos in db.get_positions()}
        position_name = positions.get(stats['position_id'], "Unknown position")

        avg_sale = stats['total_sales'] / stats['sales_count'] if stats['sales_count'] > 0 else 0

        response = (
            f"Your statistics:\n"
            f"Name: {stats['full_name']}\n"
            f"Position: {position_name}\n"
            f"Total sales: {stats['sales_count']}\n"
            f"Total amount: {stats['total_sales']:.2f} rub\n"
            f"Average check: {avg_sale:.2f} rub"
        )
        bot.reply_to(message, response)

    @bot.message_handler(commands=['my_bonuses'])
    def my_bonuses(message: Message):
        user_id = message.from_user.id
        bonuses = db.get_bonuses(user_id)

        if not bonuses:
            bot.reply_to(message, "You have no bonuses yet")
            return

        response = "Your bonuses:\n\n"
        for bonus in bonuses:
            response += f"- {bonus['type']}: {bonus['value']} rub ({bonus['date']})\n"

        bot.reply_to(message, response)

    @bot.message_handler(commands=['leaderboard'])
    def leaderboard(message: Message):
        top_employees = db.get_leaderboard()
        positions = {pos['id']: pos['name'] for pos in db.get_positions()}

        if not top_employees:
            bot.reply_to(message, "Leaderboard is empty")
            return

        response = "Top sales:\n\n"
        for i, employee in enumerate(top_employees[:10], 1):
            position_name = positions.get(employee['position_id'], "Unknown")
            total_sales = employee['total_sales'] or 0
            response += f"{i}. {employee['full_name']} ({position_name}): {total_sales:.2f} rub\n"

        bot.reply_to(message, response)

    @bot.message_handler(commands=['list_positions'])
    def list_positions(message: Message):
        positions = db.get_positions()

        if not positions:
            bot.reply_to(message, "No position data")
            return

        response = "Position list:\n\n"
        for pos in positions:
            response += f"- {pos['name']} (ID: {pos['id']})\n"

        bot.reply_to(message, response)

    @bot.message_handler(commands=['list_bonus_types'])
    def list_bonus_types(message: Message):
        bonus_types = db.get_bonus_types()

        if not bonus_types:
            bot.reply_to(message, "No bonus type data")
            return

        response = "Bonus types:\n\n"
        for bt in bonus_types:
            response += f"- {bt['name']} (ID: {bt['id']})\n"
            if bt['description']:
                response += f"  Description: {bt['description']}\n"

        bot.reply_to(message, response)

    @bot.message_handler(commands=['add_bonus'])
    def add_bonus_cmd(message: Message):
        if not is_admin(message.from_user.id):
            bot.reply_to(message, "You don't have permission for this command")
            return

        bonus_types = db.get_bonus_types()
        bonus_type_names = [bt['name'] for bt in bonus_types]
        bot.user_data[message.chat.id] = {'bonus_type_names': bonus_type_names}

        msg = bot.reply_to(message, "Enter employee ID:")
        bot.register_next_step_handler(msg, process_bonus_employee_step)

    def process_bonus_employee_step(message: Message):
        try:
            employee_id = int(message.text.strip())
            employee = db.get_employee(employee_id)

            if not employee:
                bot.reply_to(message, f"Employee with ID {employee_id} not found")
                return

            user_data = bot.user_data.get(message.chat.id, {})
            user_data['employee_id'] = employee_id
            bot.user_data[message.chat.id] = user_data

            markup = types.ReplyKeyboardMarkup(
                one_time_keyboard=True,
                resize_keyboard=True,
                row_width=2
            )

            for bonus_type in user_data.get('bonus_type_names', []):
                markup.add(types.KeyboardButton(bonus_type))

            msg = bot.reply_to(
                message,
                "Select bonus type:",
                reply_markup=markup
            )
            bot.register_next_step_handler(msg, process_bonus_type_step)
        except ValueError:
            bot.reply_to(message, "Employee ID must be a number")
        except Exception as e:
            logger.error(f"Error in bonus employee step: {e}")
            bot.reply_to(message, "Error processing data")

    def process_bonus_type_step(message: Message):
        try:
            bonus_name = message.text
            user_data = bot.user_data.get(message.chat.id, {})
            bonus_type_names = user_data.get('bonus_type_names', [])

            if bonus_name not in bonus_type_names:
                bot.reply_to(message, "Select bonus type from the list")
                return

            bonus_type_id = db.get_bonus_type_id(bonus_name)
            if not bonus_type_id:
                bot.reply_to(message, "Bonus type not found")
                return

            user_data['bonus_type_id'] = bonus_type_id
            bot.user_data[message.chat.id] = user_data

            msg = bot.reply_to(
                message,
                "Enter bonus amount:",
                reply_markup=types.ReplyKeyboardRemove()
            )
            bot.register_next_step_handler(msg, process_bonus_amount_step)
        except Exception as e:
            logger.error(f"Error in bonus type step: {e}")
            bot.reply_to(message, "Error processing data")

    def process_bonus_amount_step(message: Message):
        try:
            amount = float(message.text.replace(',', '.'))
            if amount <= 0:
                bot.reply_to(message, "Amount must be positive")
                return

            user_data = bot.user_data.get(message.chat.id, {})
            employee_id = user_data.get('employee_id')
            bonus_type_id = user_data.get('bonus_type_id')

            if not employee_id or not bonus_type_id:
                bot.reply_to(message, "Data error. Start over with /add_bonus")
                return

            bonus_types = db.get_bonus_types()
            bonus_name = next(
                (bt['name'] for bt in bonus_types if bt['id'] == bonus_type_id),
                "Bonus"
            )

            if db.add_bonus(employee_id, bonus_type_id, amount):
                bot.reply_to(message, f"{bonus_name} of {amount:.2f} rub added to employee ID {employee_id}")
            else:
                bot.reply_to(message, "Error adding bonus")

            if message.chat.id in bot.user_data:
                del bot.user_data[message.chat.id]

        except ValueError:
            bot.reply_to(message, "Please enter a number")
        except Exception as e:
            logger.error(f"Error in bonus amount step: {e}")
            bot.reply_to(message, "Error processing data")

    @bot.message_handler(commands=['report'])
    def sales_report(message: Message):
        if not is_admin(message.from_user.id):
            bot.reply_to(message, "You don't have permission for this command")
            return

        keyboard = types.InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            types.InlineKeyboardButton("By day", callback_data='report_day'),
            types.InlineKeyboardButton("By week", callback_data='report_week'),
            types.InlineKeyboardButton("By month", callback_data='report_month')
        )
        bot.reply_to(message, "Select report period:", reply_markup=keyboard)

    @bot.callback_query_handler(func=lambda call: call.data.startswith('report_'))
    def handle_report_callback(call: CallbackQuery):
        period = call.data.split('_')[1]
        report_data = db.get_sales_report(period)

        if not report_data:
            bot.send_message(call.message.chat.id, "No data for report")
            return

        period_name = {
            'day': 'day',
            'week': 'week',
            'month': 'month'
        }.get(period, 'period')

        response = f"Sales report for {period_name}:\n\n"
        for row in report_data:
            response += f"- {row['period']}: {row['total']:.2f} rub\n"

        bot.edit_message_text(
            response,
            call.message.chat.id,
            call.message.message_id
        )

    @bot.message_handler(commands=['set_admin'])
    def set_admin_cmd(message: Message):
        if not is_admin(message.from_user.id):
            bot.reply_to(message, "You don't have permission for this command")
            return

        msg = bot.reply_to(
            message,
            "Enter data in format: employee_id, 1/0 (assign/remove)\n"
            "Example: 5, 1 - assign admin rights to employee ID 5\n"
            "Example: 3, 0 - remove admin rights from employee ID 3"
        )
        bot.register_next_step_handler(msg, process_set_admin_step)

    def process_set_admin_step(message: Message):
        try:
            data = message.text.split(',')
            if len(data) < 2:
                bot.reply_to(message, "Invalid format. Use: ID, 1/0")
                return

            employee_id = int(data[0].strip())
            admin_status = int(data[1].strip())

            if admin_status not in [0, 1]:
                bot.reply_to(message, "Admin status must be 0 or 1")
                return

            employee = db.get_employee(employee_id)
            if not employee:
                bot.reply_to(message, f"Employee with ID {employee_id} not found")
                return

            if db.set_admin(employee_id, bool(admin_status)):
                action = "assigned" if admin_status else "removed"
                bot.reply_to(
                    message,
                    f"Admin rights {action} for employee:\n"
                    f"ID: {employee_id}\n"
                    f"Name: {employee['full_name']}"
                )
            else:
                bot.reply_to(message, "Error updating admin rights")
        except ValueError:
            bot.reply_to(message, "Invalid data format. Use: ID, 1/0")
        except Exception as e:
            logger.error(f"Error changing admin status: {e}")
            bot.reply_to(message, "Error processing data")

    @bot.message_handler(commands=['list_employees'])
    def list_employees(message: Message):
        if not is_admin(message.from_user.id):
            bot.reply_to(message, "You don't have permission for this command")
            return

        employees = db.get_all_employees()
        positions = {pos['id']: pos['name'] for pos in db.get_positions()}

        if not employees:
            bot.reply_to(message, "No registered employees")
            return

        response = "Employee list:\n\n"
        for emp in employees:
            position_name = positions.get(emp['position_id'], "Unknown position")
            admin_status = "Admin" if emp['is_admin'] else "User"
            response += (
                f"ID: {emp['id']}\n"
                f"Name: {emp['full_name']}\n"
                f"Position: {position_name}\n"
                f"Status: {admin_status}\n\n"
            )

        bot.reply_to(message, response)