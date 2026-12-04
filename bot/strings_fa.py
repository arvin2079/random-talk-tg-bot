"""All user-facing Persian text (HTML parse mode) — SinGim («سین‌گیم») edition.

Conventions:
- Playful, casual spoken Persian (محاوره), short lines, dating-and-fun vibe; the user is «تو».
- «کوییز» = a whole quiz; «سؤال» = one question inside it; a pass = «مچ شدن».
- Persian digits only (format numbers with views.fa); half-spaces (ZWNJ) where Persian needs them.
- Never start a line with Latin text or a bare number, so Telegram lays the message out right-to-left.
- User-provided text must be HTML-escaped before it is put into these templates.
"""

# ---------- main menu (reply keyboard) ----------
BTN_PLAY = "🎲 بازی کن"
BTN_CREATE = "✨ کوییز بساز"
BTN_MINE = "🧩 کوییزهام"
BTN_UNLOCKS = "💘 مچ‌هام"
BTN_PROFILE = "😎 پروفایل"
BTN_INVITE = "🎁 دعوت رفقا"
BTN_BOOKMARKS = "📌 نشون‌کرده‌ها"
BTN_HISTORY = "🕹 بازی‌هام"
BTN_ME = "😎 من"
BTN_HELP = "🤔 چطوریه؟"
# Buttons of the old 8-button menu: still understood (people keep old keyboards), mapped into the hub.
LEGACY_MENU = (BTN_MINE, BTN_UNLOCKS, BTN_PROFILE, BTN_INVITE, BTN_BOOKMARKS, BTN_HISTORY)

# ---------- hub («😎 من») ----------
HUB = (
    "😎 <b>{name}</b>\n\n"
    "⚡️ بازی امروز: {left} از {limit}\n"
    "🧩 کوییزهات: {quizzes}\n"
    "💘 مچ‌هات: {conns}\n\n"
    "کجا بریم؟ 👇"
)
HUB_DEFAULT_NAME = "پنل من"
BTN_HUB_PROFILE = "⚙️ پروفایل و فیلترها"
BTN_INVITE_SEND = "📨 پیام دعوت رو بده"
BTN_GO_PLAY = "🎲 بازی کن"
BTN_GO_CREATE = "✨ کوییز بساز"

# ---------- leaving a flow ----------
LEAVE_PLAY = "🙈 وسط بازی‌ای و جوابات هنوز ثبت نشده!\nادامه می‌دی یا می‌ری؟"
LEAVE_CREATE = "🙈 وسط ساختن کوییزی و سؤالت هنوز ذخیره نشده!\nادامه می‌دی یا می‌ری؟"
BTN_STAY = "▶️ ادامه می‌دم"
BTN_LEAVE = "🚪 می‌رم"
PLAY_CANCELLED = "👋 بازی نصفه موند؛ نگران نباش، از فرصتات چیزی کم نشد."
CREATE_CANCELLED = "👋 ساختن کوییز کنسل شد."
BTN_COMPLETE_PROFILE = "✨ پروفایلمو کامل کن"

# ---------- generic ----------
GENERIC_ERROR = "😵‍💫 یه چیزی قاطی کرد! چند لحظه دیگه دوباره امتحان کن."
SLOW_DOWN = "🐢 یواش‌تر رفیق!"
CANCELLED = "👌 کنسل شد."
NOT_FOUND = "🫥 اینو پیدا نکردم یا دیگه نیست."
BANNED = "⛔️ حسابت بسته شده."
MAIN_MENU = "🏠 برگشتیم خونه 👇"
BTN_CANCEL = "❌ بی‌خیال"
BTN_BACK = "🔙 برگرد"
BTN_CONFIRM = "✅ اوکی"
UNKNOWN_INPUT = "🤔 نگرفتم چی گفتی! از دکمه‌های پایین استفاده کن 👇"
HELP = (
    "💘 <b>سین‌گیم چطوریه؟</b>\n\n"
    "✨ یه کوییز از خودت بساز: چند تا سؤال که فقط آدمِ هم‌موجت جوابشونو می‌دونه.\n"
    "🎯 بگو چند تا جواب درست لازمه.\n"
    "🎲 بقیه کوییزتو بازی می‌کنن، تو هم مال اونا رو.\n"
    "💘 هر کی قبول بشه، مچ می‌شین: آیدی همو می‌گیرین و مستقیم گپ می‌زنین. اگه جایزه گذاشته باشی، اونم بهش می‌رسه.\n"
    "🕶 می‌تونی کوییزتو ناشناس بذاری؛ اون‌وقت فقط جایزه‌ت رو می‌گیرن.\n"
    "🔗 لینک کوییزتو هر جا خواستی بفرست.\n\n"
    "🧭 <b>منو</b>\n"
    "• 🎲 بازی کن: کوییزهای شانسی، با «⏮ قبلی» و «⏭ بعدی» بچرخ.\n"
    "• ✨ کوییز بساز: سؤالا و جواباتو بنویس.\n"
    "• 😎 من: کوییزهات، مچ‌هات، نشون‌کرده‌ها، بازی‌هات، پروفایل و دعوت رفقا.\n\n"
    "⚙️ <b>دستورها</b>\n"
    "• منوی اصلی: /start\n"
    "• کنسل کردن کار فعلی: /cancel\n"
    "• حذف حساب: /delete"
)

# ---------- force join ----------
JOIN_REQUIRED = "🔐 اول عضو اینا شو، بعد «عضو شدم» رو بزن تا بریم سراغ بازی:"
BTN_JOINED = "✅ عضو شدم"
JOIN_STILL_MISSING = "😏 هنوز عضو همه نشدی!"
JOIN_OK = "✅ عضویتت اوکیه، بزن بریم!"

# ---------- onboarding (2 short steps) ----------
WELCOME = (
    "سلام سلام! 👋 به <b>سین‌گیم</b> خوش اومدی 💘\n\n"
    "اینجا آدما با بازی کردن کوییزِ همدیگه مچ می‌شن؛ نه با عکس، با سلیقه و ذهن 😉\n"
    "فقط سه قدم کوچیک (دوتاش اختیاری):"
)
ASK_SEX = "1️⃣ آقایی یا خانم؟\n<i>(بعداً از پروفایل هم می‌شه عوضش کرد)</i>"
BTN_MALE = "👨 آقا"
BTN_FEMALE = "👩 خانم"
ASK_PROVINCE = "2️⃣ کدوم استانی؟ 📍\n<i>(اختیاری؛ می‌تونی رد شی و بعداً تنظیمش کنی)</i>"
BTN_SKIP_STEP = "⏭ رد شو"
BTN_USE_TG_NAME = "👤 همون اسم تلگرامم: {name}"
ASK_NAME = (
    "3️⃣ با چه اسمی صدات کنن؟ ✍️\n"
    "این اسم فقط وقتی با کسی مچ بشی، کنار آیدیت بهش نشون داده می‌شه.\n"
    "<i>(اختیاری؛ حداکثر {max} حرف. اسمتو بفرست یا رد شو)</i>\n\n"
    "<i>با ادامه دادن قبول می‌کنی که: هر کی کوییزِ غیرناشناس تو رو قبول بشه، آیدی تلگرامتو می‌بینه "
    "و تو هم آیدی اونو. هر وقت خواستی با /delete حسابتو پاک کن.</i>"
)
NO_USERNAME_WARN = (
    "⚠️ تو تلگرام <b>یوزرنیم</b> نداری! ممکنه مچ‌هات نتونن بهت پیام بدن.\n"
    "از تنظیمات تلگرام یه یوزرنیم بساز تا کسی از دستت نره 😉"
)
ONBOARD_DONE = "🎉 آماده‌ای! یه کوییز بساز یا برو کوییزِ بقیه رو بازی کن."
ONBOARD_FIRST = "اول ثبت‌نامتو تموم کن 👇"

