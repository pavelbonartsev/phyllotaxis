import sqlite3
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import logging

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = "8349698596:AAF1vFldbMd_ko2PfzlR2trdLJ4l1hr3EYk"
ADMIN_IDS = [5491044438]

OBSERVATION_CATEGORIES = {
    'nature': 'Природа',
    'art': 'Искусство и дизайн',
    'architecture': 'Архитектура',
    'human_body': 'Тело человека',
    'science_tech': 'Наука и техника',
    'everyday_life': 'Быт и повседневность',
    'mathematics': 'Математические закономерности',
    'unexpected': 'Неожиданные проявления'
}

REASONING_CATEGORIES = {
    'philosophical': 'Философское',
    'mathematical': 'Математическое',
    'physical': 'Физическое',
    'biological': 'Биологическое',
    'aesthetic': 'Эстетическое',
    'technical': 'Техническое',
    'historical': 'Историческое',
    'other': 'Другое'
}

def init_db():
    conn = sqlite3.connect('golden_ratio.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS observations
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  username TEXT,
                  category TEXT,
                  datetime_observed TEXT,
                  location TEXT,
                  comments TEXT,
                  timestamp DATETIME)''')
    c.execute('''CREATE TABLE IF NOT EXISTS reasonings
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  username TEXT,
                  category TEXT,
                  datetime_reasoned TEXT,
                  location TEXT,
                  comments TEXT,
                  rating INTEGER,
                  timestamp DATETIME)''')
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY,
                  username TEXT,
                  first_name TEXT,
                  last_name TEXT,
                  joined_date DATETIME)''')
    conn.commit()
    conn.close()

def get_user_discoveries_count(user_id, table):
    conn = sqlite3.connect('golden_ratio.db')
    c = conn.cursor()
    c.execute(f"SELECT COUNT(*) FROM {table} WHERE user_id = ?", (user_id,))
    count = c.fetchone()[0]
    conn.close()
    return count

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = sqlite3.connect('golden_ratio.db')
    c = conn.cursor()
    c.execute('INSERT OR IGNORE INTO users (user_id, username, first_name, last_name, joined_date) VALUES (?, ?, ?, ?, ?)',
              (user.id, user.username, user.first_name, user.last_name, datetime.now()))
    conn.commit()
    conn.close()
    await update.message.reply_text(
        f'Добро пожаловать, {user.first_name}!\n\n'
        'Этот бот собирает наблюдения и рассуждения о золотом сечении.\n\n'
        'Команды:\n'
        '/add - Добавить новую запись\n'
        '/my - Мои записи\n'
        '/stats - Статистика\n'
        '/help - Помощь'
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        'Вы можете добавлять два типа записей:\n'
        '- Наблюдение: реальный случай проявления золотого сечения.\n'
        '- Рассуждение: ваша мысль, гипотеза или анализ.\n\n'
        'Все поля кроме категории необязательны — их можно пропустить.\n'
        'Используйте /add чтобы начать.'
    )

async def add_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton('Наблюдение', callback_data='type_observation')],
        [InlineKeyboardButton('Рассуждение', callback_data='type_reasoning')]
    ]
    await update.message.reply_text('Выберите тип записи:', reply_markup=InlineKeyboardMarkup(keyboard))
    return 'CHOOSE_TYPE'

async def type_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    entry_type = query.data.replace('type_', '')
    context.user_data['entry_type'] = entry_type
    categories = OBSERVATION_CATEGORIES if entry_type == 'observation' else REASONING_CATEGORIES
    keyboard = []
    row = []
    for i, (key, value) in enumerate(categories.items()):
        row.append(InlineKeyboardButton(value, callback_data=f'cat_{key}'))
        if (i + 1) % 2 == 0:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton('Пропустить', callback_data='cat_skip')])
    await query.edit_message_text('Выберите категорию:', reply_markup=InlineKeyboardMarkup(keyboard))
    return 'CHOOSE_CATEGORY'

async def category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    cat_key = query.data.replace('cat_', '')
    if cat_key == 'skip':
        context.user_data['category'] = None
    else:
        context.user_data['category'] = cat_key
    await query.edit_message_text('Укажите дату и время (например: вчера вечером, 15 марта 2025, любое описание) или нажмите Пропустить.')
    keyboard = [[InlineKeyboardButton('Пропустить', callback_data='skip_datetime')]]
    await query.message.reply_text('Введите время/дату:', reply_markup=InlineKeyboardMarkup(keyboard))
    return 'GET_DATETIME'

async def skip_datetime_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['datetime'] = None
    await ask_location(query)

async def get_datetime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['datetime'] = update.message.text
    await ask_location(update.message)

async def ask_location(message):
    keyboard = [[InlineKeyboardButton('Пропустить', callback_data='skip_location')]]
    await message.reply_text('Укажите место (географическое или контекст) или Пропустить:', reply_markup=InlineKeyboardMarkup(keyboard))
    return 'GET_LOCATION'

async def skip_location_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['location'] = None
    await ask_comments(query)

async def get_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['location'] = update.message.text
    await ask_comments(update.message)

async def ask_comments(message):
    keyboard = [[InlineKeyboardButton('Пропустить', callback_data='skip_comments')]]
    await message.reply_text('Добавьте комментарии, описание или Пропустить:', reply_markup=InlineKeyboardMarkup(keyboard))
    return 'GET_COMMENTS'

async def skip_comments_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data['comments'] = None
    if context.user_data['entry_type'] == 'reasoning':
        await ask_rating(query)
    else:
        await save_entry(query)

