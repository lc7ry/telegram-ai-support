"""Internationalisation for the Telegram bot (English / Arabic / Sorani Kurdish).

All user-facing strings live here so adding a language is a data change, not a
code change. Usage::

    from bot.i18n import t
    t("welcome", lang="ckb")
    t("ticket_created", lang="ar", ref="TKT-7F2KQP")
"""
from __future__ import annotations

from typing import Dict

DEFAULT_LANGUAGE = "en"

LANGUAGES: Dict[str, str] = {
    "en": "🇬🇧 English",
    "ar": "🇸🇦 العربية",
    "ckb": "☀️ کوردی",
}

_STRINGS: Dict[str, Dict[str, str]] = {
    # ── generic ────────────────────────────────────────────────────────
    "menu_title": {
        "en": "Main menu — choose an option below.",
        "ar": "القائمة الرئيسية — اختر أحد الخيارات أدناه.",
        "ckb": "پێڕستی سەرەکی — یەکێک لە بژاردەکان هەڵبژێرە.",
    },
    "btn_ask": {"en": "❓ Ask a Question", "ar": "❓ اسأل سؤالاً", "ckb": "❓ پرسیار بکە"},
    "btn_urgent": {"en": "🚨 Urgent Support", "ar": "🚨 دعم عاجل", "ckb": "🚨 پشتگیری بەپەلە"},
    "btn_audit": {"en": "🧾 Audit Log", "ar": "🧾 سجل التدقيق", "ckb": "🧾 تۆماری چاودێری"},
    "btn_closed_tickets": {"en": "📁 Closed Tickets", "ar": "📁 التذاكر المغلقة", "ckb": "📁 تیکێتە داخراوەکان"},
    "btn_customer_support": {"en": "👥 Customers", "ar": "👥 العملاء", "ckb": "👥 کڕیارەکان"},
    "customer_support_menu_title": {"en": "Customer Support — choose New Account or Deposit:", "ar": "دعم العملاء — اختر فتح حساب جديد أو إيداع:", "ckb": "پشتگیری کڕیار — هەژماری نوێ یان پارەدان هەڵبژێرە:"},
    "btn_deposit": {"en": "💰 Deposit", "ar": "💰 إيداع", "ckb": "💰 پارەدان"},
    "btn_new_account": {"en": "🆕 New Account", "ar": "🆕 فتح حساب جديد", "ckb": "🆕 هەژماری نوێ"},
    "btn_my_tickets": {"en": "🎫 My Tickets", "ar": "🎫 تذاكري", "ckb": "🎫 تیکێتەکانم"},
    "btn_faq": {"en": "📖 FAQ", "ar": "📖 الأسئلة الشائعة", "ckb": "📖 پرسیارە باوەکان"},
    "btn_contact": {"en": "💬 Contact Support", "ar": "💬 اتصل بالدعم", "ckb": "💬 پەیوەندی بە پشتگیری"},
    "btn_status": {"en": "🔎 Check Ticket Status", "ar": "🔎 حالة التذكرة", "ckb": "🔎 دۆخی تیکێت"},
    "btn_language": {"en": "🌐 Language", "ar": "🌐 اللغة", "ckb": "🌐 زمان"},
    "btn_back": {"en": "⬅ Back to menu", "ar": "⬅ القائمة", "ckb": "⬅ بۆ پێڕست"},
    "btn_cancel": {"en": "✖ Cancel", "ar": "✖ إلغاء", "ckb": "✖ پاشگەزبوونەوە"},
    "error": {
        "en": "Something went wrong on our side. Please try again in a moment.",
        "ar": "حدث خطأ ما. يرجى المحاولة بعد قليل.",
        "ckb": "هەڵەیەک ڕوویدا. تکایە دواتر هەوڵ بدەوە.",
    },
    "cancelled": {"en": "Cancelled.", "ar": "تم الإلغاء.", "ckb": "هەڵوەشێنرایەوە."},

    # ── start / language ───────────────────────────────────────────────
    "welcome": {
        "en": "👋 Welcome to Money Hotel Support\n\nI can answer questions from our knowledge base, or connect you with a human agent. What would you like to do? \n\n for any issues in the bot let me know @chulass",
        "ar": "👋 مرحباً بك في دعم Money Hotel Support \n\nيمكنني الإجابة على أسئلتك، أو وصلك بموظف الدعم. ماذا تريد أن تفعل؟ \n\n @chulass",
        "ckb": "👋 بەخێربێیت بۆ Money hotel Support \n\n کێشەکەت باس بکەو ئێمەش یەینە خزمەتت \n\n بۆ هەر کێشەیەک نامە بنێرە بۆ @chulass",
    },
    "choose_language": {
        "en": "Please choose your language:",
        "ar": "الرجاء اختيار لغتك:",
        "ckb": "تکایە زمانت هەڵبژێرە:",
    },
    "language_set": {
        "en": "✅ Language set to English.",
        "ar": "✅ تم ضبط اللغة إلى العربية.",
        "ckb": "✅ زمان کرایە کوردی.",
    },
    "help": {
        "en": "I'm your support assistant.\n\n• Ask a Question — answered from our approved knowledge base.\n• Urgent Support — escalate to a human immediately.\n• My Tickets / Check Status — follow your requests.\n• Contact Support — reach the team.\n• Language — switch language.",
        "ar": "أنا مساعد الدعم الخاص بك.\n\n• اسأل سؤالاً — يتم الرد من قاعدة معرفتنا المعتمدة.\n• دعم عاجل — تصعيد فوري إلى موظف.\n• تذاكري / الحالة — تابع طلباتك.\n• اتصل بالدعم — التواصل مع الفريق.\n• اللغة — تغيير اللغة.",
        "ckb": "من یاریدەدەری پشتگیریتە.\n\n• پرسیار بکە — وەڵام لە بنکەی زانیاریمانەوە.\n• پشتگیری بەپەلە — خێرا بۆ کارمەند.\n• تیکێتەکانم / دۆخ — بەدواداچوونی داواکارییەکانت.\n• پەیوەندی — پەیوەندیکردن بە تیمەکە.\n• زمان — گۆڕینی زمان.",
    },

    # ── ask a question ─────────────────────────────────────────────────
    "ask_prompt": {
        "en": "✍️ Type your question and I'll do my best to help.",
        "ar": "✍️ اكتب سؤالك وسأساعدك بأفضل ما يمكن.",
        "ckb": "✍️ پرسیارەکەت بنووسە و باشترین یارمەتیت پێدەدەم.",
    },
    "ask_processing": {"en": "🤖 Looking into that…", "ar": "🤖 أبحث في الأمر…", "ckb": "🤖 لێکۆڵینەوە دەکەم…"},
    "ask_answered": {
        "en": "💡 {answer}\n\nWas that helpful?",
        "ar": "💡 {answer}\n\nهل كان ذلك مفيداً؟",
        "ckb": "💡 {answer}\n\n ئەوە یارمەتیدەر بوو؟",
    },
    "ask_escalated": {
        "en": "I couldn't find a confident answer in our knowledge base, so I've created ticket {ref} and our team will reply here shortly. 🙋",
        "ar": "لم أتمكن من إيجاد إجابة مؤكدة، لذا أنشأت التذكرة {ref} وسيرد فريقنا هنا قريباً. 🙋",
        "ckb": "وەڵامێکی دڵنیام نەدۆزییەوە، بۆیە تیکێتی {ref} دروست کرد و تیمەکەمان بەم زووانە وەڵام دەداتەوە. 🙋",
    },

    # ── urgent ─────────────────────────────────────────────────────────
    "urgent_prompt": {
        "en": "🚨 Let's create your urgent support ticket.",
        "ar": "🚨 لنقم بإنشاء تذكرة دعم عاجلة.",
        "ckb": "🚨 با تیکێتێکی پشتگیری بەپەلە دروست بکەین.",
    },
    "urgent_subject_prompt": {
        "en": "📝 First, enter a short subject for your urgent ticket.",
        "ar": "📝 أولاً، أدخل عنواناً مختصراً للتذكرة العاجلة.",
        "ckb": "📝 سەردێڕی کێشەکەت بنووسە تکایە..",
    },
    "urgent_details_prompt": {
        "en": "✍️ Now describe the urgent issue in detail. A human agent will be alerted immediately.",
        "ar": "✍️ الآن اشرح المشكلة العاجلة بالتفصيل. سيتم تنبيه موظف فوراً.",
        "ckb": "✍️ باسی کێشەکەت بکە لێرەدا وە دەتوانی ڕەسم بنێری بۆ جواب یانەوەی بە پەلە",
    },
    "urgent_received": {
        "en": "🚨 Received. Ticket {ref} has been escalated and our team has been alerted. They will contact you here as soon as possible.",
        "ar": "🚨 تم الاستلام. تم تصعيد التذكرة {ref} وتنبيه فريقنا. سيتواصلون معك هنا في أقرب وقت.",
        "ckb": "🚨 وەرگیرا. تیکێتی {ref}  ئاگاداری تیمەکەمان کرا. بەم زووانە پەیوەندیت پێوە دەکەین.",
    },

    "new_account_full_name": {"en": "Enter your full legal name as shown on your documents.", "ar": "أدخل اسمك الكامل كما يظهر في وثائقك.", "ckb": "ناوی تەواوی خۆت وەک لە بەڵگەنامەکانتدا نووسراوە بنووسە."},
    "new_account_phone": {"en": "Enter your phone number.", "ar": "أدخل رقم هاتفك.", "ckb": "ژمارەی تەلەفۆنەکەت بنووسە."},
    "new_account_email": {"en": "Enter an active email address. You will need it to recover your account.", "ar": "أدخل بريداً إلكترونياً فعالاً؛ ستحتاج إليه لاستعادة حسابك.", "ckb": "ئیمەیڵێکی چالاک بنووسە؛ بۆ گەڕاندنەوەی هەژمارەکەت پێویستت پێیە."},
    "new_account_email_invalid": {"en": "That email address doesn't look valid. Please enter an active email address.", "ar": "عنوان البريد الإلكتروني غير صالح. أدخل بريداً فعالاً.", "ckb": "ئەم ئیمەیڵە دروست نییە. تکایە ئیمەیڵێکی چالاک بنووسە."},
    "new_account_document_type": {"en": "Choose which identity document you will provide:", "ar": "اختر وثيقة الهوية التي ستقدمها:", "ckb": "ئەو بەڵگەنامەیە هەڵبژێرە کە پێشکەشی دەکەیت:"},
    "btn_passport": {"en": "🛂 Passport", "ar": "🛂 جواز السفر", "ckb": "🛂 پاسپۆرت"},
    "btn_national_id": {"en": "🪪 National ID", "ar": "🪪 البطاقة الوطنية", "ckb": "🪪 کارتی نیشتمانی"},
    "new_account_passport_front": {"en": "Send a clear photo of the FRONT of your passport identity page.", "ar": "أرسل صورة واضحة للوجه الأمامي لصفحة الهوية في جواز سفرك.", "ckb": "وێنەی ڕووی پێشەوەی پاسپۆرتەکەت بنێرە."},
    "new_account_passport_back": {"en": "Now send a clear photo of the BACK of your passport identity page.", "ar": "أرسل الآن صورة واضحة للوجه الخلفي لصفحة الهوية في جواز سفرك.", "ckb": "ئێستا وێنەی ڕووی پشتەوەی پاسپۆرتەکەت بنێرە."},
    "new_account_id_front": {"en": "Send the FRONT side of your national ID.", "ar": "أرسل صورة الوجه الأمامي للبطاقة الوطنية.", "ckb": "وێنەی ڕووی پێشەوەی کارتی نیشتمانی بنێرە."},
    "new_account_id_back": {"en": "Now send the BACK side of your national ID.", "ar": "أرسل الآن صورة الوجه الخلفي للبطاقة الوطنية.", "ckb": "ئێستا وێنەی پشتەوەی کارتی نیشتمانی بنێرە."},
    "new_account_info_front": {"en": "Send the FRONT side of your information card.", "ar": "أرسل الوجه الأمامي لبطاقة المعلومات.", "ckb": "وێنەی ڕووی پێشەوەی کارتی زانیاری بنێرە."},
    "new_account_info_back": {"en": "Now send the BACK side of your information card.", "ar": "أرسل الوجه الخلفي لبطاقة المعلومات.", "ckb": "ئێستا وێنەی پشتەوەی کارتی زانیاری بنێرە."},
    "deposit_start": {"en": "💰 We only accept deposits through First Iraqi Bank (FIB).\nTransfer to: {fib}\n\nEnter the amount you are depositing.", "ar": "💰 نقبل الإيداع عبر مصرف FIB فقط.\nحوّل إلى: {fib}\n\nأدخل مبلغ الإيداع.", "ckb": "💰 تەنها پارەدانی بانکی FIB وەردەگرین.\nبۆ ئەم ژمارەیە بنێرە: {fib}\n\nبڕی پارەی دانەکەت بنووسە."},
    "deposit_amount_prompt": {"en": "Enter the deposit amount using numbers.", "ar": "أدخل مبلغ الإيداع بالأرقام.", "ckb": "بڕی پارەدان بە ژمارە بنووسە."},
    "deposit_confirmation": {"en": "Have you completed the FIB transfer to {fib}? Choose YES or NO below.", "ar": "هل أكملت التحويل إلى {fib} عبر FIB؟ اختر نعم أو لا أدناه.", "ckb": "ئایا پارەکەت بۆ {fib} لە FIB ناردووە؟ لە خوارەوە بەڵێ یان نەخێر هەڵبژێرە."},
    "btn_yes": {"en": "✅ Yes", "ar": "✅ نعم", "ckb": "✅ بەڵێ"},
    "btn_no": {"en": "❌ No", "ar": "❌ لا", "ckb": "❌ نەخێر"},
    "deposit_not_made": {"en": "No deposit request was submitted. You can return when the transfer is complete.", "ar": "لم يتم إرسال طلب إيداع. يمكنك العودة بعد إتمام التحويل.", "ckb": "هیچ داواکاری پارەدانێک نەنێردرا. دوای تەواوکردنی ناردنی پارە دەتوانیت بگەڕێیتەوە."},
    "deposit_completed_notice": {"en": "✅ Your deposit has been completed successfully. Reference: {ref}", "ar": "✅ تم إكمال الإيداع بنجاح. رقم الطلب: {ref}", "ckb": "✅ پارەدانەکەت بە سەرکەوتوویی تەواو کرا. ژمارەی داواکاری: {ref}"},
    "deposit_proof_prompt": {"en": "Send a clear photo or image of your FIB transfer receipt. This is required.", "ar": "أرسل صورة واضحة لإيصال تحويل FIB. هذا إلزامي.", "ckb": "وێنەیەکی ڕوونی پسوولەی گواستنەوەی FIB بنێرە. ئەمە پێویستە."},
    "deposit_trading_account": {"en": "Enter your trading account number so the deposit can be credited to the correct account.", "ar": "أدخل رقم حساب التداول ليتم إضافة الإيداع إلى الحساب الصحيح.", "ckb": "ژمارەی ئەکاونتی ترەیدەکەت بنووسە بۆ ئەوەی پارەکە بۆ هەژماری دروست زیاد بکرێت."},

    "account_group_unavailable": {
        "en": "Account and deposit requests are temporarily unavailable. Please contact support. @chulass",
        "ar": "طلبات الحساب والإيداع غير متاحة مؤقتاً. يرجى التواصل مع الدعم @chulass .",
        "ckb": "داواکاری هەژمار و پارەدان بۆ ئێستا بەردەست نییە. تکایە پەیوەندی بە پشتگیرییەوە بکە @chulass .",
    },
    "account_kind_deposit": {"en": "deposit", "ar": "الإيداع", "ckb": "پارەدان"},
    "account_kind_new_account": {"en": "new account", "ar": "فتح حساب جديد", "ckb": "هەژماری نوێ"},
    "account_ticket_received": {
        "en": "✅ Your {kind} request has been registered as ticket {ref}. Our team will contact you here.",
        "ar": "✅ تم تسجيل طلب {kind} برقم التذكرة {ref}. سيتواصل معك فريقنا هنا.",
        "ckb": "✅ داواکاری {kind} بە ژمارەی تیکێتی {ref} تۆمارکرا. تیمەکەمان لێرە پەیوەندیت پێوە دەکات.",
    },
    "account_delivery_warning": {
        "en": "Your ticket {ref} was saved, but the team group could not be notified. Please contact support and provide this reference.",
        "ar": "تم حفظ تذكرتك {ref}، لكن تعذر إشعار مجموعة الفريق. يرجى التواصل مع الدعم وإرسال هذا الرقم.",
        "ckb": "تیکێتەکەت {ref} پارێزرا، بەڵام نەمانتوانی گرووپی تیم ئاگادار بکەینەوە. تکایە پەیوەندی بە پشتگیرییەوە بکە و ئەم ژمارەیە بدە.",
    },

    # ── tickets ────────────────────────────────────────────────────────
    "ticket_created": {
        "en": "✅ Ticket {ref} created. Our team will get back to you here. You can track it anytime via \"My Tickets\".",
        "ar": "✅ تم إنشاء التذكرة {ref}. سيعود إليك فريقنا هنا. يمكنك متابعتها في أي وقت عبر \"تذاكري\".",
        "ckb": "✅ تیکێتی {ref} دروستکرا. تیمەکەمان لێرە وەڵامت دەداتەوە. هەر کاتێک لە \"تیکێتەکانم\" بەدواداچوونی بکە.",
    },
    "my_tickets_title": {"en": "🎫 Your tickets:", "ar": "🎫 تذاكرك:", "ckb": "🎫 تیکێتەکانت:"},
    "my_tickets_empty": {
        "en": "You have no open tickets. Tap \"Ask a Question\" to get started.",
        "ar": "لا توجد لديك تذاكر مفتوحة. اضغط \"اسأل سؤالاً\" للبدء.",
        "ckb": "هیچ تیکێتێکی کراوەت نییە. \"پرسیار بکە\" دابگرە بۆ دەستپێکردن.",
    },
    "check_status_prompt": {
        "en": "🔎 Send the ticket reference (e.g. TKT-7F2KQP).",
        "ar": "🔎 أرسل رقم التذكرة (مثال: TKT-7F2KQP).",
        "ckb": "🔎 ژمارەی تیکێت بنێرە (بۆ نموونە TKT-7F2KQP).",
    },
    "check_status_not_found": {
        "en": "I couldn't find a ticket with that reference under your account.",
        "ar": "لم أجد تذكرة بهذا الرقم في حسابك.",
        "ckb": "تیکێتێک بەو ژمارەیە لە هەژمارەکەتدا نەدۆزییەوە.",
    },
    "ticket_summary": {
        "en": "🎫 {ref}\n📄 {subject}\n📌 Status: {status}\n⚡ Priority: {priority}\n🕒 Updated: {updated}",
        "ar": "🎫 {ref}\n📄 {subject}\n📌 الحالة: {status}\n⚡ الأولوية: {priority}\n🕒 آخر تحديث: {updated}",
        "ckb": "🎫 {ref}\n📄 {subject}\n📌 دۆخ: {status}\n⚡ پێشینە: {priority}\n🕒 نوێکردنەوە: {updated}",
    },
    "followup_received": {
        "en": "Thanks — I've added this to ticket {ref}. Our team will respond here.",
        "ar": "شكراً — أضفت هذا إلى التذكرة {ref}. سيرد فريقنا هنا.",
        "ckb": "سوپاس —  زیادکردرا بۆ تیکێتی {ref}. تیمەکەمان لێرە وەڵام دەداتەوە.",
    },
    "media_received": {
        "en": "📎 Thanks — I've added your attachment to ticket {ref}. Our team will review it.",
        "ar": "📎 شكراً — أضفت مرفقك إلى التذكرة {ref}. سيراجعه فريقنا.",
        "ckb": "📎 سوپاس — هاوپێچەکەتم زیادکرد بۆ تیکێتی {ref}. تیمەکەمان پێداچوونەوەی دەکات.",
    },
    "followup_nudge": {
        "en": "👋 Just checking in on ticket {ref} — is everything resolved, or can we help further?",
        "ar": "👋 نتابع التذكرة {ref} — هل تم الحل، أم يمكننا المساعدة أكثر؟",
        "ckb": "👋 بەدواداچوونی تیکێتی {ref} دەکەین — هەموو شتێک چارەسەر بوو، یان دەتوانین زیاتر یارمەتی بدەین؟",
    },

    # ── faq / contact ──────────────────────────────────────────────────
    "faq_title": {"en": "📖 Browse frequently asked questions:", "ar": "📖 تصفح الأسئلة الشائعة:", "ckb": "📖 پرسیارە باوەکان ببینە:"},
    "faq_empty": {
        "en": "No FAQ entries are available yet.",
        "ar": "لا توجد أسئلة شائعة متاحة بعد.",
        "ckb": "هێشتا هیچ پرسیارێکی باو بەردەست نییە.",
    },
    "contact_text": {
        "en": "💬 Our support team is here to help.\n\n• Ask a Question for instant answers\n• Use Urgent Support for emergencies\n• Or send a message and we'll open a ticket for you.",
        "ar": "💬 فريق الدعم هنا لمساعدتك.\n\n• اسأل سؤالاً للحصول على إجابات فورية\n• استخدم الدعم العاجل للحالات الطارئة\n• أو أرسل رسالة وسنفتح لك تذكرة.",
        "ckb": "💬 تیمی پشتگیری ئامادەیە یارمەتیت بدات.\n\n• پرسیار بکە بۆ وەڵامی خێرا\n• پشتگیری بەپەلە بەکاربهێنە بۆ حاڵەتە فریاکەوتووەکان\n• یان نامەیەک بنێرە و تیکێتێک بۆت دەکەینەوە.",
    },

    # ── limits / bans / hours ──────────────────────────────────────────
    "rate_limited": {
        "en": "Please slow down a little — try again in {seconds}s.",
        "ar": "يرجى التمهّل قليلاً — حاول مرة أخرى بعد {seconds} ثانية.",
        "ckb": "تکایە کەمێک هێواش بە — دوای {seconds} چرکە هەوڵ بدەوە.",
    },
    "flood_muted": {
        "en": "You're sending messages too quickly. Please wait a moment before continuing.",
        "ar": "أنت ترسل الرسائل بسرعة كبيرة. يرجى الانتظار قليلاً.",
        "ckb": "زۆر بەخێرایی نامە دەنێریت. تکایە کەمێک چاوەڕێ بکە.",
    },
    "banned_user": {
        "en": "Your access to support has been restricted. Please contact us by other means.",
        "ar": "تم تقييد وصولك إلى الدعم. يرجى التواصل معنا بطرق أخرى.",
        "ckb": "دەستڕاگەیشتنت بە پشتگیری سنووردار کراوە. تکایە بە ڕێگەی تر پەیوەندیمان پێوە بکە.",
    },
    "outside_hours": {
        "en": "ℹ️ We're currently outside support hours, but your message is saved and our team will reply as soon as we're back.",
        "ar": "ℹ️ نحن حالياً خارج ساعات الدعم، لكن رسالتك محفوظة وسيرد فريقنا فور عودتنا.",
        "ckb": "ℹ️ ئێستا لە دەرەوەی کاتژمێرەکانی پشتگیرین، بەڵام نامەکەت پارێزراوە و تیمەکەمان بەم زووانە وەڵام دەداتەوە.",
    },

    # ── csat ───────────────────────────────────────────────────────────
    "csat_intro": {
        "en": "Ticket {ref} has been resolved. How would you rate our support?",
        "ar": "تم حل التذكرة {ref}. كيف تقيّم دعمنا؟",
        "ckb": "تیکێتی {ref} چارەسەرکرا. پشتگیریمان چۆن هەڵدەسەنگێنیت؟",
    },
    "csat_thanks": {
        "en": "🙏 Thank you for your feedback ({rating}/5)!",
        "ar": "🙏 شكراً على ملاحظاتك ({rating}/5)!",
        "ckb": "🙏 سوپاس بۆ بۆچوونت ({rating}/5)!",
    },

    # ── admin ──────────────────────────────────────────────────────────
    "admin_only": {"en": "⛔ This command is for support staff only.", "ar": "⛔ هذا الأمر لموظفي الدعم فقط.", "ckb": "⛔ ئەم فەرمانە تەنها بۆ کارمەندانی پشتگیرییە."},
    "admin_help": {
        "en": "🛠 Admin commands:\n/admin — this help\n/stats — dashboard summary\n/tickets [status] — list tickets\n/urgent — urgent & escalated queue\n/assign <ref> [agent] — assign a ticket\n/reply <ref> <text> — reply to the customer\n/close <ref> · /reopen <ref>\n/ban <id|@user> [reason] · /unban <id>\n/broadcast <text> — message all customers\n/agents — agents & workload\n/help — customer help",
        "ar": "🛠 أوامر الإدارة:\n/admin — هذه المساعدة\n/stats — ملخص اللوحة\n/tickets [status] — قائمة التذاكر\n/urgent — قائمة العاجلة\n/assign <رقم> [موظف] — تعيين\n/reply <رقم> <نص> — الرد على العميل\n/close <رقم> · /reopen <رقم>\n/ban <معرف> [سبب] · /unban <معرف>\n/broadcast <نص> — رسالة لكل العملاء\n/agents — الموظفون\n/help — مساعدة العميل",
        "ckb": "🛠 فەرمانەکانی ئەدمین:\n/admin — یارمەتی\n/stats — کورتەی داشبۆرد\n/tickets [دۆخ] — لیستی تیکێتەکان\n/urgent — ڕیزی بەپەلە\n/assign <ژمارە> [کارمەند] — دیاریکردن\n/reply <ژمارە> <دەق> — وەڵامدانەوە\n/close <ژمارە> · /reopen <ژمارە>\n/ban <ئایدی> [هۆکار] · /unban <ئایدی>\n/broadcast <دەق> — نامە بۆ هەموو کڕیارەکان\n/agents — کارمەندان\n/help — یارمەتی کڕیار",
    },
    "stats_header": {
        "en": "📊 Support summary\n• Total tickets: {total}\n• Open: {open}\n• Urgent: {urgent}\n• Resolved: {resolved}\n• Overdue: {overdue}\n• Awaiting reply: {followup}\n• Customers: {users}\n• Active agents: {agents}",
        "ar": "📊 ملخص الدعم\n• إجمالي التذاكر: {total}\n• مفتوحة: {open}\n• عاجلة: {urgent}\n• محلولة: {resolved}\n• متأخرة: {overdue}\n• بانتظار الرد: {followup}\n• العملاء: {users}\n• الموظفون: {agents}",
        "ckb": "📊 کورتەی پشتگیری\n• کۆی تیکێتەکان: {total}\n• کراوە: {open}\n• بەپەلە: {urgent}\n• چارەسەرکراو: {resolved}\n• دواکەوتوو: {overdue}\n• چاوەڕوانی وەڵام: {followup}\n• کڕیارەکان: {users}\n• کارمەندە چالاکەکان: {agents}",
    },
    "no_tickets": {"en": "No tickets found.", "ar": "لا توجد تذاكر.", "ckb": "هیچ تیکێتێک نەدۆزرایەوە."},
    "admin_notfound": {"en": "Ticket {ref} not found.", "ar": "التذكرة {ref} غير موجودة.", "ckb": "تیکێتی {ref} نەدۆزرایەوە."},
    "assign_usage": {"en": "Usage: /assign <ref> [agent name]", "ar": "الاستخدام: /assign <رقم> [اسم الموظف]", "ckb": "بەکارهێنان: /assign <ژمارە> [ناوی کارمەند]"},
    "assign_ok": {"en": "✅ {ref} assigned to {agent}.", "ar": "✅ تم تعيين {ref} إلى {agent}.", "ckb": "✅ {ref} دیاریکرا بۆ {agent}."},
    "reply_usage": {"en": "Usage: /reply <ref> <text>", "ar": "الاستخدام: /reply <رقم> <نص>", "ckb": "بەکارهێنان: /reply <ژمارە> <دەق>"},
    "reply_ok": {"en": "✅ Reply sent on {ref}.", "ar": "✅ تم إرسال الرد على {ref}.", "ckb": "✅ وەڵام نێردرا بۆ {ref}."},
    "close_ok": {"en": "✅ Ticket {ref} closed.", "ar": "✅ أُغلقت التذكرة {ref}.", "ckb": "✅ تیکێتی {ref} داخرا."},
    "reopen_ok": {"en": "✅ Ticket {ref} reopened.", "ar": "✅ أُعيد فتح التذكرة {ref}.", "ckb": "✅ تیکێتی {ref} کرایەوە."},
    "ban_usage": {"en": "Usage: /ban <user_id|@username> [reason]", "ar": "الاستخدام: /ban <معرف> [سبب]", "ckb": "بەکارهێنان: /ban <ئایدی> [هۆکار]"},
    "ban_ok": {"en": "🚫 Customer {who} banned.", "ar": "🚫 تم حظر العميل {who}.", "ckb": "🚫 کڕیار {who} بلۆککرا."},
    "unban_ok": {"en": "✅ Customer {who} unbanned.", "ar": "✅ تم إلغاء حظر {who}.", "ckb": "✅ بلۆکی {who} لادرا."},
    "broadcast_usage": {"en": "Usage: /broadcast <text>", "ar": "الاستخدام: /broadcast <نص>", "ckb": "بەکارهێنان: /broadcast <دەق>"},
    "broadcast_ok": {"en": "📣 Broadcast queued for {count} customers.", "ar": "📣 تم جدولة بث لـ {count} عميل.", "ckb": "📣 پەخش بۆ {count} کڕیار ڕیزکرا."},
    "agents_header": {"en": "🧑‍💼 Agents & workload:", "ar": "🧑‍💼 الموظفون والعبء:", "ckb": "🧑‍💼 کارمەندان و بار:"},
    "agents_empty": {"en": "No agents configured.", "ar": "لا يوجد موظفون.", "ckb": "هیچ کارمەندێک ڕێکنەخراوە."},
    "urgent_header": {"en": "🚨 Urgent / escalated tickets:", "ar": "🚨 التذاكر العاجلة/المصعّدة:", "ckb": "🚨 تیکێتە بەپەلەکان:"},
    "take_ownership": {"en": "🙋 Take ownership", "ar": "🙋 تولَّ المسؤولية", "ckb": "🙋 خاوەندارێتی بکە"},
    "owner_taken": {"en": "🙋 Taken by {agent}.", "ar": "🙋 تم التعيين إلى {agent}.", "ckb": "🙋 لەلایەن {agent} وەرگیرا."},
    "owner_taken_customer": {
        "en": "An agent has picked up your ticket {ref} and will help you now.",
        "ar": "تولّى أحد الموظفين تذكرتك {ref} وسيساعدك الآن.",
        "ckb": "کارمەندێک تیکێتی {ref}ی وەرگرت و ئێستا یارمەتیت دەدات.",
    },
    "urgent_forward": {
        "en": "🚨 URGENT TICKET\nRef: {ref}\nCustomer: {name} (id {tg})\nLanguage: {customer_language}\nPriority: {priority}\nReason: {reason}\n\nMessage:\n{message}",
        "ar": "🚨 تذكرة عاجلة\nالرقم: {ref}\nالعميل: {name} (المعرف {tg})\nاللغة: {customer_language}\nالأولوية: {priority}\nالسبب: {reason}\n\nالرسالة:\n{message}",
        "ckb": "🚨 تیکێتی بەپەلە\nژمارە: {ref}\nکڕیار: {name} (ئایدی {tg})\nزمان: {customer_language}\nپێشینە: {priority}\nهۆکار: {reason}\n\nنامە:\n{message}",
    },
    "status_open": {"en": "open", "ar": "مفتوحة", "ckb": "کراوە"},
    "status_pending": {"en": "pending", "ar": "معلّقة", "ckb": "چاوەڕوان"},
    "status_assigned": {"en": "assigned", "ar": "مُعيّنة", "ckb": "دیاریکراو"},
    "status_waiting_customer": {"en": "waiting for you", "ar": "بانتظارك", "ckb": "چاوەڕوانی تۆ"},
    "status_resolved": {"en": "resolved", "ar": "محلولة", "ckb": "چارەسەرکراو"},
    "status_closed": {"en": "closed", "ar": "مغلقة", "ckb": "داخراو"},
}


def normalize_lang(code: str | None) -> str:
    """Return a supported language code, defaulting to English."""
    if not code:
        return DEFAULT_LANGUAGE
    lowered = code.lower()
    if lowered in LANGUAGES:
        return lowered
    if lowered.startswith("ar"):
        return "ar"
    if lowered.startswith("ku") or lowered.startswith("ckb"):
        return "ckb"
    return DEFAULT_LANGUAGE


def variants(key: str) -> list[str]:
    """All translations of ``key`` across supported languages (for matchers)."""
    entry = _STRINGS.get(key)
    if not entry:
        return []
    return list(entry.values())


def t(key: str, lang: str = DEFAULT_LANGUAGE, **kwargs) -> str:
    """Translate ``key`` into ``lang``, formatting any placeholders."""
    entry = _STRINGS.get(key)
    language = normalize_lang(lang)
    if entry is None:
        return key
    text = entry.get(language) or entry.get(DEFAULT_LANGUAGE) or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return text
    return text


__all__ = ["t", "variants", "LANGUAGES", "DEFAULT_LANGUAGE", "normalize_lang"]