TEXT_ERRORS = {
    "empty": "خالیه که! دوباره بفرست.",
    "too_short": "یه کم کوتاهه؛ حداقل {min} حرف بنویس.",
    "too_long": "زیادی بلنده؛ حداکثر {max} حرف.",
    "has_link": "لینک و آیدی و آدرس سایت ممنوعه 🙅",
}
SEND_TEXT_ONLY = "فقط متن بفرست لطفاً 🙏"

# ---------- create quiz ----------
CREATE_LIMIT = "الان {n} تا کوییز داری که سقفشه؛ اول یکی رو پاک کن."
CREATE_GUIDE = (
    "💡 <b>چند تا نکته قبل از ساختن:</b>\n\n"
    "🤖 جوابای تشریحی رو <b>هوش مصنوعی</b> با جواب تو مقایسه می‌کنه؛ غلط تایپی و فینگلیش اوکیه، "
    "ولی جواب متفاوت نه.\n\n"
    "✅ سؤالی بپرس که فقط آدمِ هم‌موجت بلده.\n"
    "✅ جوابو کامل بنویس؛ اگه چند جواب درسته، همه رو بنویس.\n"
    "❌ سؤال مبهم («چی دوست دارم؟») یا بله/خیر نپرس.\n"
    "🔒 آدرس و شماره و این‌جور چیزا رو ننویس.\n\n"
    "😍 <b>چند تا مثال:</b>\n\n"
    "👍 قرار اول ایده‌آلم کجاست؟\n"
    "      جواب: کافهٔ دنج، یا قدم زدن تو پارک\n\n"
    "👍 کدوم فصلو بیشتر دوست دارم؟\n"
    "      جواب: پاییز\n\n"
    "👍 آهنگ مورد علاقه‌م از کیه؟\n"
    "      جواب: شادمهر (یا هر آهنگی از شادمهر)\n\n"
    "👎 چی خوشحالم می‌کنه؟ ← زیادی مبهمه\n"
    "👎 چای دوست دارم؟ ← بله/خیره، با شانس درست می‌شه\n\n"
    "🔘 <b>چندگزینه‌ای هم می‌شه:</b> موقع جواب «🔘 چندگزینه‌ای» رو بزن، گزینه‌ها رو یکی‌یکی بفرست "
    "و درسته رو انتخاب کن. گزینه‌های غلط رو هم باورپذیر بنویس 😏"
)
CREATE_ASK_TITLE = (
    "🏷 <b>کوییز جدید!</b>\n\n"
    "یه <b>اسم</b> باحال براش بفرست (حداکثر {max} حرف)؛ مثلاً «چقدر منو می‌شناسی؟» یا «فقط فیلم‌بازها» 🍿\n"
    "<i>اگه اسم نمی‌خوای، «بدون اسم» رو بزن.</i>"
)
BTN_NO_TITLE = "⏭ بدون اسم"
CREATE_ASK_Q = (
    "✏️ <b>سؤال {n}</b> رو بفرست:\n<i>حداکثر {max} سؤال. همون لحظه ذخیره می‌شه و بعداً هم قابل ویرایشه.</i>"
)
ANSWER_GUIDE = (
    "🤖 <b>جواب تشریحی رو هوش مصنوعی چک می‌کنه:</b> معنی رو مقایسه می‌کنه، نه املا رو. "
    "پس جوابو <b>کامل</b> بنویس؛ اگه چند تا جواب قبوله، همه رو بنویس.\n"
    "💡 <b>مثلاً:</b>\n"
    "• «قرمه‌سبزی (قیمه هم قبوله)»\n"
    "• «پاییز، به‌خاطر بارون»\n"
    "• «شمال یا جنوب؛ هر دو درسته»"
)
CREATE_ASK_ANSWER = (
    "✅ حالا <b>جواب درستِ</b> سؤال {n} رو بفرست.\n\n"
    + ANSWER_GUIDE
    + "\n\n<i>یا «🔘 چندگزینه‌ای» رو بزن و گزینه بذار.</i>"
)
BTN_MAKE_MC = "🔘 چندگزینه‌ای"
CREATE_ASK_OPTION_FIRST = (
    "🔘 <b>چندگزینه‌ای</b>\n\n"
    "گزینه‌ها رو <b>یکی‌یکی</b> بفرست (هر پیام یه گزینه، حداکثر {len} حرف).\n"
    "<i>بعد از حداقل {min} گزینه، درسته رو انتخاب می‌کنی.</i>\n\n"
    "✍️ <b>گزینهٔ ۱</b>:"
)
CREATE_OPTIONS_PROGRESS = "🔘 <b>گزینه‌ها تا الان</b> ({k} از حداکثر {max}):\n\n{options}\n\n{next}"
CREATE_OPTION_NEXT = "✍️ <b>گزینهٔ {n}</b> رو بفرست؛ هنوز {left} تای دیگه جا داره."
CREATE_OPTION_NEXT_MIN = "✍️ <b>گزینهٔ {n}</b> رو بفرست (حداقل {min} گزینه لازمه)."
CREATE_OPTIONS_FULL = "به سقف {max} گزینه رسیدی 👌"
BTN_OPTIONS_DONE = "✅ بسه؛ درسته رو انتخاب کنم"
BTN_OPTION_UNDO = "✏️ درست کردن گزینهٔ آخر"
CREATE_OPTION_REMOVED = "✏️ گزینهٔ «{o}» برداشته شد؛ درستشو بفرست."
BTN_FIX_Q = "✏️ درست کردن سؤال"
BTN_FIX_LAST = "✏️ درست کردن سؤال {n}"
BTN_KEEP_Q = "↩️ همونطوری بمونه"
BTN_KEEP_ANSWER = "👍 همون جواب قبلی"
CREATE_FIX_Q = "✏️ سؤال {n} الان اینه:\n<blockquote>{q}</blockquote>\n\nمتن درستشو بفرست:"
CREATE_FIX_LAST = "✏️ <b>درست کردن سؤال {n}</b>\n<blockquote>{q}</blockquote>"
CREATE_PREV_ANSWER = "جواب فعلی: <b>{a}</b>"
CREATE_CHOICES_LONG = "هر گزینه حداکثر {len} حرف."
CREATE_CHOICES_DUP = "اینو قبلاً گذاشتی 😅"
CREATE_ASK_CORRECT = "✅ کدوم گزینه <b>درسته</b>؟"
CREATE_Q_SAVED = "✅ <b>سؤال {n} ذخیره شد.</b>\n\n✏️ <b>سؤال {next}</b> رو بفرست، یا:"
CREATE_MAX_REACHED = "✅ سؤال {n} ذخیره شد. به سقف {max} سؤال رسیدی."
BTN_FINISH = "🏁 سؤالا تموم"
BTN_REVIEW_QUESTIONS = "✏️ مرور و ویرایش سؤالا"
CREATE_ASK_K = "🎯 برای مچ شدن، حداقل چند تا جواب درست (از {n}) لازمه؟"
CREATE_DRAFT_KEPT = (
    "📝 کوییزت به‌صورت <b>پیش‌نویس</b> ذخیره شد؛ هر وقت خواستی از «😎 من» ← «🧩 کوییزهام» ادامه بده."
)
CREATE_DONE = "🚀 <b>کوییزت منتشر شد!</b> هر کی قبول بشه خبرت می‌کنم 💘 لینکشو بگیر و پخشش کن 👇"
PICKED = "☑️ انتخابت: {choice}"
CHOICE_LINE = "<b>{n}.</b> {c}"
CHOICES_HINT = "👇 با دکمه‌ها انتخاب کن:"
ALREADY_CONNECTED_NOTE = (
    "💘 <b>تو و سازندهٔ این کوییز قبلاً مچ شدین</b> (تو «😎 من» ← «💘 مچ‌هام» هست).\n"
    "بازم می‌خوای بازیش کنی؟ اگه آره، «🚀 بزن بریم» رو بزن."
)
PICK_A_CHOICE = "👆 یکی از گزینه‌های بالا رو انتخاب کن."
PREVIEW_CHOICE = "✅ <b>{c}</b>"