async def get_comments(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['comments'] = update.message.text
    if context.user_data['entry_type'] == 'reasoning':
        await ask_rating(update.message)
    else:
        await save_entry(update.message)

async def ask_rating(message):
    keyboard = []
    for i in range(1, 6):
        keyboard.append([InlineKeyboardButton(str(i), callback_data=f'rating_{i}')])
    keyboard.append([InlineKeyboardButton('Пропустить', callback_data='rating_skip')])
    await message.reply_text('Оцените рассуждение (от 1 до 5) или Пропустить:', reply_markup=InlineKeyboardMarkup(keyboard))
    return 'GET_RATING'

async def rating_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    rating = query.data.replace('rating_', '')
    if rating == 'skip':
        context.user_data['rating'] = None
    else:
        context.user_data['rating'] = int(rating)
    await save_entry(query)

async def save_entry(message_or_query):
    user = message_or_query.from_user if hasattr(message_or_query, 'from_user') else message_or_query.message.from_user
    data = context.user_data
    conn = sqlite3.connect('golden_ratio.db')
    c = conn.cursor()
    if data['entry_type'] == 'observation':
        c.execute('''INSERT INTO observations
                     (user_id, username, category, datetime_observed, location, comments, timestamp)
                     VALUES (?, ?, ?, ?, ?, ?, ?)''',
                  (user.id, user.username, data.get('category'), data.get('datetime'),
                   data.get('location'), data.get('comments'), datetime.now()))
    else:
        c.execute('''INSERT INTO reasonings
                     (user_id, username, category, datetime_reasoned, location, comments, rating, timestamp)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  (user.id, user.username, data.get('category'), data.get('datetime'),
                   data.get('location'), data.get('comments'), data.get('rating'), datetime.now()))
    conn.commit()
    conn.close()
    context.user_data.clear()
    if hasattr(message_or_query, 'edit_message_text'):
        await message_or_query.edit_message_text('Запись сохранена. Спасибо!')
    else:
        await message_or_query.reply_text('Запись сохранена. Спасибо!')
    return ConversationHandler.END

async def my_entries(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = sqlite3.connect('golden_ratio.db')
    c = conn.cursor()
    c.execute('''SELECT id, category, datetime_observed, location, comments, timestamp FROM observations
                 WHERE user_id = ? ORDER BY timestamp DESC LIMIT 5''', (user.id,))
    obs = c.fetchall()
    c.execute('''SELECT id, category, datetime_reasoned, location, comments, rating, timestamp FROM reasonings
                 WHERE user_id = ? ORDER BY timestamp DESC LIMIT 5''', (user.id,))
    reas = c.fetchall()
    conn.close()
    text = 'Ваши последние записи:\n\n'
    if obs:
        text += '--- Наблюдения ---\n'
        for o in obs:
            text += f'#{o[0]} | {o[1]}\n  Время: {o[2] or "—"}\n  Место: {o[3] or "—"}\n  Комм: {o[4] or "—"}\n  Добавлено: {o[5][:10]}\n\n'
    if reas:
        text += '--- Рассуждения ---\n'
        for r in reas:
            text += f'#{r[0]} | {r[1]}\n  Время: {r[2] or "—"}\n  Место: {r[3] or "—"}\n  Комм: {r[4] or "—"}\n  Оценка: {r[5] if r[5] else "—"}\n  Добавлено: {r[6][:10]}\n\n'
    if not obs and not reas:
        text = 'У вас пока нет записей. Используйте /add'
    await update.message.reply_text(text)

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect('golden_ratio.db')
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM observations")
    obs_count = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM reasonings")
    reas_count = c.fetchone()[0]
    c.execute("SELECT COUNT(DISTINCT user_id) FROM observations UNION SELECT COUNT(DISTINCT user_id) FROM reasonings")
    users = c.fetchall()
    unique_users = max([u[0] for u in users]) if users else 0
    conn.close()
    await update.message.reply_text(
        f'Статистика:\n'
        f'Наблюдений: {obs_count}\n'
        f'Рассуждений: {reas_count}\n'
        f'Участников: {unique_users}'
    )

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text('Доступ запрещён')
        return
    await update.message.reply_text('Панель администратора. Функции в разработке.')

def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('help', help_command))
    app.add_handler(CommandHandler('my', my_entries))
    app.add_handler(CommandHandler('stats', stats))
    app.add_handler(CommandHandler('admin', admin))
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('add', add_entry)],
        states={
            'CHOOSE_TYPE': [CallbackQueryHandler(type_callback, pattern='^type_')],
            'CHOOSE_CATEGORY': [CallbackQueryHandler(category_callback, pattern='^cat_')],
            'GET_DATETIME': [
                CallbackQueryHandler(skip_datetime_callback, pattern='^skip_datetime$'),
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_datetime)
            ],
            'GET_LOCATION': [
                CallbackQueryHandler(skip_location_callback, pattern='^skip_location$'),
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_location)
            ],
            'GET_COMMENTS': [
                CallbackQueryHandler(skip_comments_callback, pattern='^skip_comments$'),
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_comments)
            ],
            'GET_RATING': [
                CallbackQueryHandler(rating_callback, pattern='^rating_'),
            ],
        },
        fallbacks=[CommandHandler('cancel', lambda u,c: u.message.reply_text('Добавление отменено'))],
    )
    app.add_handler(conv_handler)
    print('Бот запущен')
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
