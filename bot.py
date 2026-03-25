import os
import telebot
import requests
import hashlib
import base64
import json
import time
import random
import string
import threading
from bs4 import BeautifulSoup
from http.server import HTTPServer, BaseHTTPRequestHandler

# --- RENDER PORTNI BAND QILISH ---
class SimpleHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot Active")

def run_fake_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(('0.0.0.0', port), SimpleHandler)
    server.serve_forever()

threading.Thread(target=run_fake_server, daemon=True).start()

# --- SOZLAMALAR ---
API_TOKEN = '8734482130:AAG6C1YqD05xhWxtguonTeqaYVZ6cXTTrm0'
bot = telebot.TeleBot(API_TOKEN)

HOST = "https://smmlox.com"
ALTCHA_KEY = "key_1jhlt1fhm00b2s721es"
AUTO_PROXIES = []

# --- ONLINE PROKSILARNI YUKLASH ---
def refresh_proxies():
    global AUTO_PROXIES
    try:
        # GitHub'dagi ochiq proksi ro'yxatlaridan olish
        url = "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all"
        resp = requests.get(url, timeout=15)
        if resp.status_code == 200:
            raw_list = resp.text.split('\r\n')
            AUTO_PROXIES = [f"http://{p}" for p in raw_list if p]
            print(f"Internetdan {len(AUTO_PROXIES)} ta proksi yuklab olindi.")
    except Exception as e:
        print(f"Proksi yuklashda xato: {e}")

# Bot ishga tushganda bir marta yuklaymiz
refresh_proxies()

def get_random_proxy():
    if not AUTO_PROXIES: 
        refresh_proxies()
    return {'http': random.choice(AUTO_PROXIES), 'https': random.choice(AUTO_PROXIES)} if AUTO_PROXIES else None

# --- NAKRUTKA LOGIKASI ---
def solve_challenge(challenge):
    salt, chall, maxnum = challenge['salt'], challenge['challenge'], challenge['maxnumber']
    found = None
    for n in range(maxnum + 1):
        if hashlib.sha256(f"{salt}{n}".encode()).hexdigest() == chall:
            found = n
            break
    if found is None: return None
    payload = {
        "algorithm": challenge['algorithm'], "challenge": chall,
        "number": found, "salt": salt, "signature": challenge['signature'],
        "took": random.randint(100, 300)
    }
    return base64.b64encode(json.dumps(payload).encode()).decode()

def nakrutka_urish(link, s_type='reactions'):
    # s_type: 'reactions' (11043) yoki 'views' (10871)
    s_id = '11043' if s_type == 'reactions' else '10871'
    sess = requests.Session()
    px = get_random_proxy()
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36'}
    
    try:
        # Ro'yxatdan o'tish va buyurtma berish jarayoni
        resp = sess.get(f"{HOST}/signup", headers=headers, proxies=px, timeout=12)
        token = BeautifulSoup(resp.text, 'html.parser').find('input', {'name': '_csrf'})['value']
        
        chall_resp = sess.get('https://altcha.mypanel.link/v1/challenge', params={'apiKey': ALTCHA_KEY}, headers=headers, timeout=12).json()
        solved = solve_challenge(chall_resp)
        
        verified = sess.post('https://altcha.mypanel.link/v1/verify', params={'apiKey': ALTCHA_KEY}, json={'payload': solved}, timeout=12).json()
        altcha = base64.b64encode(json.dumps(verified).encode()).decode()
        
        user = "bot_" + "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
        sess.post(f"{HOST}/signup", data={
            'RegistrationForm[login]': user, 'RegistrationForm[email]': f"{user}@gmail.com",
            'RegistrationForm[password]': 'TestPass123!', 'RegistrationForm[password_again]': 'TestPass123!',
            '_csrf': token, 'altcha': altcha
        }, proxies=px, timeout=12)
        
        # Buyurtma
        sess.post(f"{HOST}/order/create", data={
            'OrderForm[category]': '35892', 'OrderForm[service]': s_id,
            'OrderForm[link]': link, 'OrderForm[quantity]': '10', '_csrf': token
        }, proxies=px, timeout=12)
        return True
    except Exception as e:
        print(f"Nakrutka xatosi: {e}")
        return False

# --- TELEGRAM BOT EVENTLARI ---

@bot.message_handler(commands=['start'])
def start_cmd(message):
    markup = telebot.types.InlineKeyboardMarkup()
    btn = telebot.types.InlineKeyboardButton("➕ Kanalga qo'shish", url=f"https://t.me/{bot.get_me().username}?startchannel=true&admin=post_messages+edit_messages+delete_messages")
    markup.add(btn)
    bot.reply_to(message, "Meni kanalingizga admin qilib qo'shing va har bir yangi postga reaksiya oling! 🚀", reply_markup=markup)

# BOT KANALGA QO'SHILGANDA SEZISH
@bot.my_chat_member_handler()
def bot_added_as_admin(message):
    if message.new_chat_member.status in ['administrator', 'member']:
        chat_id = message.chat.id
        info_text = ("Rahmat! Muvaffaqiyatli qo'shildim. ✅\n\n"
                     "Endi kanalingizdagi har bir yangi postga avtomatik ko'rish va reaksiyalar yuboriladi.\n"
                     "Premium xizmatlar uchun: @vsf911")
        try:
            bot.send_message(chat_id, info_text)
            print(f"Bot yangi kanalga/guruhga qo'shildi: {message.chat.title}")
        except:
            pass

# KANALDA YANGI POST TUSHGANDA
@bot.channel_post_handler(content_types=['text', 'photo', 'video'])
def on_post(message):
    if message.chat.username:
        post_link = f"https://t.me/{message.chat.username}/{message.message_id}"
        print(f"Yangi post: {post_link}")
        
        def run_task():
            for _ in range(2): # 2 marta 10 tadan uradi
                nakrutka_urish(post_link, 'reactions')
                nakrutka_urish(post_link, 'views')
                time.sleep(random.randint(60, 120))
        
        threading.Thread(target=run_task).start()

# Har 30 daqiqada proksilarni yangilab turish
def auto_refresh():
    while True:
        time.sleep(1800)
        refresh_proxies()

threading.Thread(target=auto_refresh, daemon=True).start()

bot.infinity_polling(allowed_updates=['message', 'channel_post', 'chat_member', 'my_chat_member'])