# ---------- my quizzes / quiz editor ----------
MINE_EMPTY = "هنوز کوییزی نساختی! با «✨ کوییز بساز» شروع کن 😉"
MINE_TITLE = "🧩 <b>کوییزهام</b>\n<i>یکی رو انتخاب کن تا ببینی، ویرایش کنی یا پخشش کنی.</i>"
MINE_ITEM = "{title} • {n} سؤال • {status}"
UNTITLED = "کوییز {id}"
STATUS = {
    "draft": "📝 پیش‌نویس",
    "active": "🟢 فعال",
    "paused": "⏸ خاموش",
    "hidden": "🚫 مخفی (بررسی مدیر)",
    "deleted": "🗑 پاک‌شده",
}
ED_QUIZ = (
    "🧩 <b>{title}</b> — {status}\n"
    "🎯 قبولی با {k} از {n} • 🎮 بازی‌ها: {attempts} • 💘 مچ‌ها: {passes}\n"
    "💬 پیام: {message}\n"
    "🎁 جایزه: {rewards}\n"
    "🎟 ظرفیت: {capacity}\n"
    "👁 نمایش: {visibility}\n\n"
    "{questions}"
)
ED_REWARD_NONE = "⚠️ هیچی (ناشناسه و جایزه نذاشتی)"
ED_CAPACITY_UNLIMITED = "نامحدود"
ED_CAPACITY_OF = "{passes} از {max} مچ"
ED_CAPACITY_FULL = "{passes} از {max} مچ — <b>پر شد و خاموشه</b>"
BTN_ED_CONTACT_ON = "🕶 ناشناسش کن"
BTN_ED_CONTACT_OFF = "👤 آیدیمو نشون بده"
BTN_ED_CAPACITY = "🎟 ظرفیت"
BTN_ED_INSIGHTS = "📊 آمار و جوابا"
ED_CONTACT_TURNED_ON = "✅ از این به بعد مچ‌ها آیدیتو می‌بینن."
ED_CONTACT_TURNED_OFF = "🕶 ناشناس شد: از این به بعد آیدیت به کسی داده نمی‌شه، فقط جایزه."
NEED_PRIZE_FOR_HIDDEN = "برای ناشناس شدن، اول یه جایزه بذار؛ وگرنه کسی که قبول می‌شه دستش خالی می‌مونه 😅"
CANT_REMOVE_LAST_REWARD = "کوییز ناشناسه و این تنها جایزه‌شه؛ اول یه جایزهٔ دیگه بذار یا آیدیتو نشون بده."
NEED_REWARD = "کوییز باید حداقل یه جایزه داشته باشه: آیدی تو یا یه جایزهٔ دیگه."
ED_CAPACITY = (
    "🎟 <b>ظرفیت</b>\n\n"
    "بعد از چند تا مچ، کوییز خودش خاموش بشه؟ وقتی خاموش شد، دیگه به کسی نشون داده نمی‌شه تا "
    "خودت دوباره روشنش کنی.\n\n"
    "الان: {capacity}\n\n"
    "یه دکمه بزن یا یه عدد بفرست:"
)
ED_RESUME_ASK = (
    "▶️ <b>روشن کردن دوباره</b>\n\n"
    "این دور بعد از چند تا مچ دوباره خاموش بشه؟ شمارش از صفر شروع می‌شه.\n\n"
    "یه دکمه بزن یا یه عدد بفرست:"
)
ED_RESUMED = "▶️ کوییز دوباره روشن شد!"
ED_LIMIT_REACHED_NOW = "این ظرفیت از مچ‌های همین دور کمتره؛ کوییز خاموش شد."
INSIGHTS = (
    "📊 <b>آمار «{title}»</b>\n\n"
    "👥 آدما: {takers} • 🎮 بازی‌ها: {attempts} • 💘 مچ‌ها: {passes} ({rate}٪)\n"
    "🎟 این دور: {round}\n\n"
    "<b>درصد جواب درست هر سؤال:</b>\n{per_question}\n\n"
    "<b>بازی‌ها</b> (جدیدترین اول؛ برای دیدن جوابا شماره‌شو بزن):\n{rows}"
)
INSIGHTS_Q_LINE = "<b>{i}.</b> {q} — {rate}٪"
INSIGHTS_ROW = "<b>{n}.</b> {who} • {score} {mark} • {when}"
INSIGHTS_ANON = "🕶 ناشناس"
INSIGHTS_DELETED = "حساب پاک‌شده"
INSIGHTS_EMPTY = "<i>هنوز کسی بازیش نکرده.</i>"
INSIGHTS_NONE = "—"
INSIGHT_ATTEMPT = "📝 <b>بازی {n}</b> • {who}\n{score} {mark} • {when}\n\n{answers}"
INSIGHT_ANSWER = "<b>{i}.</b> {q}\n{mark} <i>{a}</i>"
INSIGHT_NO_ANSWER = "—"
BTN_INSIGHTS_MORE = "⬅️ قدیمی‌ترا"
BTN_INSIGHTS_NEWER = "➡️ جدیدترا"
BTN_BACK_INSIGHTS = "🔙 آمار"
INSIGHTS_ANON_N = "🕶 ناشناس {n}"
INSIGHT_PASS = "✅"
INSIGHT_FAIL = "❌"
INSIGHT_SCORE = "{c} از {t}"
INSIGHT_OLD_QUESTION = "<i>(سؤال پاک‌شده)</i>"
AGO_NOW = "همین الان"
AGO_MIN = "{n} دقیقه پیش"
AGO_HOUR = "{n} ساعت پیش"
AGO_DAY = "{n} روز پیش"
ED_QUIZ_LINE = "<b>{i}.</b> {icon} {q}"
ED_NO_QUESTIONS = "<i>هنوز سؤال نداره؛ «➕ سؤال جدید» رو بزن.</i>"
ED_DRAFT_HINT = "\n\n📝 <i>پیش‌نویسه و کسی نمی‌بینتش؛ آماده شد «🚀 منتشرش کن» رو بزن.</i>"
ED_EDIT_HINT = "\n\n<i>برای ویرایش هر سؤال، شماره‌شو بزن.</i>"
ED_QUESTION = "❓ <b>سؤال {i} از {n}</b> — {kind}\n\n{q}\n\n{answer}"
ED_KIND_TEXT = "✍️ تشریحی (چک با هوش مصنوعی)"
ED_KIND_MC = "🔘 چندگزینه‌ای"
ED_TEXT_ANSWER = "✅ <b>جواب درست:</b> {a}"
ED_OPTION = "🔘 <b>گزینهٔ {o}</b> از سؤال {i}:\n\n{text}\n\n{state}"
ED_OPTION_IS_CORRECT = "✅ این گزینهٔ درسته."
ED_OPTION_NOT_CORRECT = "▫️ گزینهٔ غلط"
BTN_ED_Q = "✏️ {i}"
BTN_ED_ADD_Q = "➕ سؤال جدید"
BTN_ED_TITLE = "🏷 اسم"
BTN_ED_K = "🎯 حد قبولی"
BTN_ED_QTEXT = "✏️ متن سؤال"
BTN_ED_ANSWER = "✏️ جواب درست"
BTN_ED_TO_MC = "🔘 چندگزینه‌ایش کن"
BTN_ED_TO_TEXT = "✍️ تشریحیش کن"
BTN_ED_OPTION = "✏️ گزینهٔ {o}"
BTN_ED_ADD_OPTION = "➕ گزینهٔ جدید"
BTN_ED_UP = "⬆️ بالاتر"
BTN_ED_DOWN = "⬇️ پایین‌تر"
BTN_ED_DEL_Q = "🗑 پاک کردن سؤال"
BTN_ED_OTEXT = "✏️ ویرایش متن"
BTN_ED_OCORRECT = "✅ این درسته"
BTN_ED_ODEL = "🗑 پاک کردن گزینه"
BTN_BACK_QUIZ = "🔙 برگرد به کوییز"
BTN_BACK_QUESTION = "🔙 برگرد به سؤال"
BTN_BACK_MINE = "🔙 کوییزهام"
BTN_PUBLISH = "🚀 منتشرش کن"
BTN_PAUSE = "⏸ خاموشش کن"
BTN_RESUME = "▶️ روشنش کن"
BTN_DELETE = "🗑 پاک کردن کوییز"
BTN_DELETE_Q_YES = "🗑 آره، پاکش کن"
ASK_TITLE_EDIT = "🏷 اسم جدیدو بفرست (حداکثر {max} حرف):"
ASK_QTEXT_EDIT = "✏️ متن جدید سؤال {i} رو بفرست:\n\n<i>{q}</i>"
ASK_ANSWER_EDIT = "✏️ جواب درست جدید سؤال {i} رو بفرست:\n\n<i>{q}</i>\n\n" + ANSWER_GUIDE
ASK_OPTION_EDIT = "✏️ متن جدید گزینهٔ {o} رو بفرست:\n\n<i>{text}</i>"
ASK_OPTION_ADD = "➕ متن گزینهٔ جدید سؤال {i} رو بفرست (حداکثر {len} حرف):"
ED_SAVED = "✅ ذخیره شد."
ED_TO_TEXT_DONE = "✍️ تشریحی شد؛ جواب درستش همون گزینهٔ درست قبلیه."
ED_CANT_DEL_CORRECT = "این گزینهٔ درسته! اول یه گزینهٔ دیگه رو درست کن."
ED_MIN_OPTIONS = "چندگزینه‌ای حداقل {min} گزینه می‌خواد."
ED_MAX_OPTIONS = "حداکثر {max} گزینه."
ED_LAST_QUESTION = "کوییز روشن حداقل یه سؤال لازم داره؛ اول خاموشش کن."
ED_MAX_QUESTIONS = "به سقف {max} سؤال رسیدی."
ED_NEED_QUESTION = "اول حداقل یه سؤال اضافه کن."
CONFIRM_DELETE_QUESTION = "⚠️ سؤال {i} پاک بشه؟\n\n<i>{q}</i>"
CONFIRM_DELETE_QUIZ = "⚠️ مطمئنی؟ این کوییز برای همیشه پاک می‌شه."
QUIZ_DELETED = "🗑 پاک شد."
ANSWER_UPDATED = "✅ جواب عوض شد."
# ---------- banner and prize ----------
CARD_MESSAGE = "💬 <b>از طرف سازنده:</b>\n<i>{text}</i>\n\n"
INLINE_MESSAGE = "💬 {text}\n\n"
CARD_REWARDS = "🎁 <b>جایزه:</b> {items}\n"
REWARD_CONTACT = "آیدی تلگرام سازنده"
REWARD_PRIZE = "جایزه از سازنده: {kinds}"
REWARD_KIND_SEP = "، "
PRIZE_KIND_LINK = "🔗 لینک"
PRIZE_KIND_TEXT = "📝 متن"
REWARD_ANON = "🕶 <b>ناشناس</b> (آیدی سازنده داده نمی‌شه)"
REWARD_JOIN = " + "
CARD_CAPACITY = "🎟 <b>ظرفیت:</b> فقط {left} مچ دیگه (از {max})\n"
PRIZE_INTRO = "🎁 <b>جایزه‌ت</b> از طرف سازنده:"
BTN_ED_BANNER = "🖼 بنر"
BTN_ED_PRIZE = "🎁 جایزه"
ED_BANNER = "🖼 <b>بنر کوییز</b>\n\nیه عکس که بالای کارت کوییزت میاد (اختیاری).\n\nوضعیت: {state}"
ED_PRIZE = (
    "🎁 <b>جایزه‌ها</b> ({k} از حداکثر {max})\n\n"
    "هر کی کوییزتو قبول بشه، همهٔ اینا خودکار براش میره. می‌تونه "
    "<b>متن، لینک، عکس یا هر فایلی</b> باشه (ویس، ویدیو مسیج، فیلم، آهنگ، PDF…)؛ چند تا هم می‌شه.\n\n"
    "{items}"
)
PRIZE_ITEM = "<b>{i}.</b> {kind}{detail}"
ED_PRIZE_EMPTY = "<i>هنوز جایزه نذاشتی.</i>"
BTN_PRIZE_ADD = "➕ جایزهٔ جدید"
BTN_PRIZE_VIEW = "👀 {i}"
BTN_PRIZE_DEL = "🗑 {i}"
PRIZES_MAX = "حداکثر {max} تا جایزه می‌شه گذاشت."
ASSET_NONE = "نداره"
ASSET_STATE = {
    "photo": "🖼 عکس",
    "document": "📄 فایل",
    "video": "🎬 ویدیو",
    "audio": "🎵 آهنگ",
    "voice": "🎙 ویس",
    "video_note": "📹 ویدیو مسیج",
    "animation": "🎞 گیف",
    "text": "📝 متن/لینک",
}
BTN_ASSET_SET = "📤 بذار / عوضش کن"
BTN_ASSET_VIEW = "👀 ببینم"
BTN_ASSET_DEL = "🗑 پاکش کن"
ASK_BANNER = "🖼 عکس بنرو بفرست (به‌صورت عکس، نه فایل):"
CREATE_ASK_MESSAGE = (
    "💬 <b>یه پیام برای کارت کوییزت (اختیاری)</b>\n\n"
    "هر کی کوییزتو ببینه، <b>قبل از شروع</b> اینو می‌خونه؛ مثلاً دنبال چه‌جور آدمی هستی یا "
    "کوییزت دربارهٔ چیه 😉\n\n"
    "<i>حداکثر {max} حرف، بدون لینک و آیدی. نمی‌خوای؟ «بدون پیام» رو بزن.</i>"
)
BTN_NO_MESSAGE = "⏭ بدون پیام"
BTN_ED_MESSAGE = "💬 پیام کارت"
ED_MESSAGE = (
    "💬 <b>پیام کارت</b>\n\n"
    "قبل از شروع، روی کارت کوییز نشون داده می‌شه (اختیاری).\n\n"
    "الان: {current}\n\n"
    "<i>پیام جدیدو بفرست (حداکثر {max} حرف، بدون لینک و آیدی).</i>"
)
BTN_MESSAGE_REMOVE = "🗑 پاک کردن پیام"
ED_MESSAGE_NONE = "<i>نداره</i>"
CREATE_ASK_CONTACT = (
    "💘 <b>وقتی کسی قبول شد…</b>\n\n"
    "<b>آیدی تلگرامتو</b> ببینه تا بهت پیام بده؟\n"
    "<i>با «ناشناس»، آیدیت داده نمی‌شه و باید حداقل یه جایزه بذاری (متن، لینک، عکس یا هر فایلی). "
    "بعداً هم می‌شه عوضش کرد.</i>"
)
BTN_CONTACT_YES = "💘 آره، آیدیمو ببینه (پیش‌فرض)"
BTN_CONTACT_NO = "🕶 ناشناس (فقط جایزه)"
CREATE_ASK_PRIZE = (
    "🎁 <b>یه جایزهٔ اضافه؟ (اختیاری)</b>\n\n"
    "یه چیزی برای کسی که قبول می‌شه: <b>متن، لینک، عکس یا هر فایلی</b> "
    "(ویس، ویدیو مسیج، فیلم، آهنگ، PDF…)؛ چند تا هم می‌شه (حداکثر {max}).\n"
    "<i>نمی‌خوای؟ «بدون جایزه» رو بزن.</i>"
)
CREATE_ASK_PRIZE_REQUIRED = (
    "🎁 <b>جایزه</b>\n\n"
    "کوییزت ناشناسه، پس حداقل یه جایزه بذار: <b>متن، لینک، عکس یا هر فایلی</b> "
    "(ویس، ویدیو مسیج، فیلم، آهنگ، PDF…)؛ چند تا هم می‌شه (حداکثر {max})."
)
CREATE_PRIZES_SO_FAR = (
    "🎁 <b>جایزه‌ها تا الان</b> ({k} از حداکثر {max}):\n\n{items}\n\nبازم داری؟ بفرست، یا «ادامه» رو بزن."
)
CREATE_PRIZES_FULL = "🎁 <b>جایزه‌ها</b> ({k} از حداکثر {max}):\n\n{items}\n\nپر شد؛ «ادامه» رو بزن."
BTN_NO_PRIZE = "⏭ بدون جایزه"
BTN_CONTINUE = "➡️ ادامه"
BTN_PRIZE_UNDO = "🗑 پاک کردن جایزهٔ آخر"
BTN_BACK_STEP = "↩️ مرحلهٔ قبل"
CREATE_ASK_BUDGET = (
    "🎟 <b>ظرفیت</b>\n\n"
    "بعد از چند تا مچ، کوییز خودش خاموش بشه؟ مثلاً با ۵، بعد از ۵ مچ دیگه به کسی نشون داده نمی‌شه "
    "تا خودت دوباره روشنش کنی.\n\n"
    "یه دکمه بزن یا یه عدد بفرست:"
)
BTN_UNLIMITED = "♾ نامحدود (پیش‌فرض)"
CREATE_ASK_VISIBILITY = (
    "👁 <b>کی کوییزتو ببینه؟</b>\n\n"
    "🌍 <b>عمومی:</b> شانسی به بقیه هم پیشنهاد می‌شه، با لینکش هم باز می‌شه.\n"
    "🔗 <b>خصوصی:</b> هیچ‌وقت پیشنهاد نمی‌شه؛ فقط هر کی لینکشو داره (مثلاً رفقات یا کانالت).\n\n"
    "<i>بعداً هم می‌شه عوضش کرد.</i>"
)
BTN_VIS_PUBLIC = "🌍 عمومی (پیش‌فرض)"
BTN_VIS_PRIVATE = "🔗 خصوصی (فقط با لینک)"
VIS_PUBLIC = "🌍 عمومی"
VIS_PRIVATE = "🔗 خصوصی (فقط با لینک)"
BTN_ED_MAKE_PRIVATE = "🔗 خصوصیش کن"
BTN_ED_MAKE_PUBLIC = "🌍 عمومیش کن"
ED_VIS_PUBLIC = "🌍 عمومی شد: از این به بعد به بقیه هم پیشنهاد می‌شه."
ED_VIS_PRIVATE = "🔗 خصوصی شد: دیگه پیشنهاد نمی‌شه و فقط با لینکش باز می‌شه."
BTN_CAPACITY_N = "{n} مچ"
BUDGET_BAD = "یه عدد بین ۱ و {max} بفرست، یا «نامحدود» رو بزن."
ASK_PRIZE = (
    "🎁 جایزه رو بفرست: لینک، متن، یا هر فایلی (عکس، ویس، ویدیو مسیج، فیلم، آهنگ، فایل…).\n"
    "<i>برای فایل می‌تونی کپشن هم بنویسی.</i>"
)
BANNER_NEED_PHOTO = "بنر باید عکس باشه؛ یه عکس بفرست."
PRIZE_UNSUPPORTED = "اینو نمی‌شه جایزه گذاشت؛ لینک، متن یا یه فایل بفرست."
ASSET_SAVED = "✅ ذخیره شد."
ASSET_REMOVED = "🗑 پاک شد."
ARCHIVE_NOTE = "🗂 آرشیو {kind} • کوییز #{quiz} • سازنده {owner} (@{username})"
HIDDEN_CANT_RESUME = "این کوییزو مدیر مخفی کرده و نمی‌شه روشنش کرد."

