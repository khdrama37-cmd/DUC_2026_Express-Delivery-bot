import io
import qrcode
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from src.database import (
    get_all_categories, 
    get_products_by_category, 
    update_order_receipt, 
    get_user_order_history, 
    update_user_phone,
    get_db_connection, 
    release_db_connection
)

# ⚠️ កំណត់លេខ ID របស់បុគ្គលិកហាងដើម្បីឱ្យ Bot ផ្ញើវិក្កយបត្រទៅឱ្យឆែក
ADMIN_CHAT_ID = 123456789  


async def handle_user_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ចាប់យកលេខទូរស័ព្ទដែលអតិថិជនផ្ញើមក រួចកត់ត្រាចូល Database"""
    contact = update.message.contact
    phone_number = contact.phone_number
    tg_id = update.effective_user.id
    
    # ១. កត់ត្រាចូល PostgreSQL Database
    update_user_phone(tg_id, phone_number)
    
    # ២. ផ្ញើសារតបទៅកាន់អតិថិជន និងរំលឹកឱ្យផ្ញើទីតាំងមកជាមួយ
    reply_text = (
        f"📱 **រក្សាទុកលេខទូរស័ព្ទជោគជ័យ!**\n\n"
        f"📞 លេខទូរស័ព្ទ៖ `{phone_number}`\n\n"
        f"👉 ដើម្បីឱ្យហាងងាយស្រួលដឹកជញ្ជូនទំនិញទៅដល់ផ្ទះរបស់អ្នក "
        f"សូមចុចប៊ូតុង **[📍 ផ្ញើទីតាំងរបស់ខ្ញុំ (Share Location)]** នៅអេក្រង់ខាងក្រោមបន្តបាទ! 🙏"
    )
    await update.message.reply_text(text=reply_text, parse_mode="Markdown")


async def handle_user_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ចាប់យកកូដ GPS ទីតាំងដែលអតិថិជនផ្ញើមក រួចបង្កើតជាលីងផែនទី (Google Maps)"""
    user_location = update.message.location
    latitude = user_location.latitude     # រយៈទទឹង GPS
    longitude = user_location.longitude   # រយៈបណ្តោយ GPS
    tg_id = update.effective_user.id
    
    # បង្កើតជាទម្រង់លីង Google Maps ផ្លូវការ
    google_maps_link = f"https://www.google.com/maps?q={latitude},{longitude}"
    
    # ១. រក្សាទុកក្នុង Memory បណ្តោះអាសន្ន (សម្រាប់ករណីភ្ញៀវផ្ញើទីតាំងមុនពេល Checkout)
    context.user_data['delivery_location_link'] = google_maps_link
    
    # ២. ធ្វើបច្ចុប្បន្នភាពចូលតារាង orders ភ្លាមៗ (សម្រាប់ករណីភ្ញៀវចុច Checkout ហើយ ទើបផ្ញើទីតាំងតាមក្រោយ)
    last_order_id = context.user_data.get('last_order_id')
    if last_order_id:
        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET delivery_location_link = %s WHERE order_id = %s;", 
                (google_maps_link, last_order_id)
            )
            conn.commit()
            cursor.close()
        except Exception as e:
            print(f"❌ Error updating location for active order: {e}")
        finally:
            if conn: release_db_connection(conn)
    
    reply_text = (
        f"📍 **ទទួលបានទីតាំងរបស់លោកអ្នកហើយ!**\n\n"
        f"🗺️ លីងផែនទី៖ [ចុចទីនេះដើម្បីមើលផែនទី]({google_maps_link})\n\n"
        f"ប្រព័ន្ធបានកត់ត្រាទីតាំងនេះទៅក្នុងទិន្នន័យដឹកជញ្ជូនរួចរាល់ហើយបាទ。"
    )
    await update.message.reply_text(text=reply_text, parse_mode="Markdown", disable_web_page_preview=True)


