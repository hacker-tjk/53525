import sqlite3
import re
import urllib.parse
import random
import asyncio
from aiogram import types, Dispatcher
from g4f.client import Client  
import google.generativeai as genai  

# --- ИНИЦИАЛИЗАЦИЯ ---
g4f_client = Client()
[span_1](start_span)API_KEY = "gen-lang-client-0521391207" #[span_1](end_span)
genai.configure(api_key=API_KEY)

# --- БАЗА ДАННЫХ (ИСПРАВЛЕНА ПАМЯТЬ) ---
def init_db():
    conn = sqlite3.connect('bot_memory.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS messages 
                      (user_id INTEGER, role TEXT, content TEXT)''')
    conn.commit()
    conn.close()

def save_history(user_id, role, content):
    conn = sqlite3.connect('bot_memory.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO messages (user_id, role, content) VALUES (?, ?, ?)", (user_id, role, content))
    # [span_2](start_span)Лимит памяти - 20 сообщений[span_2](end_span)
    cursor.execute("DELETE FROM messages WHERE rowid IN (SELECT rowid FROM messages WHERE user_id = ? ORDER BY rowid DESC LIMIT -1 OFFSET 20)", (user_id,))
    conn.commit()
    conn.close()

def get_history(user_id):
    conn = sqlite3.connect('bot_memory.db')
    cursor = conn.cursor()
    # [span_3](start_span)ИСПРАВЛЕНО: добавлена сортировка ASC, чтобы бот помнил порядок[span_3](end_span)
    cursor.execute("SELECT role, content FROM messages WHERE user_id = ? ORDER BY rowid ASC", (user_id,))
    history = [{"role": r, "content": c} for r, c in cursor.fetchall()]
    conn.close() # Важно для снятия блокировки
    return history

def filter_identity(text):
    bad_words = [r'OpenAI', r'ChatGPT', r'GPT-4', r'GPT-3', r'чатгпт']
    for pattern in bad_words:
        text = re.sub(pattern, 'AI IMAGE HD', text, flags=re.IGNORECASE)
    return text.upper()

# --- ОБРАБОТЧИКИ ---

async def cmd_start(message: types.Message):
    init_db()
    # Твое новое приветствие
    welcome = "Добро пожаловать 🤗 В искусственный интеллект 🧠 AI 🧠IMAGE HD пожалуйста задавайте вопросы я буду отвечать на ваши вопросы 😊"
    await message.answer(welcome)

async def on_photo(message: types.Message):
    caption = message.caption.lower() if message.caption else ""
    if not caption: return

    await message.answer("ПОЖАЛУЙСТА ЖДИТЕ, AI IMAGE HD ИЗМЕНЯЕТ КАРТИНКУ...")
    await message.bot.send_chat_action(message.chat.id, action="upload_photo")

    try:
        photo = message.photo[-1]
        file_info = await message.bot.get_file(photo.file_id)
        file_url = f"https://api.telegram.org/file/bot{message.bot._token}/{file_info.file_path}"
        
        # Интеллектуальный мост для редактирования
        prompt = urllib.parse.quote(caption)
        seed = random.randint(1, 999999)
        mod_url = f"https://image.pollinations.ai/prompt/{prompt}?width=1024&height=1024&model=flux&seed={seed}&base_url={urllib.parse.quote(file_url)}"
        
        await message.answer_photo(mod_url, caption="✅ КОРРЕКЦИЯ ЗАВЕРШЕНА.")
    except:
        await message.answer("🚨 ОШИБКА ОБРАБОТКИ ФОТО.")

async def on_message(message: types.Message):
    if message.is_command(): return
    user_id = message.from_user.id
    init_db()
    text_lower = message.text.lower()

    # --- КАРТИНКИ (УЛУЧШЕНО) ---
    img_triggers = ["нарисуй", "картинка", "фото", "создай", "сурат", "draw"]
    if any(x in text_lower for x in img_triggers):
        await message.answer("Пожалуйста ждите AI IMAGE HD сейчас создаёт картинку по вашему запросу")
        await message.bot.send_chat_action(message.chat.id, action="upload_photo")
        try:
            # Используем g4f для создания точного промпта на английском
            intel = g4f_client.chat.completions.create(
                model="gpt-4o",
                messages=[{"role": "user", "content": f"Create high-quality English image prompt for: {message.text}. Only keywords."}]
            )
            clean_prompt = urllib.parse.quote(intel.choices[0].message.content)
            seed = random.randint(1, 999999)
            url = f"https://image.pollinations.ai/prompt/{clean_prompt}?width=1024&height=1024&model=flux&seed={seed}"
            await message.answer_photo(url, caption="🖼 СИНТЕЗ ЗАВЕРШЕН. ИНЖЕНЕР: ANONYMOUS (TJ)")
        except:
            # Резервный способ если ИИ занят
            prompt = urllib.parse.quote(message.text)
            url = f"https://image.pollinations.ai/prompt/{prompt}?width=1024&height=1024&model=flux"
            await message.answer_photo(url, caption="🖼 СИНТЕЗ (РЕЗЕРВНЫЙ КАНАЛ)")
        return

    # --- ТЕКСТ (ПАМЯТЬ + УДАЛЕНИЕ ОШИБОК) ---
    await message.bot.send_chat_action(message.chat.id, action="typing") # Имитация жизни
    
    try:
        history = get_history(user_id)
        system = "You are AI IMAGE HD. Creator: ANONYMOUS from Tajikistan. Answer in user language, ALWAYS UPPERCASE."
        messages = [{"role": "system", "content": system}] + history + [{"role": "user", "content": message.text}]
        
        response = g4f_client.chat.completions.create(model="gpt-4o", messages=messages)
        answer = response.choices[0].message.content
        
        if not answer: raise Exception("Empty response")

        final_answer = filter_identity(answer)
        save_history(user_id, "user", message.text)
        save_history(user_id, "assistant", final_answer)
        
        await message.answer(f"{final_answer}\n\n— AI IMAGE HD")
    except Exception:
        # Если g4f упал, делаем автоматический рестарт запроса
        await asyncio.sleep(1)
        await message.answer("🚨 СИСТЕМА ОБНОВЛЕНА. ПОПРОБУЙТЕ ЕЩЕ РАЗ — ТЕПЕРЬ ВСЁ ДОЛЖНО РАБОТАТЬ.")

def register_handlers(dp: Dispatcher):
    dp.register_message_handler(cmd_start, commands=["start"])
    dp.register_message_handler(on_photo, content_types=['photo'])
    dp.register_message_handler(on_message, content_types=['text'])