# ---------- play ----------
PLAY_QUOTA_DONE = (
    "😴 بازی‌های امروزت ({limit} تا) تموم شد!\n"
    "⏱ {hours} ساعت و {minutes} دقیقهٔ دیگه دوباره پر می‌شه.\n\n"
    "🎁 رفقاتو دعوت کن تا سهمیه‌ت بیشتر بشه!"
)
PLAY_NONE = (
    "🫙 فعلاً کوییز تازه‌ای نیست.\n\n"
    "🔎 <b>فیلترهات:</b>\n"
    "• جنسیت سازنده: {pref}\n"
    "• استان سازنده: {provinces}\n\n"
    "{hint}"
)
PLAY_NONE_NARROW = "💡 فیلترهاتو بازتر کن تا کوییزای بیشتری ببینی 👇"
PLAY_NONE_WIDE = "⏳ یه کم دیگه سر بزن؛ کوییزای تازه همش اضافه می‌شن."
PLAY_CARD = (
    "🎲 <b>یه کوییز مرموز!</b>\n"
    "🏷 {title}\n"
    "{rewards}{capacity}\n"
    "👤 سازنده: {sex}\n"
    "📍 استان: {province}\n"
    "{message}"
    "❓ {n} سؤال • 🎯 قبولی با {k} جواب درست\n"
    "🎮 بازی‌ها: {attempts} • 💘 مچ‌ها: {passes}\n"
    "🔁 فرصتات: {mine} از {max} استفاده شده\n"
    "⚡️ بازی امروزت: {left} تا"
)
SEX_ICON = {"male": "👨 آقا", "female": "👩 خانم"}
BTN_START = "🚀 بزن بریم"
BTN_SKIP = "⏭ بعدی"
BTN_PREV = "⏮ قبلی"
NO_PREVIOUS = "قبلی‌ای نیست که برگردیم 🤷"
BTN_NEXT_QUIZ = "🎲 کوییز بعدی"
BTN_SAVE = "📌 نشونش کن"
BTN_UNSAVE = "🗑 از نشون‌کرده‌ها برش دار"
SAVED = "📌 نشونش کردی! هر وقت خواستی از «😎 من» ← «📌 نشون‌کرده‌ها» بازیش کن."
UNSAVED = "از نشون‌کرده‌ها برداشته شد."
BOOKMARK_LIMIT = "حداکثر {n} تا می‌تونی نشون کنی؛ اول چند تا رو بازی یا پاک کن."
BOOKMARKS_EMPTY = "📌 هیچی نشون نکردی.\nموقع بازی، «📌 نشونش کن» رو بزن."
BOOKMARKS_TITLE = "📌 <b>نشون‌کرده‌ها</b> ({n})"
BOOKMARK_ITEM = "{title} • {sex} • {n} سؤال • قبولی با {k}"
ATTEMPTS_NOTE = "\n\n⚠️ <i>هر کوییزو حداکثر {max} بار می‌تونی بازی کنی.</i>"
SKIP_LIMIT = "امروز «بعدی»هات تموم شد 😅"
QUESTION_N = "❓ <b>سؤال {i} از {n}</b>\n\n{q}"
PLAY_ASK_IDENTITY = (
    "👀 <b>قبل از شروع…</b>\n\n"
    "سازنده تو آمارش جوابای همه رو می‌بینه. <b>اسم و آیدیت</b> هم کنار جوابات نشونش داده بشه، "
    "یا ناشناس بمونی؟\n\n"
    "<i>اگه قبول بشی و کوییز ناشناس نباشه، آیدی‌ها در هر حال رد و بدل می‌شه؛ این فقط دربارهٔ آماره.</i>"
)
BTN_SHOW_ME = "👤 نشونم بده"
BTN_HIDE_ME = "🕶 ناشناس بمونم"
PLAY_QUESTION = "{bar}  {done} از {n} جواب داده شده\n\n❓ <b>سؤال {i} از {n}</b>\n\n{q}"
PLAY_CURRENT_ANSWER = "☑️ <b>جوابت:</b> {a}\n<i>برای عوض کردن، جواب جدید بفرست.</i>"
PLAY_CURRENT_CHOICE = "☑️ <b>انتخابت:</b> {a}"
PLAY_TYPE_ANSWER = "✍️ جوابتو بفرست:"
BTN_Q_PREV = "⬅️ سؤال قبلی"
BTN_Q_NEXT = "➡️ سؤال بعدی"
BTN_REVIEW = "📝 مرور جوابا"
PLAY_REVIEW = (
    "📝 <b>مرور جوابا</b> قبل از فرستادن\n\n{items}\n\n"
    "<i>برای عوض کردن هر جواب، شماره‌شو بزن. بعد از فرستادن دیگه عوض نمی‌شه.</i>"
)
PLAY_REVIEW_ITEM = "<b>{i}.</b> {q}\n      ☑️ {a}"
BTN_REVIEW_EDIT = "✏️ {i}"
BTN_SUBMIT = "💘 بفرست، ببینیم چی می‌شه"
PLAY_ON_REVIEW = "👆 برای فرستادن «💘 بفرست، ببینیم چی می‌شه» رو بزن، یا شمارهٔ سؤالی که می‌خوای عوض کنی."
CHECKING = "🥁 دارم جوابا رو چک می‌کنم…"
JUDGE_DOWN = "🤖 سیستم چک کردن الان در دسترس نیست.\nسهمیه‌ت کم نشد؛ چند دقیقهٔ دیگه «دوباره امتحان کن» رو بزن."
BTN_RETRY = "🔁 دوباره امتحان کن"
BUSY = "⏳ هنوز دارم بازی قبلیتو چک می‌کنم؛ یه لحظه صبر کن…"
RESULT_FAIL = (
    "💔 <b>این دفعه مچ نشدین!</b>\n\n✍️ از {n} سؤال، {c} تا رو درست زدی.\n🎯 برای قبولی {k} تا لازم بود."
)
RESULT_FAIL_LEFT = "\n🔁 هنوز {left} فرصت دیگه داری."
RESULT_FAIL_NONE = "\nفرصتات برای این کوییز تموم شد؛ برو سراغ بعدی! 💪"
BTN_RETRY_QUIZ = "🔁 یه بار دیگه"
RESULT_PASS = (
    "🎉 <b>مچ شدین!</b> 💘\n\n"
    "✍️ از {n} سؤال، {c} تا رو درست زدی.\n"
    "🎯 برای قبولی {k} تا لازم بود.\n"
    "\n🔓 اینم آیدیش:"
)
PASS_NEXT = "✨ آیدی بالاست؛ یه پیام بده، خجالت نکش! 😉 کوییز بعدی هم آماده‌ست:"
PASS_NEXT_ANON = "✨ کوییز بعدی آماده‌ست:"
PASS_NO_CONTACT = "🕶 این کوییز ناشناسه و آیدی سازنده داده نمی‌شه؛ ولی جایزه‌ت اینجاست 👇"
OWNER_NOTIFY_ANON = (
    "🔔 <b>یه نفر کوییز {quiz_id} تو رو قبول شد!</b> ({c} از {n})\n"
    "<i>کوییزت ناشناسه؛ پس آیدی‌ها رد و بدل نشد و فقط جایزه براش رفت.</i>"
)
OWNER_FULL = (
    "🎟 <b>کوییز «{title}» به {max} مچ رسید و خاموش شد!</b>\n"
    "دیگه به کسی نشون داده نمی‌شه؛ هر وقت خواستی از «🧩 کوییزهام» دوباره روشنش کن "
    "(با ظرفیت تازه یا نامحدود)."
)
OWNER_NOTIFY = "🔔 <b>یه نفر کوییز {quiz_id} تو رو قبول شد و مچ شدین!</b> 💘 ({c} از {n})\n\n"
QUIZ_GONE = "این کوییز دیگه نیست 🫥"

