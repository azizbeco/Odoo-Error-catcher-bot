import logging
import requests
import html
import re
import traceback
from datetime import datetime
from odoo import models
import os
from dotenv import load_dotenv


load_dotenv()
BOT_TOKEN = os.getenv.get("BOT_TOKEN")
CHAT_ID = os.getenv.get("CHAT_ID")


# Get the logger for the current module
_logger = logging.getLogger(__name__)

class TelegramHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        # My Telegram Bot Info
        self.bot_token = BOT_TOKEN
        self.chat_id = CHAT_ID

    def emit(self, record):
        # I only want to send ERROR messages (No Warnings)
        if record.levelno < logging.ERROR:
            return

        try:
            # 1. Get the basic message
            message_body = record.getMessage()

            # 2. IMPORTANT: Get the Full Traceback if it exists
            # This is what makes the error message "complete" like in the terminal
            if record.exc_info:
                # format_exception returns a list of strings, so we join them
                traceback_list = traceback.format_exception(*record.exc_info)
                traceback_text = "".join(traceback_list)
                # Add it to our message body
                message_body += f"\n\n{traceback_text}"
            
            # 3. Make the text safe for HTML (so < > symbols don't break telegram)
            safe_body = html.escape(message_body)

            # 4. Try to find Model and Field names in the FULL text
            model_name = ""
            field_name = ""

            # Check for "Model: x" etc. from the full message body
            m_match = re.search(r'Model:\s*(.+)', message_body, re.IGNORECASE)
            if m_match:
                model_name = m_match.group(1).strip()
            
            f_match = re.search(r'Field:\s*(.+)', message_body, re.IGNORECASE)
            if f_match:
                field_name = f_match.group(1).strip()

            # Fallback for SQL Errors (null value in column...)
            if not model_name and not field_name:
                sql_match = re.search(r'null value in column "([^"]+)" of relation "([^"]+)"', message_body)
                if sql_match:
                    field_name = sql_match.group(1)
                    model_name = sql_match.group(2)

            # 5. Build the Header
            info_header = ""
            if model_name:
                info_header += f"<b>Model:</b> {html.escape(model_name)}\n"
            if field_name:
                info_header += f"<b>Field:</b> {html.escape(field_name)}\n"

            # 6. Get Date
            date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # 7. Construct Final Message
            full_text = (
                f"<b>🚨 Odoo Error Detected!</b>\n\n"
                f"{info_header}"
                f"<b>File:</b> {record.pathname}:{record.lineno}\n"
                f"<b>Function:</b> {record.funcName}\n"
                f"<b>Date:</b> {date_str}\n\n"
                f"<b>Full Message:</b>\n"
                f"<pre><code>{safe_body}</code></pre>"
            )

            # 8. Send to Telegram
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            data = {
                'chat_id': self.chat_id,
                'text': full_text,
                'parse_mode': 'HTML'
            }
            requests.post(url, data=data, timeout=3)

        except Exception:
            pass

def attach_to_odoo():
    # Helper to attach our handler to the ROOT logger
    # This ensures we catch errors from Odoo, Werkzeug, generic Python, etc.
    logger = logging.getLogger()
    
    # Don't attach twice
    for h in logger.handlers:
        if isinstance(h, TelegramHandler):
            return

    my_handler = TelegramHandler()
    my_handler.setLevel(logging.ERROR) # Only catch Errors, ignore Warnings
    
    # Add handler to root so it captures EVERYTHING
    logger.addHandler(my_handler)
    _logger.info("Telegram Error Catcher is listening to ALL logs...")

# Run on load
attach_to_odoo()

class ErrorCatch(models.AbstractModel):
    _name = 'error.catch'
    _description = 'Global Error Catcher'
