import os
from dotenv import load_dotenv
from telegram.ext import (
    Application, 
    CommandHandler, 
    MessageHandler, 
    CallbackQueryHandler, 
    filters
)

# ==========================================
# IMPORT HANDLERS & DATABASE FUNCTIONS
# ==========================================
from src.handlers.command_handler import (
    start_command, 
    help_command, 
    approve_order_command, 
    reject_order_command,
    ship_order_command, 
    deliver_order_command,
    request_location_by_phone_command  # ✅ បានបន្ថែមមុខងារថ្មីត្រង់នេះ
)
from src.handlers.message_handler import (
    handle_user_contact, 
    handle_user_location, 
    handle_receipt_photo, 
    handle_general_message, 
    handle_callback_query
)
from src.database import init_db

# ផ្ទុកតម្លៃចេញពីឯកសារ .env
load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")


# ==========================================
# MAIN APPLICATION LOGIC
# ==========================================
def main():
    if not BOT_TOKEN:
        print("❌ កំហុស៖ រកមិនឃើញ TELEGRAM_BOT_TOKEN នៅក្នុងឯកសារ .env ឡើយ។")
        return

    # ១. រត់បង្កើតប្រព័ន្ធតារាងទិន្នន័យដោយស្វ័យប្រវត្ត
    print("🔄 កំពុងពិនិត្យ និងរៀបចំប្រព័ន្ធទិន្នន័យ (Database)...")
    init_db()

    # ២. ចាប់ផ្តើម Application របស់ Bot
    print("🤖 កំពុងចាប់ផ្តើមដំណើរការប្រព័ន្ធ Telegram Bot...")
    app = Application.builder().token(BOT_TOKEN).build()

    # ៣. ភ្ជាប់ពាក្យបញ្ជា (Commands)
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("approve", approve_order_command))
    app.add_handler(CommandHandler("reject", reject_order_command))
    app.add_handler(CommandHandler("ship", ship_order_command)) 
    app.add_handler(CommandHandler("deliver", deliver_order_command))
    app.add_handler(CommandHandler("request_location", request_location_by_phone_command)) # ✅ បានចុះឈ្មោះពាក្យបញ្ជាថ្មី

    # ៤. ភ្ជាប់ការចុចប៊ូតុង Inline (Callback Queries)
    app.add_handler(CallbackQueryHandler(handle_callback_query))

    # ៥. ភ្ជាប់ការចាប់យកព័ត៌មានពិសេស (ទូរស័ព្ទ និង ទីតាំង)
    # ⚠️ ចាំបាច់ត្រូវដាក់នៅពីលើ TEXT Filter ដើម្បីកុំឱ្យប្រព័ន្ធច្រឡំថាជាសារអក្សរធម្មតា
    app.add_handler(MessageHandler(filters.CONTACT, handle_user_contact)) 
    app.add_handler(MessageHandler(filters.LOCATION, handle_user_location)) 

    # ៦. ភ្ជាប់ការចាប់រូបភាពវិក្កយបត្រ (Photos)
    app.add_handler(MessageHandler(filters.PHOTO, handle_receipt_photo))

    # ៧. ភ្ជាប់ការចាប់សារអក្សរធម្មតា និងប៊ូតុងខាងក្រោម (Messages)
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_general_message))

    # ៨. រត់ Bot ឱ្យដើររង់ចាំស្តាប់សារ (Polling)
    print("🚀 Bot ត្រៀមខ្លួនរួចរាល់ហើយ! កំពុងរង់ចាំសារ...")
    app.run_polling()


if __name__ == "__main__":
    main()