# ---------- history ----------
HISTORY_EMPTY = "🕹 هنوز هیچ کوییزی بازی نکردی؛ «🎲 بازی کن» رو بزن!"
HISTORY_TITLE = "🕹 <b>کوییزهایی که بازی کردی</b>"
HISTORY_LINE = "{status} {title} {sex}\n      بهترین نتیجه: {best} از {n} • بازی: {tries} از {max}"
HISTORY_STATUS = {"passed": "💘", "revoked": "🚫", "failed": "💔", "retry": "🔁"}
HISTORY_HINT = "\n🔁 یعنی هنوز فرصت داری؛ دکمهٔ همون کوییزو بزن."
HISTORY_BTN = "🔁 کوییز {id}"

# ---------- share links ----------
BTN_SHARE = "🔗 لینکش"
BTN_SHARE_SEND = "📤 بفرست برای بقیه"
SHARE_TEXT = (
    "🔗 <b>لینک کوییز {id}</b>\n\n"
    "پیام بعدی رو برای رفقات فوروارد کن یا بذارش تو کانال و گروه؛ هر کی بزنه، مستقیم میاد سراغ همین کوییز 👇"
)
SHARE_POST = "💘 کوییزمو تو سین‌گیم بازی کن؛ اگه قبول شی، مچ می‌شیم 😉\n\n👈 {link}"
SHARE_INVITE = "💘 کوییزمو تو سین‌گیم بازی کن؛ اگه قبول شی، مچ می‌شیم 😉"
SHARED_OWN = "😄 این که کوییز خودته! لینکشو برای بقیه بفرست."
SHARED_NOT_FOUND = "🫥 این لینک خرابه یا کوییزش پاک شده."
SHARED_REASONS = {
    "inactive": "⏸ این کوییز فعلاً خاموشه؛ بعداً سر بزن.",
    "unavailable": "🫥 این کوییز در دسترس نیست.",
    "revoked": "🚫 دسترسیت به این کوییز گرفته شده.",
    "no_attempts": "🔁 همهٔ فرصتات ({max} بار) برای این کوییز تموم شده.",
    "full": "🎟 ظرفیت این کوییز همین الان پر شد و خاموش شد.",
}
PASTED_INVITE_LINK = "🎁 این لینک دعوته؛ برای رفقات بفرستش، نه برای خود ربات! 😄"