async def handle_general_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ចាត់ចែងសារអក្សរធម្មតា និងប៊ូតុងអេក្រង់ខាងក្រោម"""
    user_text = update.message.text.strip() if update.message.text else ""
    
    if user_text in ["📦 មើលកាតាឡុកទំនិញ", "កាតាឡុក"]:
        db_categories = get_all_categories()
        if not db_categories:
            await update.message.reply_text("📦 បច្ចុប្បន្នមិនទាន់មានប្រភេទទំនិញនៅក្នុងប្រព័ន្ធឡើយ。")
            return
            
        keyboard = []
        for cat_id, cat_name in db_categories:
            keyboard.append([InlineKeyboardButton(text=cat_name, callback_data=f"cat_{cat_id}")])
            
        await update.message.reply_text(
            text="🗂️ **សូមជ្រើសរើសប្រភេទទំនិញដែលលោកអ្នកចង់មើល៖**",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        
    elif user_text in ["🛒 មើលរទេះទិញទំនិញ", "រទេះ", "cart"]:
        cart = context.user_data.get('cart', {})
        if not cart:
            await update.message.reply_text("🛒 រទេះទិញទំនិញរបស់អ្នកទទេស្អាតឡើយ。")
            return
            
        tg_id = update.effective_user.id
        
        # 🔎 ឆែកមើលលេខទូរស័ព្ទរបស់ភ្ញៀវពី Database ផ្ទាល់
        phone_number = None
        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT phone_number FROM users WHERE telegram_id = %s;", (tg_id,))
            res = cursor.fetchone()
            if res and res[0]:
                phone_number = res[0]
            cursor.close()
        except Exception as e:
            print(f"Error checking phone: {e}")
        finally:
            if conn: release_db_connection(conn)
            
        # 🔎 ឆែកមើលលីងទីតាំងពី Session Memory
        location_link = context.user_data.get('delivery_location_link')
        
        # 🛑 រលកការពារទី ១៖ បើអត់ទាន់មានទាំងលេខទូរស័ព្ទ និងទីតាំង
        if not phone_number or not location_link:
            warning_text = "⚠️ **មិនទាន់អាចគិតលុយបានទេ!**\n\n"
            if not phone_number:
                warning_text += "❌ លោកអ្នកមិនទាន់បានចែករំលែកលេខទូរស័ព្ទឡើយ。\n"
            if not location_link:
                warning_text += "❌ លោកអ្នកមិនទាន់បានផ្ញើទីតាំងដឹកជញ្ជូនឡើយ。\n"
                
            warning_text += "\n👉 សូមចុចប៊ូតុង **[📱 ផ្ញើលេខទូរស័ព្ទ]** និង **[📍 ផ្ញើទីតាំងរបស់ខ្ញុំ]** នៅអេក្រង់ខាងក្រោមជាមុនសិន ទើបប្រព័ន្ធអនុញ្ញាតឱ្យគិតលុយបាទ! 🙏"
            await update.message.reply_text(text=warning_text, parse_mode="Markdown")
            return

        # ✅ បើមានគ្រប់ទាំងអស់ហើយ ទើបអនុញ្ញាតឱ្យបង្ហាញប៊ូតុងគិតលុយ (Checkout)
        total_amount = 0.0
        cart_summary = "🛒 **រទេះទិញទំនិញរបស់អ្នក៖**\n\n"
        
        for p_id, qty in cart.items():
            p_name = f"ទំនិញ ID #{p_id}"
            p_price = 5.00  # តម្លៃឧបមា
            item_total = p_price * qty
            total_amount += item_total
            cart_summary += f"🔹 {p_name} x {qty} = ${item_total:.2f}\n"
            
        cart_summary += (
            f"\n📞 លេខទូរស័ព្ទ៖ `{phone_number}`\n"
            f"📍 ទីតាំង៖ {location_link}\n"
            f"💰 **ទឹកប្រាក់សរុប៖ ${total_amount:.2f}**"
        )
        
        keyboard = [[InlineKeyboardButton("💳 គិតលុយតាម Bakong KHQR", callback_data=f"checkout_{total_amount}")]]
        await update.message.reply_text(
            text=cart_summary, 
            reply_markup=InlineKeyboardMarkup(keyboard), 
            parse_mode="Markdown"
        )
        
    elif user_text in ["📜 ប្រវត្តិទិញទំនិញ", "ប្រវត្តិ", "history"]:
        tg_id = update.effective_user.id
        history = get_user_order_history(tg_id)
        
        if not history:
            await update.message.reply_text("📜 លោកអ្នកមិនទាន់មានប្រវត្តិបញ្ជាទិញឡើយ。")
            return
            
        history_text = "📜 **ប្រវត្តិការបញ្ជាទិញចុងក្រោយរបស់អ្នក៖**\n\n"
        
        for order_id, amount, status, date, del_status in history:
            status_icon = "⏳" if status in ["Pending", "Verifying"] else "✅" if status == "Paid" else "❌"
            del_icon = "Preparing 📦" if del_status == "Preparing" else "Shipping 🛵" if del_status == "Shipping" else "Delivered 🏁"
            
            date_str = date.strftime('%Y-%m-%d %H:%M') if hasattr(date, 'strftime') else str(date)
            
            history_text += (
                f"🆔 កូដបញ្ជាទិញ: `#ORD{order_id}`\n"
                f"📅 កាលបរិច្ឆេទ: {date_str}\n"
                f"💵 ទឹកប្រាក់សរុប: ${amount:.2f}\n"
                f"{status_icon} ស្ថានភាពលុយ: *{status}*\n"
                f"🚚 ស្ថានភាពដឹក: *{del_icon}*\n"
                f"-------------------------\n"
            )
        await update.message.reply_text(text=history_text, parse_mode="Markdown")
        
    elif user_text in ["📍 ទីតាំង និងម៉ោងធ្វើការ", "📍 ទីតាំងហាង"]:
        await update.message.reply_text("📍 ហាងយើងខ្ញុំបើកដំណើរការជារៀងរាល់ថ្ងៃ ចាប់ពីម៉ោង ៨:០០ ព្រឹក ដល់ ៨:០០ យប់។")
        
    else:
        # 🛠️ ផ្នែកកូដដែលបានកែសម្រួលវៃឆ្លាត៖ ឆែកស្កេនអក្សរអាសយដ្ឋានវាយដៃរបស់អតិថិជន
        if any(keyword in user_text for keyword in ["ផ្ទះ", "ជិត", "ផ្លូវ", "ភ្នំពេញ", "ខេត្ត", "ស្ទឹងមានជ័យ"]):
            context.user_data['delivery_location_link'] = f"អាសយដ្ឋានវាយដៃ៖ {user_text}"
            await update.message.reply_text(
                "📝 **ទទួលបានអាសយដ្ឋានវាយដៃរបស់លោកអ្នកហើយ!**\n\n"
                "ប្រព័ន្ធបានកត់ត្រាចូលទិន្នន័យដឹកជញ្ជូនរួចរាល់។ លោកអ្នកអាចចូលទៅកាន់ '🛒 មើលរទេះទិញទំនិញ' ដើម្បីគិតលុយបន្តបាទ。"
            )
        else:
            await update.message.reply_text("🙏 សូមប្រើប្រាស់ប៊ូតុងបញ្ជានៅអេក្រង់ខាងក្រោមដើម្បីបញ្ជាទិញទំនិញ។")


async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ចាត់ចែងរាល់សកម្មភាពចុចប៊ូតុង Inline"""
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data.startswith("cat_"):
        category_id = int(data.split("_")[1])
        products = get_products_by_category(category_id)
        
        if not products:
            await query.message.reply_text("🚫 បច្ចុប្បន្នមិនទាន់មានទំនិញនៅក្នុងប្រភេទនេះឡើយ។")
            return
            
        for name, price, stock, desc, product_id in products:
            product_text = f"📦 **{name}**\n💵 តម្លៃ: ${price:.2f}\n🔢 ស្តុក: {stock} គ្រឿង\n📝 ព័ត៌មាន: {desc}\n"
            keyboard = [[InlineKeyboardButton("🛒 បន្ថែមទៅក្នុងរទេះ", callback_data=f"buy_{product_id}")]]
            await query.message.reply_text(
                text=product_text, 
                reply_markup=InlineKeyboardMarkup(keyboard), 
                parse_mode="Markdown"
            )
            
    elif data.startswith("buy_"):
        product_id = int(data.split("_")[1])
        if 'cart' not in context.user_data:
            context.user_data['cart'] = {}
        context.user_data['cart'][product_id] = context.user_data['cart'].get(product_id, 0) + 1
        await query.message.reply_text("✅ បានបន្ថែមទំនិញទៅក្នុងរទេះ! សូមចុចប៊ូតុង 'មើលរទេះទិញទំនិញ' ដើម្បីគិតលុយ។")
        
    elif data.startswith("checkout_"):
        amount_usd = float(data.split("_")[1])
        tg_id = query.from_user.id
        
        # ទាញយកលីងទីតាំងដែលភ្ញៀវធ្លាប់ផ្ញើទុកក្នុង session
        location_link = context.user_data.get('delivery_location_link', 'មិនទាន់មានទីតាំង')
        
        # បង្កើត Order និងរក្សាទុកលីងទីតាំងចូលទៅក្នុង Database តែម្តង
        order_id = None
        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                """INSERT INTO orders (telegram_id, total_amount, delivery_location_link) 
                   VALUES (%s, %s, %s) RETURNING order_id;""",
                (tg_id, amount_usd, location_link)
            )
            order_id = cursor.fetchone()[0]
            conn.commit()
            cursor.close()
        except Exception as e:
            print(f"❌ Error inserting order with location: {e}")
        finally:
            if conn: release_db_connection(conn)
            
        # រក្សាទុក order_id ទៅក្នុង session សម្រាប់ប្រើពេលទទួលវិក្កយបត្រ
        context.user_data['last_order_id'] = order_id

        qr_payload = f"khqr://bakong?id=your_id@icbk&amount={amount_usd}&comment=ORDER{order_id}"
        
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(qr_payload)
        qr.make(fit=True)
        qr_image = qr.make_image(fill_color="black", back_color="white")
        
        bio = io.BytesIO()
        bio.name = 'bakong_khqr.png'
        qr_image.save(bio, 'PNG')
        bio.seek(0)
        
        caption_text = (
            f"🆔 **លេខកូដបញ្ជាទិញ៖ #ORD{order_id}**\n"
            f"💵 ទឹកប្រាក់សរុប៖ **${amount_usd:.2f}**\n\n"
            f"👉 សូមរក្សាទុករូបភាព QR នេះដើម្បីស្កេនទូទាត់ប្រាក់ រួចផ្ញើរូបភាពវិក្កយបត្រ (Screenshot) ត្រឡប់មកកាន់ទីនេះ។"
        )
        context.user_data['cart'] = {} # សម្អាតរទេះ
        
        await query.message.reply_photo(photo=bio, caption=caption_text, parse_mode="Markdown")


