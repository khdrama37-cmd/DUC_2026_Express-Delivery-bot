import os
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ContextTypes

# ✅ នាំចូលមុខងារដែលចាំបាស់ពី Database Module
from src.database import (
    get_db_connection, 
    release_db_connection, 
    update_order_status, 
    update_delivery_status,
    get_user_id_by_phone
)

# ⚠️ កំណត់លេខ ID របស់បុគ្គលិកហាងដើម្បីធ្វើតេស្ត (ជំនួសដោយលេខពិតប្រាកដរបស់អ្នក)
ADMIN_CHAT_ID = 5873115022 


# ==========================================
# USER COMMANDS (សម្រាប់អតិថិជន)
# ==========================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ឆ្លើយតប /start, ចុះឈ្មោះ និងបង្ហាញប៊ូតុងអេក្រង់ខាងក្រោម"""
    user = update.effective_user
    tg_id = user.id
    first_name = user.first_name
    username = user.username if user.username else "No_Username"
    
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT telegram_id FROM users WHERE telegram_id = %s;", (tg_id,))
        if cursor.fetchone() is None:
            cursor.execute(
                "INSERT INTO users (telegram_id, first_name, username) VALUES (%s, %s, %s);",
                (tg_id, first_name, username)
            )
            conn.commit()
        cursor.close()
    except Exception as e:
        print(f"❌ Error during registration: {e}")
    finally:
        if conn:
            release_db_connection(conn)

    # ✅ រៀបចំប៊ូតុងសួរលេខទូរស័ព្ទ និងប៊ូតុងផ្ញើទីតាំងឱ្យស្ថិតនៅទន្ទឹមគ្នា (ជួរតែមួយ)
    reply_keyboard = [
        [KeyboardButton("📦 មើលកាតាឡុកទំនិញ")],
        [
            KeyboardButton("📱 ផ្ញើលេខទូរស័ព្ទ (Share Phone)", request_contact=True), 
            KeyboardButton("📍 ផ្ញើទីតាំងរបស់ខ្ញុំ (Share Location)", request_location=True)
        ], 
        [KeyboardButton("🛒 មើលរទេះទិញទំនិញ"), KeyboardButton("📜 ប្រវត្តិទិញទំនិញ")],
        [KeyboardButton("📍 ទីតាំងហាង"), KeyboardButton("ℹ️ ជំនួយ (/help)")]
    ]
    
    markup = ReplyKeyboardMarkup(reply_keyboard, resize_keyboard=True)
    welcome_text = f"សួស្តី {first_name}! 🎉 ស្វាគមន៍មកកាន់ហាងរបស់យើងខ្ញុំ។ សូមប្រើប្រាស់ប៊ូតុងខាងក្រោម៖"
    await update.message.reply_text(text=welcome_text, reply_markup=markup)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """សៀវភៅណែនាំ /help"""
    help_text = (
        "ℹ️ **បញ្ជីពាក្យបញ្ជា និងការណែនាំ៖**\n\n"
        "👉 សូមប្រើប្រាស់ប៊ូតុងនៅអេក្រង់ខាងក្រោមដើម្បី៖\n"
        "1. មើលកាតាឡុក និងជ្រើសរើសទំនិញ\n"
        "2. បន្ថែមទំនិញទៅក្នុងរទេះ និងពិនិត្យមើលរទេះ\n"
        "3. ស្កេនទូទាត់ប្រាក់តាមកូដ Bakong KHQR\n"
        "4. ឆែកមើលប្រវត្តិនៃការទិញទំនិញរបស់អ្នក\n\n"
        "📌 សម្រាប់ពាក្យបញ្ជា៖\n"
        "/start - ចាប់ផ្តើមដំណើរការ Bot សារជាថ្មី\n"
        "/help - មើលជំនួយ"
    )
    await update.message.reply_text(text=help_text, parse_mode="Markdown")


# ==========================================
# ADMIN COMMANDS (សម្រាប់បុគ្គលិកហាង)
# ==========================================