# ---------- contact card ----------
CONTACT_CARD = "{sex}{name}\n👤 آیدی: {contact}"
CONTACT_NAME = " • {name}"
NO_USERNAME_CONTACT = '<a href="tg://user?id={id}">{name}</a> <i>(بدون یوزرنیم)</i>'

# ---------- peer actions ----------
BTN_MESSAGE = "💬 پیام بده"
BTN_BLOCK = "🚫 بلاک"
BTN_REPORT = "⚠️ گزارش"
REPORT_REASONS = {
    "spam": "📢 تبلیغ و اسپم",
    "abuse": "🤬 بی‌ادبی و آزار",
    "fake": "🎭 فیک",
    "other": "❓ یه چیز دیگه",
}
ASK_REPORT_REASON = "چی شده؟ دلیلشو انتخاب کن:"
REPORTED = "✅ گزارشت ثبت شد؛ مرسی!"
ALREADY_REPORTED = "قبلاً گزارشش کردی."
BLOCKED = "🚫 بلاک شد؛ دیگه کوییزای همو نمی‌بینین."
NOT_ALLOWED = "اجازهٔ این کارو نداری 🙅"

# ---------- unlocks ----------
UNLOCKS_EMPTY = "هنوز با کسی مچ نشدی! 🎲 بازی کن یا ✨ کوییز بساز 😉"
UNLOCKS_BY_ME = "💘 <b>کسایی که کوییزشونو قبول شدی:</b>"
UNLOCKS_ME = "😍 <b>کسایی که کوییزتو قبول شدن:</b>"
UNLOCK_LINE = "{n}. {sex}: {contact}"
UNLOCKS_HINT = "\n🗑 برای برداشتن کسی از این لیست، شماره‌شو بزن."
BTN_UNLOCK_REMOVE = "🗑 حذف {n}"
UNLOCK_REMOVED = "🗑 از مچ‌هات برداشته شد."

