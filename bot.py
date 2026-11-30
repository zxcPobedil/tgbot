import asyncio
import logging
import random
import os
import random
import urllib.request
import textwrap
import datetime

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, FSInputFile
from dotenv import load_dotenv
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from PIL import Image, ImageDraw, ImageFont

EMOJIS = ["😗", "😎", "🤣", "💀", "☠️", "⛓️", "🥀", "💸", "🩸", "🖤", "🔪"]

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- НАСТРОЙКИ ---
# ID админа (твой), чтобы бот мог сказать тебе, кто подписался (можно не менять)
ADMIN_ID = 1163162558
SEND_HOUR = 9
SEND_MINUTE = 0

TEMP_DIR = "temp_images"
if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)

LYRICS_FILE = "lyrics.txt"
WEEKDAYS_DIR = "weekdays"
USERS_FILE = "users.txt" # Файл, куда бот будет записывать всех, кто нажал /start

DAYS_OF_WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
RU_DAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]

# --- РАБОТА С ПОЛЬЗОВАТЕЛЯМИ ---
def add_user(user_id):
    """Добавляет ID в файл, если его там еще нет"""
    users = get_all_users()
    if user_id not in users:
        with open(USERS_FILE, "a", encoding="utf-8") as f:
            f.write(f"{user_id}\n")
        return True
    return False

def get_all_users():
    """Возвращает список всех ID"""
    if not os.path.exists(USERS_FILE):
        return []
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        return [int(line.strip()) for line in f if line.strip().isdigit()]

# --- РАБОТА С ТЕКСТОМ И КАРТИНКАМИ ---
def get_random_lyric():
    if not os.path.exists(LYRICS_FILE):
        return "Файл lyrics.txt не найден!"
    with open(LYRICS_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f.readlines() if line.strip()]
    return random.choice(lines) if lines else "В файле нет строчек!"

def download_image():
    url = f"https://picsum.photos/1000/1200?random={random.randint(1, 9999)}"
    file_path = os.path.join(TEMP_DIR, "bg.jpg")
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as response, open(file_path, 'wb') as out_file:
            out_file.write(response.read())
        return file_path
    except Exception as e:
        logger.error(f"Ошибка скачивания: {e}")
        return None

def create_postcard(fake_date=None):
    bg_path = download_image()
    if not bg_path:
        return None

    try:
        img = Image.open(bg_path).convert("RGBA")
        overlay = Image.new('RGBA', img.size, (0, 0, 0, 180)) 
        img = Image.alpha_composite(img, overlay)
        draw = ImageDraw.Draw(img)

        try:
            font_date = ImageFont.truetype("C:\\Windows\\Fonts\\arialbd.ttf", 100) 
            font_day = ImageFont.truetype("C:\\Windows\\Fonts\\arialbd.ttf", 50)  
            font_lyric = ImageFont.truetype("C:\\Windows\\Fonts\\arialbd.ttf", 60) 
        except IOError:
            font_date = ImageFont.load_default()
            font_day = ImageFont.load_default()
            font_lyric = ImageFont.load_default()

        if fake_date == "tomorrow":
            today = datetime.datetime.now() + datetime.timedelta(days=1)
        else:
            today = datetime.datetime.now()

        months = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
        date_text = f"{today.day} {months[today.month - 1]}"  
        full_date = today.strftime("%d.%m.%Y")                
        
        draw.text((img.width / 2, 150), date_text, font=font_date, fill="white", anchor="mm")
        draw.text((img.width / 2, 240), full_date, font=font_day, fill="white", anchor="mm")

        day_index = today.weekday()
        day_filename = f"{DAYS_OF_WEEK[day_index]}.png"
        day_image_path = os.path.join(WEEKDAYS_DIR, day_filename)
        
        if os.path.exists(day_image_path):
            day_img = Image.open(day_image_path).convert("RGBA")
            base_width = 800
            w_percent = (base_width / float(day_img.size[0]))
            h_size = int((float(day_img.size[1]) * float(w_percent)))
            day_img = day_img.resize((base_width, h_size), Image.Resampling.LANCZOS)
            x_position = (img.width - day_img.width) // 2
            y_position = 280 
            img.paste(day_img, (x_position, y_position), day_img)
        else:
            day_text = RU_DAYS[day_index]
            draw.text((img.width / 2, 280), day_text, font=font_day, fill="#B30000", anchor="mm")

        lyric = get_random_lyric()
        wrapped_lines = textwrap.wrap(lyric, width=22)
        text_height = len(wrapped_lines) * 70
        y_position = (img.height - text_height) / 2 + 150

        for line in wrapped_lines:
            draw.text((img.width / 2, y_position), line, font=font_lyric, fill="white", anchor="mm")
            y_position += 75

        output_path = os.path.join(TEMP_DIR, "ready.jpg")
        img.convert("RGB").save(output_path, quality=95)
        return output_path
    except Exception as e:
        logger.error(f"Ошибка при создании: {e}")
        return None