async def handle_receipt_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ចាប់យករូបភាពវិក្កយបត្រ Screenshot ផ្ញើទៅកាន់បុគ្គលិកហាង"""
    photo_file = update.message.photo[-1]
    file_id = photo_file.file_id
    order_id = context.user_data.get('last_order_id')
    tg_id = update.effective_user.id
    
    if not order_id:
        await update.message.reply_text("❌ រកមិនឃើញការបញ្ជាទិញដែលកំពុងរង់ចាំឡើយ។ សូមកម្មង់ម្តងទៀត។")
        return
        
    # កត់ត្រារូបភាពចូល DB
    update_order_receipt(order_id, file_id)
    
    phone_number = "មិនទាន់មាន"
    location_link = "មិនទាន់មាន"
    
    # ១. ទាញយកលេខទូរស័ព្ទ និងលីងទីតាំងរបស់ភ្ញៀវពី Database មកបង្ហាញ
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # ទាញយកលេខទូរស័ព្ទពីតារាង users មកប្រើប្រាស់
        cursor.execute("SELECT phone_number FROM users WHERE telegram_id = %s;", (tg_id,))
        user_res = cursor.fetchone()
        if user_res and user_res[0]:
            phone_number = user_res[0]
            
        # ទាញយកលីងទីតាំងដែលបានកត់ត្រាក្នុង orders 
        cursor.execute("SELECT delivery_location_link FROM orders WHERE order_id = %s;", (order_id,))
        order_res = cursor.fetchone()
        if order_res and order_res[0]:
            location_link = order_res[0]
            
        cursor.close()
    except Exception as e:
        print(f"❌ Error fetching details for admin: {e}")
    finally:
        if conn: 
            release_db_connection(conn)

    # ២. ផ្ញើសារប្រាប់អតិថិជន
    await update.message.reply_text(f"🧾 ហាងកំពុងពិនិត្យការទូទាត់សម្រាប់កូដបញ្ជាទិញ **#ORD{order_id}** របស់លោកអ្នក។")
    
    # ៣. ផ្ញើព័ត៌មានលម្អិតទាំងអស់ទៅឱ្យបុគ្គលិកហាង (Admin) ពិនិត្យដោយមិនបាច់ខលសួរ
    admin_text = (
        f"🔔 **មានការកម្ម៉ង់ និងទូទាត់ប្រាក់ថ្មី!**\n\n"
        f"🆔 កូដបញ្ជាទិញ៖ `#ORD{order_id}`\n"
        f"📱 លេខទូរស័ព្ទភ្ញៀវ៖ `{phone_number}`\n"
        f"📍 ទីតាំងដឹកជញ្ជូន៖ {location_link}\n\n"
        f"👉 វាយពាក្យបញ្ជាដើម្បីសម្រេច៖\n"
        f"/approve {order_id}  (បើលុយចូលគ្រប់)\n"
        f"/reject {order_id}   (បើវិក្កយបត្រក្លែងក្លាយ)"
    )
    
    try:
        # ផ្ញើទាំងរូបភាពវិក្កយបត្រ លេខទូរស័ព្ទ និងលីងផែនទីទៅ Admin ក្នុងពេលតែមួយ
        await context.bot.send_photo(chat_id=ADMIN_CHAT_ID, photo=file_id, caption=admin_text, parse_mode="Markdown")
        
        # សម្អាតទិន្នន័យបណ្តោះអាសន្នចេញដើម្បីកុំឱ្យជាន់គ្នាពេលកម្ម៉ង់លើកក្រោយ
        if 'delivery_location_link' in context.user_data:
            del context.user_data['delivery_location_link']
        if 'last_order_id' in context.user_data:
            del context.user_data['last_order_id']
            
    except Exception as e:
        print(f"❌ មិនអាចផ្ញើសារទៅកាន់ Admin បានទេ៖ {e}")