# ---------- profile ----------
PROFILE = (
    "😎 <b>پروفایلت</b>\n\n"
    "• اسم: {name}\n"
    "• جنسیت: {sex}\n"
    "• استان: {province}\n"
    "• کوییزای کی رو ببینی: {pref}\n"
    "• از کدوم استان‌ها: {see_provinces}\n"
    "• بازی امروز: {left} از {limit} ⚡️\n"
    "• رفقایی که دعوت کردی: {refs} 👥"
)
PREF_LABEL = {"male": "👨 فقط آقایون", "female": "👩 فقط خانوما", "both": "👫 هر دو"}
ASK_PREF = "👀 کوییزای کیا بهت پیشنهاد بشه؟"
BTN_PREF_MALE = "👨 فقط آقایون"
BTN_PREF_FEMALE = "👩 فقط خانوما"
BTN_PREF_BOTH = "👫 هر دو"
BTN_EDIT_PREF = "👀 فیلتر جنسیت"
BTN_EDIT_SEX = "⚧ تغییر جنسیت"
ASK_SEX_EDIT = "⚧ جنسیتتو انتخاب کن:"
SEX_UPDATED = "✅ جنسیت عوض شد."
BTN_EDIT_PROVINCE = "📍 تغییر استان"
BTN_EDIT_SEE_PROVINCES = "🗺 فیلتر استان"
ASK_PROVINCE_EDIT = "📍 کدوم استانی؟"
ASK_SEE_PROVINCES = (
    "🗺 کوییزای کدوم استان‌ها بهت پیشنهاد بشه؟\n"
    "روی هر استان بزن تا انتخاب یا لغو بشه؛ اگه هیچی انتخاب نکنی، همه پیشنهاد می‌شن.\n\n"
    "<b>انتخاب فعلی:</b> {current}"
)
ALL_PROVINCES = "🌍 همهٔ استان‌ها"
BTN_ALL_PROVINCES = "🌍 همهٔ استان‌ها"
BTN_DONE = "✅ اوکی"
NO_PROVINCE = "تعیین نشده"
PROVINCE_UPDATED = "✅ استان عوض شد."
BTN_EDIT_NAME = "🪪 اسم"
ASK_NAME_EDIT = "🪪 اسمی که مچ‌هات ببینن رو بفرست:\n<i>(حداکثر {max} حرف)</i>"
NAME_UPDATED = "✅ اسم عوض شد."
NO_NAME = "تعیین نشده"
COMPLETE_PROFILE_NAME = (
    "✨ <b>تکمیل پروفایل</b>\n\n"
    "🪪 با چه اسمی صدات کنن؟ فقط بعد از مچ شدن کنار آیدیت نشون داده می‌شه.\n"
    "<i>(اختیاری؛ حداکثر {max} حرف. اسمتو بفرست یا رد شو)</i>"
)
COMPLETE_PROFILE_ASK = (
    "✨ <b>تکمیل پروفایل</b>\n\n"
    "📍 استانتو انتخاب کن تا رو کارت کوییزت بیاد و هم‌استانیا پیدات کنن 😉\n"
    "اختیاریه؛ هر وقت خواستی برگرد."
)
COMPLETE_PROFILE_DONE = "🎉 پروفایلت کامل شد. دمت گرم!"
SEE_PROVINCES_UPDATED = "✅ فیلتر استان ذخیره شد."
BTN_DELETE_ACCOUNT = "🗑 پاک کردن حساب"
PREF_UPDATED = "✅ فیلتر عوض شد."
CONFIRM_DELETE_ACCOUNT = (
    "⚠️ <b>پاک کردن حساب</b>\n\nکوییزها، جوابا و مچ‌هات پاک می‌شن و از اول شروع می‌کنی. مطمئنی؟"
)
BTN_DELETE_YES = "🗑 آره، پاکش کن"
ACCOUNT_DELETED = "👋 حسابت پاک شد. هر وقت دلت خواست، با /start از اول شروع کن."