# --- ОТПРАВКА ВСЕМ ---
async def send_daily_postcard(bot: Bot):
    users = get_all_users()
    if not users:
        logger.warning("Нет подписчиков!")
        return

    # Генерируем ОДНУ картинку для всех
    photo_path = create_postcard()
    if not photo_path:
        return

    photo = FSInputFile(photo_path)
    
    for user_id in users:
        try:
            await bot.send_photo(chat_id=user_id, photo=photo)
            logger.info(f"Отправлено {user_id}")
        except Exception as e:
            logger.error(f"Не удалось отправить {user_id}: {e}")

    # Чистим
    os.remove(os.path.join(TEMP_DIR, "bg.jpg"))
    os.remove(os.path.join(TEMP_DIR, "ready.jpg"))

# --- КОМАНДЫ ---
async def cmd_start(message: Message):
    user_id = message.from_user.id
    if add_user(user_id):
        name = message.from_user.first_name
        await message.answer(f"Привет, {name}! 👋\nМне лень присылать тебе фотки @SV1NTCHVZ3RGXXN каждый день... \nТак что будет так... \n /test")
        # Уведомляем админа о новом юзере
        try:
            await message.bot.send_message(ADMIN_ID, f"Новый подписчик: {message.from_user.full_name} (ID: {user_id})")
        except:
            pass
    else:
        await message.answer("я милый😉")

async def cmd_test(message: Message):
    # 1. Отправляем случайный смайлик
    random_emoji = random.choice(EMOJIS)
    await message.answer(random_emoji)
    
    # 2. Генерируем и отправляем картинку
    photo_path = create_postcard()
    if photo_path:
        photo = FSInputFile(photo_path)
        await message.answer_photo(photo=photo)
        # Чистим за собой
        os.remove(os.path.join(TEMP_DIR, "bg.jpg"))
        os.remove(os.path.join(TEMP_DIR, "ready.jpg"))
    else:
        await message.answer("Не удалось сгенерировать картинку.")

async def cmd_tomorrow(message: Message):
    await message.answer("Генерирую на завтра, секунду...")
    photo_path = create_postcard(fake_date="tomorrow")
    if photo_path:
        photo = FSInputFile(photo_path)
        await message.answer_photo(photo=photo)
        os.remove(os.path.join(TEMP_DIR, "bg.jpg"))
        os.remove(os.path.join(TEMP_DIR, "ready.jpg"))

async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    
    dp.message.register(cmd_start, CommandStart())
    dp.message.register(cmd_test, Command("test"))
    dp.message.register(cmd_tomorrow, Command("tomorrow"))

    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_daily_postcard, 'cron', hour=SEND_HOUR, minute=SEND_MINUTE, args=(bot,))
    scheduler.start()
    
    logger.info("Бот запущен! Ждем подписчиков...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())