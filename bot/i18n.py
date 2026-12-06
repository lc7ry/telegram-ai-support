"""Internationalisation for the Telegram bot (English / Arabic / Sorani Kurdish).

All user-facing strings live here so adding a language is a data change, not a
code change. Usage::

    from bot.i18n import t
    t("welcome", lang="ckb")
    t("ticket_created", lang="ar", ref="TKT-7F2KQP")
"""
from __future__ import annotations

from typing import Dict

DEFAULT_LANGUAGE = "ckb"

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
    "audit_message_received": {"en": "Thanks. Your message has been recorded for administrator review.", "ar": "شكراً. تم تسجيل رسالتك لمراجعة المسؤولين.", "ckb": "سوپاس. نامەکەت بۆ پێداچوونەوەی ئەدمین تۆمار کرا."},
    "btn_audit": {"en": "🧾 Audit Log", "ar": "🧾 سجل التدقيق", "ckb": "🧾 تۆماری چاودێری"},
    "btn_closed_tickets": {"en": "📁 Closed Tickets", "ar": "📁 التذاكر المغلقة", "ckb": "📁 تیکێتە داخراوەکان"},
    "btn_urgent": {"en": "🚨 Urgent Support", "ar": "🚨 دعم عاجل", "ckb": "🚨 پشتگیری بەپەلە"},
    "btn_deposit": {"en": "💰 Deposit", "ar": "💰 إيداع", "ckb": "💰 پارەدان"},
    "btn_new_account": {"en": "🆕 New Account", "ar": "🆕 فتح حساب جديد", "ckb": "🆕 هەژماری نوێ"},
    "account_kind_deposit": {"en": "deposit", "ar": "إيداع", "ckb": "پارەدان"},
    "account_kind_new_account": {"en": "new account", "ar": "فتح حساب جديد", "ckb": "هەژماری نوێ"},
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
        "en": "👋 Welcome to {app} support!\n\nUse Urgent Support to contact our team. Other messages are privately recorded for administrator review.",
        "ar": "👋 مرحباً بك في دعم {app}!\n\nاستخدم الدعم العاجل للتواصل مع فريقنا. تُسجّل الرسائل الأخرى بشكل خاص لمراجعة المسؤولين.",
        "ckb": "👋 بەخێربێیت بۆ پشتگیری {app}!\n\nبۆ پەیوەندیکردن بە تیمەکەمان دوگمەی پشتگیری بەپەلە بەکاربهێنە. نامە ئاساییەکان بە شێوەیەکی تایبەتی بۆ ئەدمین تۆمار دەکرێن.",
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
        "en": "I'm your support assistant.\n\n• Urgent Support — contact a human agent immediately.\n• Other messages are recorded privately for administrator review.\n• Language — switch language.",
        "ar": "أنا مساعد الدعم الخاص بك.\n\n• الدعم العاجل — التواصل فوراً مع موظف.\n• تُسجّل الرسائل الأخرى بشكل خاص لمراجعة المسؤولين.\n• اللغة — تغيير اللغة.",
        "ckb": "من یاریدەدەری پشتگیریتە.\n\n• پشتگیری بەپەلە — دەستبەجێ پەیوەندی بە کارمەندەوە بکە.\n• نامە ئاساییەکان بە شێوەیەکی تایبەتی بۆ ئەدمین تۆمار دەکرێن.\n• زمان — گۆڕینی زمان.",
    },

    # ── ask a question ─────────────────────────────────────────────────
    "subject_prompt": {
        "en": "📝 First, enter a short subject/title for your ticket.",
        "ar": "📝 أولاً، أدخل عنواناً مختصراً للتذكرة.",
        "ckb": "📝 سەرەتا بابەتێکی کورت بۆ تیکێتەکەت بنووسە.",
    },
    "subject_empty": {
        "en": "Please enter a subject before continuing.",
        "ar": "يرجى إدخال عنوان قبل المتابعة.",
        "ckb": "تکایە پێش بەردەوامبوون بابەتێک بنووسە.",
    },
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
    "ticket_delivery_warning": {
        "en": "⚠️ Your ticket {ref} was saved, but I couldn't reach the support group. Please contact the administrator so they can check the group connection.",
        "ar": "⚠️ تم حفظ تذكرتك {ref}، لكن تعذّر الوصول إلى مجموعة الدعم. يرجى إبلاغ المسؤول للتحقق من اتصال المجموعة.",
        "ckb": "⚠️ تیکێتی {ref} پارێزرا، بەڵام نەمتوانی پەیوەندی بە گرووپی پشتگیرییەوە بکەم. تکایە بەڕێوەبەر ئاگادار بکەرەوە بۆ پشکنینی پەیوەندی گرووپەکە.",
    },

    "ask_escalated": {
        "en": "I couldn't find a confident answer in our knowledge base, so I've created ticket {ref} and our team will reply here shortly. 🙋",
        "ar": "لم أتمكن من إيجاد إجابة مؤكدة، لذا أنشأت التذكرة {ref} وسيرد فريقنا هنا قريباً. 🙋",
        "ckb": "وەڵامێکی دڵنیام نەدۆزییەوە، بۆیە تیکێتی {ref} دروست کرد و تیمەکەمان بەم زووانە وەڵام دەداتەوە. 🙋",
    },

    # ── urgent ─────────────────────────────────────────────────────────
    "urgent_prompt": {
        "en": "🚨 Please describe the urgent issue in one message. A human agent will be alerted immediately.",
        "ar": "🚨 يرجى وصف المشكلة العاجلة في رسالة واحدة. سيتم تنبيه موظف فوراً.",
        "ckb": "🚨 تکایە کێشە بەپەلەکە لە یەک نامەدا باس بکە. دەستبەجێ ئاگاداری کارمەند دەکرێت.",
    },
    "urgent_received": {
        "en": "🚨 Received. Ticket {ref} has been escalated and our team has been alerted. They will contact you here as soon as possible.",
        "ar": "🚨 تم الاستلام. تم تصعيد التذكرة {ref} وتنبيه فريقنا. سيتواصلون معك هنا في أقرب وقت.",
        "ckb": "🚨 وەرگیرا. تیکێتی {ref} بەرزکرایەوە و ئاگاداری تیمەکەمان کرا. بەم زووانە پەیوەندیت پێوە دەکەن.",
    },

    "account_subject_prompt": {
        "en": "📝 Enter a short subject for your request.",
        "ar": "📝 أدخل عنواناً مختصراً لطلبك.",
        "ckb": "📝 بابەتێکی کورت بۆ داواکارییەکەت بنووسە.",
    },
    "account_details_prompt": {
        "en": "✍️ Describe what you need. For deposits, include the amount, payment method and transaction reference if available. For a new account, include the account type and the information our team needs. Never send passwords, one-time codes (OTP), or full card/bank credentials.",
        "ar": "✍️ اشرح ما تحتاجه. للإيداع، اذكر المبلغ وطريقة الدفع ورقم العملية إن وجد. لفتح حساب، اذكر نوع الحساب والمعلومات اللازمة. لا ترسل كلمة المرور أو رموز التحقق لمرة واحدة أو بيانات البطاقة/الحساب البنكي الكاملة أبداً.",
        "ckb": "✍️ پێویستەکەت ڕوون بکەرەوە. بۆ پارەدان، بڕی پارە و شێوازی پارەدان و ژمارەی مامەڵە بنووسە ئەگەر هەتە. بۆ هەژماری نوێ، جۆری هەژمار و زانیارییە پێویستەکان بنووسە. هەرگیز وشەی نهێنی، کۆدی OTP، یان زانیاری تەواوی کارتی بانکی مەبنێرە.",
    },
    "account_group_unavailable": {
        "en": "Account and deposit requests are temporarily unavailable. Please contact support.",
        "ar": "طلبات فتح الحساب والإيداع غير متاحة مؤقتاً. يرجى التواصل مع الدعم.",
        "ckb": "داواکاری هەژمار و پارەدان بۆ ئێستا بەردەست نییە. تکایە پەیوەندی بە پشتگیرییەوە بکە.",
    },
    "account_ticket_received": {
        "en": "✅ Your {kind} request has been registered as ticket {ref}. Our team will contact you here.",
        "ar": "✅ تم تسجيل طلب {kind} برقم التذكرة {ref}. سيتواصل معك فريقنا هنا.",
        "ckb": "✅ داواکاری {kind} بە ژمارەی تیکێتی {ref} تۆمارکرا. تیمەکەمان لێرە پەیوەندیت پێوە دەکات.",
    },

    # ── tickets ────────────────────────────────────────────────────────
    "new_request_prompt": {
        "en": "Your previous ticket is closed. No new ticket has been created. To start another request, choose Urgent Support from the menu.",
        "ar": "تذكرتك السابقة مغلقة. لم يتم إنشاء تذكرة جديدة. لبدء طلب آخر، اختر الدعم العاجل من القائمة.",
        "ckb": "تیکێتە پێشووت داخراوە و هیچ تیکێتێکی نوێ دروست نەکراوە. بۆ دەستپێکردنی داواکارییەکی نوێ، لە پێڕستەوە «پشتگیری بەپەلە» هەڵبژێرە.",
    },
    "ticket_closed_notice": {
        "en": "🔒 Your ticket {ref} — {subject} — has been closed by our support team. It is no longer active. Thank you for contacting us.",
        "ar": "🔒 أُغلقت تذكرتك {ref} — {subject} — من قبل فريق الدعم. لم تعد نشطة. شكراً لتواصلك معنا.",
        "ckb": "🔒 تیکێتی {ref} — {subject} — لەلایەن تیمی پشتگیرییەوە داخرا. ئێستا چیتر چالاک نییە. سوپاس بۆ پەیوەندیکردنت.",
    },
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
        "ckb": "سوپاس — ئەمەم زیادکرد بۆ تیکێتی {ref}. تیمەکەمان لێرە وەڵام دەداتەوە.",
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
        "en": "🙏 Thank you for your rating ({rating}/5)!",
        "ar": "🙏 شكراً على تقييمك ({rating}/5)!",
        "ckb": "🙏 سوپاس بۆ هەڵسەنگاندنەکەت ({rating}/5)!",
    },
    "csat_comment_prompt": {
        "en": "Would you like to leave a comment about your experience? Send it now, or type /skip.",
        "ar": "هل ترغب في ترك تعليق حول تجربتك؟ أرسله الآن أو اكتب /skip.",
        "ckb": "دەتەوێت بۆچوونێک دەربارەی ئەزموونەکەت بنووسیت؟ ئێستا بینێرە، یان /skip بنووسە.",
    },
    "csat_comment_skipped": {
        "en": "No problem. Thank you!",
        "ar": "لا مشكلة. شكراً لك.",
        "ckb": "کێشە نییە. سوپاس!",
    },
    "csat_comment_saved": {
        "en": "✅ Your comment has been saved. Thank you!",
        "ar": "✅ تم حفظ تعليقك. شكراً لك!",
        "ckb": "✅ بۆچوونەکەت پارێزرا. سوپاس!",
    },
    "ticket_status_notice": {
        "en": "ℹ️ Ticket {ref} — {subject}: status changed to {status}.",
        "ar": "ℹ️ التذكرة {ref} — {subject}: تغيرت الحالة إلى {status}.",
        "ckb": "ℹ️ تیکێتی {ref} — {subject}: دۆخەکە گۆڕا بۆ {status}.",
    },

    # ── admin ──────────────────────────────────────────────────────────
    "admin_only": {"en": "⛔ This command is for support staff only.", "ar": "⛔ هذا الأمر لموظفي الدعم فقط.", "ckb": "⛔ ئەم فەرمانە تەنها بۆ کارمەندانی پشتگیرییە."},
    "admin_help": {
        "en": "🛠 Admin commands:\n/admin — this help\n/stats — dashboard summary\n/tickets [status] — list tickets\n/urgent — urgent & escalated queue\n/assign <ref> [agent] — assign a ticket\n/reply <ref> <text> — reply to the customer\n/close <ref> · /reopen <ref>\n/ban <id|@user> [reason] · /unban <id>\n/broadcast <text> — message all customers\n/agents — agents & workload\n/performance — staff performance\n/help — customer help",
        "ar": "🛠 أوامر الإدارة:\n/admin — هذه المساعدة\n/stats — ملخص اللوحة\n/tickets [status] — قائمة التذاكر\n/urgent — قائمة العاجلة\n/assign <رقم> [موظف] — تعيين\n/reply <رقم> <نص> — الرد على العميل\n/close <رقم> · /reopen <رقم>\n/ban <معرف> [سبب] · /unban <معرف>\n/broadcast <نص> — رسالة لكل العملاء\n/agents — الموظفون\n/performance — أداء الموظفين\n/help — مساعدة العميل",
        "ckb": "🛠 فەرمانەکانی ئەدمین:\n/admin — یارمەتی\n/stats — کورتەی داشبۆرد\n/tickets [دۆخ] — لیستی تیکێتەکان\n/urgent — ڕیزی بەپەلە\n/assign <ژمارە> [کارمەند] — دیاریکردن\n/reply <ژمارە> <دەق> — وەڵامدانەوە\n/close <ژمارە> · /reopen <ژمارە>\n/ban <ئایدی> [هۆکار] · /unban <ئایدی>\n/broadcast <دەق> — نامە بۆ هەموو کڕیارەکان\n/agents — کارمەندان\n/performance — ئەدای کارمەندان\n/help — یارمەتی کڕیار",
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
        "en": "🚨 URGENT TICKET\nRef: {ref}\nCustomer: {name} (id {tg})\nLanguage: {user_language}\nPriority: {priority}\nReason: {reason}\n\nMessage:\n{message}",
        "ar": "🚨 تذكرة عاجلة\nالرقم: {ref}\nالعميل: {name} (المعرف {tg})\nاللغة: {user_language}\nالأولوية: {priority}\nالسبب: {reason}\n\nالرسالة:\n{message}",
        "ckb": "🚨 تیکێتی بەپەلە\nژمارە: {ref}\nکڕیار: {name} (ئایدی {tg})\nزمان: {user_language}\nپێشینە: {priority}\nهۆکار: {reason}\n\nنامە:\n{message}",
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