# ---------- invite ----------
INVITE = (
    "🎁 <b>رفقاتو بیار!</b>\n\n"
    "هر رفیقی که با لینک تو بیاد و ثبت‌نامشو تموم کنه:\n"
    "یه بازی به سهمیهٔ روزانه‌ت <b>برای همیشه</b> اضافه می‌شه (تا سقف {cap}).\n\n"
    "👥 دعوت‌های موفقت تا الان: {refs}\n\n"
    "«📨 پیام دعوت رو بده» رو بزن و پیامشو برای رفقات بفرست 👇"
)
INVITE_POST = "💘 بیا سین‌گیم؛ با بازی کردن کوییزِ همدیگه مچ می‌شیم!\n\n👈 {link}"
REFERRAL_CREDITED = "🎁 یکی از رفقات با لینکت اومد! یه بازی به سهمیهٔ روزانه‌ت اضافه شد."

# ---------- inline mode (@bot in any chat) ----------
INLINE_QUIZ_TITLE = "💘 {title} • {n} سؤال"
INLINE_QUIZ_DESC = "قبولی با {k} جواب درست؛ بفرست ببین کی باهات مچ می‌شه"
INLINE_QUIZ_MSG = (
    "💘 <b>کوییزمو بازی کن!</b>\n"
    "🏷 {title}\n\n"
    "{message}"
    "❓ {n} سؤال • 🎯 قبولی با {k} جواب درست\n"
    "اگه قبول شی، مچ می‌شیم 😉\n\n"
    "👈 {link}"
)
INLINE_INVITE_TITLE = "🎁 دعوت به سین‌گیم"
INLINE_INVITE_DESC = "با بازی کردن کوییزِ همدیگه مچ بشین؛ نه با عکس، با ذهن"
BTN_INLINE_SOLVE = "💘 بازیش کن"
BTN_INLINE_JOIN = "🚀 بیا سین‌گیم"
INLINE_NO_QUIZ = "✨ اول یه کوییز بساز"
INLINE_JOIN = "🚀 ورود به سین‌گیم"
BTN_SEND_IN_CHATS = "📤 بفرست تو چت‌ها"

# ---------- ops alerts ----------
ALERT_AUTOHIDE = "🚩 کاربر {id} به {n} گزارش رسید و کوییزاش خودکار مخفی شد."


# ---------------------------------------------------------------- RTL guard (keep last)
_RLM = "‏"


def _first_strong_is_latin(line: str) -> bool:
    import re

    plain = re.sub(r"<[^>]+>|\{[^}]*\}", "", line)  # ignore HTML tags and {placeholders}
    for ch in plain:
        if ch == _RLM or "؀" <= ch <= "ۿ" or "ﭐ" <= ch <= "﻿":
            return False
        if ch.isascii() and ch.isalpha():
            return True
    return False


def _rtl(text: str) -> str:
    return "\n".join(_RLM + ln if _first_strong_is_latin(ln) else ln for ln in text.split("\n"))


def _apply_rtl_guard() -> None:
    g = globals()
    for name, value in list(g.items()):
        if not name.isupper() or name.startswith("BTN_"):
            continue  # button labels must stay byte-identical (they are matched as text)
        if isinstance(value, str):
            g[name] = _rtl(value)
        elif isinstance(value, dict):
            g[name] = {k: _rtl(v) if isinstance(v, str) else v for k, v in value.items()}


_apply_rtl_guard()
