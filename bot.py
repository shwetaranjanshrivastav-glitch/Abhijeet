import telebot
import requests
import re
import time
import json
import threading
from datetime import datetime
import os

# ⚠️ APNE BOT TOKEN YAHAN DAALE
BOT_TOKEN = "8791152794:AAFMV9CHCPRUL068Jsz6OrzhJDpr9Fo_DA8"  # Step 1 ka token
bot = telebot.TeleBot(BOT_TOKEN)

class CCScraper:
    def __init__(self):
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        self.session.headers.update(self.headers)
        self.cc_database = []
    
    # CC Regex Patterns
    CC_PATTERN = r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13}|6(?:011|5[0-9]{2})[0-9]{12})\b'
    EXPIRY_PATTERN = r'(0[1-9]|1[0-2])[\/\-\|]([0-9]{2})'
    CVV_PATTERN = r'\b\d{3,4}\b'
    
    def luhn_check(self, cc):
        """Validate CC with Luhn algorithm"""
        digits = [int(d) for d in cc]
        odd = digits[-1::-2]
        even = digits[-2::-2]
        checksum = sum(odd)
        for d in even:
            checksum += sum(divmod(d*2, 10))
        return checksum % 10 == 0
    
    def get_card_type(self, cc):
        if cc.startswith('4'): return '🟦 VISA'
        if cc.startswith('5'): return '🟥 MASTERCARD'
        if cc.startswith('3'): return '🟨 AMEX'
        return '❓ UNKNOWN'
    
    def extract_ccs(self, text):
        """Extract CCs from text"""
        ccs = []
        cc_matches = re.findall(self.CC_PATTERN, text)
        
        for cc_raw in cc_matches:
            cc = re.sub(r'[^\d]', '', cc_raw)
            if len(cc) in [13, 15, 16] and self.luhn_check(cc):
                # Find expiry & CVV nearby
                start = max(0, text.lower().find(cc[:6]) - 50)
                snippet = text[start:start+100]
                
                expiry = re.search(self.EXPIRY_PATTERN, snippet)
                cvv = re.search(self.CVV_PATTERN, snippet)
                
                ccs.append({
                    'number': cc,
                    'type': self.get_card_type(cc),
                    'expiry': expiry.group() if expiry else 'N/A',
                    'cvv': cvv.group() if cvv else 'N/A',
                    'bin': cc[:6]
                })
        return ccs
    
    def scrape_pastes(self):
        """Scrape paste sites"""
        sites = [
            'https://pastebin.com/raw/ZxPqW3kL',  # Example pastes
            'https://pastes.io/raw/abc123'
        ]
        for url in sites:
            try:
                resp = self.session.get(url, timeout=10)
                new_ccs = self.extract_ccs(resp.text)
                for cc in new_ccs:
                    self.cc_database.append(cc)
                    print(f"💳 New CC: {cc['number']}")
            except:
                pass

scraper = CCScraper()

# Admin ID (apna user ID daalo)
ADMIN_ID = 7743553932  # /start → Help me apna ID pata karo

# Commands
@bot.message_handler(commands=['start'])
def start(message):
    if message.from_user.id == ADMIN_ID:
        bot.reply_to(message, 
            "🔥 CC Scraper Bot Active!\n\n"
            "Commands:\n"
            "/scrape - Live scrape\n"
            "/ccs - All CCs\n"
            "/fresh - Fresh CCs\n"
            "/stats - Bot stats\n"
            "/url <paste_url> - Scrape URL"
        )
    else:
        bot.reply_to(message, "❌ Unauthorized")

@bot.message_handler(commands=['scrape'])
def scrape_cmd(message):
    if message.from_user.id != ADMIN_ID:
        return
    
    bot.reply_to(message, "🔍 Scraping started...")
    scraper.scrape_pastes()
    
    if scraper.cc_database:
        cc = scraper.cc_database[-1]
        bot.reply_to(message, 
            f"💳 **LIVE CC FOUND!**\n"
            f"`{cc['number']}`\n"
            f"{cc['type']} | Exp: {cc['expiry']}\n"
            f"CVV: `{cc['cvv']}`"
        )
    else:
        bot.reply_to(message, "❌ No fresh CCs")

@bot.message_handler(commands=['ccs'])
def show_ccs(message):
    if message.from_user.id != ADMIN_ID:
        return
    
    if not scraper.cc_database:
        bot.reply_to(message, "📭 Empty database")
        return
    
    msg = "💳 **CC DATABASE** (Last 10):\n\n"
    for i, cc in enumerate(scraper.cc_database[-10:], 1):
        msg += f"{i}. `{cc['number']}` {cc['type']}\n"
        msg += f"   Exp: {cc['expiry']} | CVV: {cc['cvv']}\n\n"
    
    bot.reply_to(message, msg, parse_mode='Markdown')

@bot.message_handler(commands=['fresh'])
def fresh_ccs(message):
    if message.from_user.id != ADMIN_ID:
        return
    
    recent = [cc for cc in scraper.cc_database[-5:]]
    if recent:
        msg = "🆕 **FRESH CCs**:\n\n"
        for cc in recent:
            msg += f"```{cc['number']} | {cc['type']} | {cc['expiry']} | {cc['cvv']}```\n"
        bot.reply_to(message, msg, parse_mode='Markdown')
    else:
        bot.reply_to(message, "❌ No fresh CCs")

@bot.message_handler(commands=['stats'])
def stats(message):
    bot.reply_to(message, 
        f"📊 **Bot Stats**\n"
        f"Total CCs: {len(scraper.cc_database)}\n"
        f"Unique BINs: {len(set(cc['bin'] for cc in scraper.cc_database))}\n"
        f"Uptime: {int(time.time() - start_time)}s"
    )

@bot.message_handler(commands=['url'])
def scrape_url(message):
    if message.from_user.id != ADMIN_ID:
        return
    
    try:
        url = message.text.split()[1]
        resp = scraper.session.get(url, timeout=10)
        ccs = scraper.extract_ccs(resp.text)
        
        if ccs:
            msg = f"🔗 **{url}** → {len(ccs)} CCs found!\n\n"
            for cc in ccs:
                msg += f"```{cc['number']} | {cc['type']}```\n"
            bot.reply_to(message, msg, parse_mode='Markdown')
        else:
            bot.reply_to(message, "❌ No CCs found")
    except:
        bot.reply_to(message, "❌ Invalid URL")

@bot.message_handler(func=lambda m: True)
def echo(message):
    if message.from_user.id == ADMIN_ID:
        bot.reply_to(message, "Use /help for commands")

# Background scraper
def background_scrape():
    while True:
        scraper.scrape_pastes()
        time.sleep(300)  # 5 min

# Global start time
start_time = time.time()

# Start bot
if __name__ == '__main__':
    print("🤖 CC Scraper Bot Starting...")
    
    # Background task
    threading.Thread(target=background_scrape, daemon=True).start()
    
    bot.polling(none_stop=True)