async def request_location_by_phone_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin វាយ /request_location [លេខទូរស័ព្ទ] ដើម្បីឱ្យ Bot ផ្ញើសារទៅទារទីតាំងពីភ្ញៀវ"""
    user_id = update.effective_user.id
    
    # ឆែកសិទ្ធិបុគ្គលិកហាង (Admin Check)
    if user_id != ADMIN_CHAT_ID:
        await update.message.reply_text("🚫 អ្នកមិនមានសិទ្ធិប្រើប្រាស់ពាក្យបញ្ជានេះឡើយ។")
        return

    # ពិនិត្យមើលថាតើ Admin បានវាយលេខទូរស័ព្ទមកជាមួយដែរឬទេ
    if not context.args:
        await update.message.reply_text("⚠️ សូមបញ្ជាក់លេខទូរស័ព្ទអតិថិជន! ឧទហរណ៍៖ `/request_location 0976434169`")
        return
        
    phone_input = context.args[0]
    
    # ១. ទៅស្វែងរកលំដាប់លេខ Telegram ID របស់ភ្ញៀវពី Database
    customer_tg_id = get_user_id_by_phone(phone_input)
    
    # ស្វែងរក if not customer_tg_id: រួចជំនួសដោយកូដផ្នែកនេះ (បានកែសម្រួលរួចរាល់)
    if not customer_tg_id:
        # សម្អាតលេខទូរស័ព្ទដើម្បីបង្កើតលីង (ទម្រង់អន្តរជាតិ ឧទាហរណ៍៖ +855976434169)
        clean_phone = phone_input.strip()
        if clean_phone.startswith("0"):
            clean_phone = "855" + clean_phone[1:]
        elif not clean_phone.startswith("855") and not clean_phone.startswith("+"):
            clean_phone = "855" + clean_phone
            
        # បង្កើតលីងតេឡេក្រាមភ្ជាប់ទៅកាន់លេខទូរស័ព្ទភ្ញៀវផ្ទាល់
        telegram_click_to_chat = f"https://t.me/+{clean_phone.replace('+', '')}"
        
        # ឈ្មោះ Username របស់ Bot របស់អ្នក ដើម្បីឱ្យភ្ញៀវងាយចុចចូលមកលេង
        bot_username = context.bot.username
        bot_link = f"https://t.me/{bot_username}"

        fallback_text = (
            f"🔍 **រកមិនឃើញលេខ `{phone_input}` ក្នុង Database របស់ Bot ឡើយ!**\n"
            f"💡 មានន័យថាអតិថិជនម្នាក់នេះ មិនទាន់ធ្លាប់ចូលមកប្រើប្រាស់ Bot នេះឡើយ。\n\n"
            f"🛠️ **ដំណោះស្រាយសម្រាប់ Admin៖**\n"
            f"១. សូម [💬 ចុចទីនេះដើម្បីបើកឆាតទៅកាន់ភ្ញៀវ]({telegram_click_to_chat})\n"
            f"២. រួចចម្លង (Copy) អត្ថបទខាងក្រោមផ្ញើទៅឱ្យភ្ញៀវ៖\n\n"
            f"`សូមចុចចូលតំណភ្ជាប់ Bot នេះ {bot_link} រួចចុចប៊ូតុង [📱 ផ្ញើលេខទូរស័ព្ទ] និង [📍 ផ្ញើទីតាំងរបស់ខ្ញុំ] ដើម្បីឱ្យហាងរៀបចំដឹកអីវ៉ាន់ជូនបាទ! 🙏`"
        )
        await update.message.reply_text(text=fallback_text, parse_mode="Markdown", disable_web_page_preview=True)
        return
        
    try:
        # ២. ផ្ញើសារស្វ័យប្រវត្តទារទីតាំងត្រង់ទៅកាន់គណនី Telegram របស់អតិថិជនម្នាក់នោះ
        notice_to_customer = (
            f"🔔 **សារដាស់តឿនពីផ្នែកដឹកជញ្ជូន!**\n\n"
            f"🙏 សួស្តីបាទ! ខាងហាង Express Delivery ត្រូវការអាសយដ្ឋានច្បាស់លាស់របស់អ្នកដើម្បីរៀបចំដឹកអីវ៉ាន់。\n\n"
            f"👉 សូមមេត្តាធំធេងចុចលើប៊ូតុង **[📍 ផ្ញើទីតាំងរបស់ខ្ញុំ (Share Location)]** នៅអេក្រង់ខាងក្រោម ដើម្បីឱ្យប្រព័ន្ធចាប់យកទីតាំង និងបញ្ជូនអ្នកដឹកទៅបានត្រឹមត្រូវបាទ! សូមអរគុណ。"
        )
        await context.bot.send_message(chat_id=customer_tg_id, text=notice_to_customer, parse_mode="Markdown")
        
        # ៣. ផ្ញើសារប្រាប់ Admin វិញថាបានផ្ញើជោគជ័យ
        await update.message.reply_text(f"🚀 បានផ្ញើសារដាស់តឿនទារទីតាំងទៅកាន់អតិថិជនលេខ `{phone_input}` រួចរាល់ហើយបាទ។")
        
    except Exception as e:
        await update.message.reply_text(f"❌ មិនអាចផ្ញើសារទៅកាន់អតិថិជនបានទេ (ប្រហែលភ្ញៀវបានប្លុក Bot)៖ {e}")


async def approve_order_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """បុគ្គលិកវាយ /approve [OrderID]"""
    user_id = update.effective_user.id
    if user_id != ADMIN_CHAT_ID:
        await update.message.reply_text("🚫 អ្នកមិនមានសិទ្ធិប្រើប្រាស់ពាក្យបញ្ជានេះឡើយ។")
        return

    if not context.args:
        await update.message.reply_text("⚠️ សូមបញ្ជាក់លេខ Order ID! ឧទហរណ៍៖ `/approve 5`")
        return
        
    try:
        order_id = int(context.args[0])
        customer_id = update_order_status(order_id, "Paid")
        if customer_id:
            await update.message.reply_text(f"✅ បានអនុម័តការបញ្ជាទិញ #ORD{order_id} រួចរាល់។")
            success_text = (
                f"🎉 **ការទូទាត់ត្រូវបានបញ្ជាក់!**\n\n"
                f"កូដបញ្ជាទិញ៖ **#ORD{order_id}**\n"
                f"ស្ថានភាព៖ **បានបង់ប្រាក់រួចរាល់ (Paid)**\n\n"
                f"🙏 អរគុណសម្រាប់ការគាំទ្រ! ហាងនឹងរៀបចំដឹកជញ្ជូនទំនិញជូនលោកអ្នកភ្លាមៗ។"
            )
            await context.bot.send_message(chat_id=customer_id, text=success_text, parse_mode="Markdown")
        else:
            await update.message.reply_text("❌ រកមិនឃើញលេខកូដបញ្ជាទិញនេះឡើយ។")
    except Exception as e:
        await update.message.reply_text(f"❌ កំហុសបច្ចេកទេស៖ {e}")


async def reject_order_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """បុគ្គលិកវាយ /reject [OrderID]"""
    user_id = update.effective_user.id
    if user_id != ADMIN_CHAT_ID:
        await update.message.reply_text("🚫 អ្នកមិនមានសិទ្ធិប្រើប្រាស់ពាក្យបញ្ជានេះឡើយ។")
        return

    if not context.args:
        await update.message.reply_text("⚠️ សូមបញ្ជាក់លេខ Order ID! ឧទាហរណ៍៖ `/reject 5`")
        return
        
    try:
        order_id = int(context.args[0])
        customer_id = update_order_status(order_id, "Rejected")
        if customer_id:
            await update.message.reply_text(f"❌ បានបដិសេធការបញ្ជាទិញ #ORD{order_id} រួចរាល់។")
            fail_text = (
                f"⚠️ **ការទូទាត់ប្រាក់មិនជោគជ័យ!**\n\n"
                f"កូដបញ្ជាទិញ៖ **#ORD{order_id}**\n"
                f"ស្ថានភាព៖ **ត្រូវបានបដិសេធ (Rejected)**\n\n"
                f"❌ ក្រុមការងារមិនអាចផ្ទៀងផ្ទាត់វិក្កយបត្ររបស់អ្នកបានទេ។ សូមពិនិត្យរួចផ្ញើមកម្តងទៀត។"
            )
            await context.bot.send_message(chat_id=customer_id, text=fail_text, parse_mode="Markdown")
        else:
            await update.message.reply_text("❌ រកមិនឃើញលេខកូដបញ្ជាទិញនេះទេ។")
    except Exception as e:
        await update.message.reply_text(f"❌ កំហុសបច្ចេកទេស៖ {e}")


async def ship_order_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """បុគ្គលិកវាយ /ship [OrderID] នៅពេលអ្នកដឹកដកអីវ៉ាន់ចេញពីហាង"""
    user_id = update.effective_user.id
    if user_id != ADMIN_CHAT_ID: 
        await update.message.reply_text("🚫 អ្នកមិនមានសិទ្ធិប្រើប្រាស់ពាក្យបញ្ជានេះឡើយ។")
        return
    
    if not context.args:
        await update.message.reply_text("⚠️ សូមបញ្ជាក់លេខ Order ID! ឧទហរណ៍៖ `/ship 5`")
        return
        
    try:
        order_id = int(context.args[0])
        customer_id = update_delivery_status(order_id, "Shipping")
        
        if customer_id:
            shipping_notice = (
                f"🛵 **អីវ៉ាន់របស់អ្នកកំពុងធ្វើដំណើរហើយ!**\n\n"
                f"កូដបញ្ជាទិញ៖ **#ORD{order_id}**\n"
                f"ស្ថានភាពដឹកជញ្ជូន៖ **កំពុងដឹកជញ្ជូន (Shipping)**\n\n"
                f"📦 អ្នកដឹកជញ្ជូនកំពុងធ្វើដំណើរទៅកាន់ទីតាំងរបស់អ្នក។ សូមរក្សាទូរស័ព្ទរបស់អ្នកឱ្យដកចំហរជានិច្ច!"
            )
            await context.bot.send_message(chat_id=customer_id, text=shipping_notice, parse_mode="Markdown")
            await update.message.reply_text(f"✅ បានប្តូរស្ថានភាព #ORD{order_id} ទៅជា កំពុងដឹកជញ្ជូន (Shipping) និងផ្ញើសារជូនដំណឹងទៅភ្ញៀវរួចរាល់។")
        else:
            await update.message.reply_text("❌ រកមិនឃើញលេខកូដបញ្ជាទិញនេះនៅក្នុងប្រព័ន្ធឡើយ។")
    except Exception as e:
        await update.message.reply_text(f"❌ កំហុសបច្ចេកទេស៖ {e}")


async def deliver_order_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """បុគ្គលិកវាយ /deliver [OrderID] នៅពេលអីវ៉ាន់ប្រគល់ជូនភ្ញៀវរួចរាល់"""
    user_id = update.effective_user.id
    if user_id != ADMIN_CHAT_ID: 
        await update.message.reply_text("🚫 អ្នកមិនមានសិទ្ធិប្រើប្រាស់ពាក្យបញ្ជានេះឡើយ។")
        return
        
    if not context.args:
        await update.message.reply_text("⚠️ សូមបញ្ជាក់លេខ Order ID! ឧទាហរណ៍៖ `/deliver 5`")
        return
        
    try:
        order_id = int(context.args[0])
        customer_id = update_delivery_status(order_id, "Delivered")
        
        if customer_id:
            delivered_notice = (
                f"🎉 **ការដឹកជញ្ជូនជោគជ័យ!**\n\n"
                f"កូដបញ្ជាទិញ៖ **#ORD{order_id}**\n"
                f"ស្ថានភាពដឹកជញ្ជូន៖ **បានដឹកជញ្ជូនរួចរាល់ (Delivered) ✅**\n\n"
                f"🙏 អរគុណសម្រាប់ការប្រើប្រាស់សេវាកម្មដឹកជញ្ជូនពីហាងរបស់យើងខ្ញុំ។ សូមរីករាយជាមួយទំនិញរបស់អ្នក!"
            )
            await context.bot.send_message(chat_id=customer_id, text=delivered_notice, parse_mode="Markdown")
            await update.message.reply_text(f"✅ បានប្តូរស្ថានភាព #ORD{order_id} ទៅជា ដឹកជញ្ជូនជោគជ័យ (Delivered) រួចរាល់។")
        else:
            await update.message.reply_text("❌ រកមិនឃើញលេខកូដបញ្ជាទិញនេះនៅក្នុងប្រព័ន្ធឡើយ។")
    except Exception as e:
        await update.message.reply_text(f"❌ កំហុសបច្ចេកទេស៖ {e}")