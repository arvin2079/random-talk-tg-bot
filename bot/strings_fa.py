"""All user-facing Persian text (HTML parse mode) — SinGim («سین جیم») edition.

Voice: playful, warm and a little flirty — like a friend who loves setting people up. Casual spoken
Persian (محاوره), short lines, the user is «تو». A pass = «مچ شدن»; the people you matched with = «مچ‌ها».
- Persian digits only (format numbers with views.fa); half-spaces (ZWNJ) where Persian needs them.
- Never start a line with Latin text or a bare number, so Telegram lays the message out right-to-left.
- User-provided text must be HTML-escaped before it is put into these templates.
"""

# ---------- main menu (reply keyboard) ----------
BTN_PLAY = "🎲 بازی کن"
BTN_CREATE = "✨ سین‌جیم بساز"
BTN_MINE = "🧩 سین‌جیم‌هام"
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
    "😎 <b>{name}</b>، خوش اومدی!\n\n"
    "⚡️ بازی امروز: {left} از {limit}\n"
    "🧩 سین‌جیم‌هات: {quizzes}\n"
    "💘 مچ‌هات: {conns}\n\n"
    "خب، امروز دلت چی می‌خواد؟ 👇"
)
HUB_DEFAULT_NAME = "پنل من"
BTN_HUB_PROFILE = "⚙️ پروفایل و فیلترها"
BTN_INVITE_SEND = "📨 پیام دعوت رو بده"
BTN_GO_PLAY = "🎲 بازی کن"
BTN_GO_CREATE = "✨ سین‌جیم بساز"

# ---------- leaving a flow ----------
LEAVE_PLAY = "🥺 داری وسط بازی ولش می‌کنی؟ جوابات هنوز ثبت نشده!\nمی‌مونی یا می‌ری؟"
LEAVE_CREATE = "🥺 سین‌جیمت نصفه‌ست و سؤالت هنوز ذخیره نشده!\nمی‌مونی یا می‌ری؟"
BTN_STAY = "▶️ می‌مونم"
BTN_LEAVE = "🚪 فعلاً می‌رم"
PLAY_CANCELLED = "👋 باشه، بازی نصفه موند. نگران نباش، فرصتت سر جاشه 😉"
CREATE_CANCELLED = "👋 باشه، ساختن سین‌جیم بمونه برای بعد."
BTN_COMPLETE_PROFILE = "✨ پروفایلمو کامل کن"

# ---------- generic ----------
GENERIC_ERROR = "😵‍💫 اوه، یه چیزی قاطی کرد! یه لحظه دیگه دوباره امتحان کن."
SLOW_DOWN = "🐢 یه کم آروم‌تر!"
CANCELLED = "👌 باشه، کنسل شد."
NOT_FOUND = "🫥 اینو پیدا نکردم، شاید دیگه نیست."
BANNED = "⛔️ حسابت بسته شده."
MAIN_MENU = "🏠 برگشتیم خونه 👇"
BTN_CANCEL = "❌ بی‌خیال"
BTN_BACK = "🔙 برگرد"
BTN_CONFIRM = "✅ اوکی"
UNKNOWN_INPUT = "🤔 نگرفتم چی گفتی! از دکمه‌های پایین استفاده کن 👇"
HELP = (
    "💘 <b>سین جیم چطوریه؟</b>\n\n"
    "اینجا آشنایی با عکس شروع نمی‌شه؛ با ذهن شروع می‌شه 😏\n\n"
    "✨ یه سین‌جیم از خودت بساز: چند تا سؤال که فقط آدمِ هم‌موجت جوابشو می‌دونه.\n"
    "🎯 بگو چند تا جواب درست کافیه تا قبول بشن.\n"
    "🎲 بقیه سین‌جیمتو بازی می‌کنن، تو هم مال اونا رو.\n"
    "💘 هر کی قبول شه، مچ می‌شین: آیدی همو می‌گیرین و بقیه‌ش با خودتون! اگه جایزه گذاشته باشی، اونم بهش می‌رسه.\n"
    "🕶 خجالتی هستی؟ سین‌جیمتو ناشناس بذار؛ فقط جایزه‌ت به دستشون می‌رسه.\n"
    "🔗 لینک سین‌جیمتو برای هر کی دوست داری بفرست 😉\n\n"
    "🧭 <b>منو</b>\n"
    "• 🎲 بازی کن: سین‌جیمای شانسی؛ با «⏮ قبلی» و «⏭ بعدی» بچرخ.\n"
    "• ✨ سین‌جیم بساز: سؤالا و جواباتو بنویس.\n"
    "• 😎 من: سین‌جیم‌هات، مچ‌هات، نشون‌کرده‌ها، بازی‌هات، پروفایل و دعوت رفقا.\n\n"
    "⚙️ <b>دستورها</b>\n"
    "• منوی اصلی: /start\n"
    "• بی‌خیال کار فعلی: /cancel\n"
    "• پاک کردن حساب: /delete"
)

# ---------- force join ----------
JOIN_REQUIRED = "🔐 یه قدم تا شروع مونده! عضو اینا شو، بعد «عضو شدم» رو بزن 😉"
BTN_JOINED = "✅ عضو شدم"
JOIN_STILL_MISSING = "😏 ای کلک، هنوز عضو همه نشدی!"
JOIN_OK = "✅ آفرین! بزن بریم 💃"

# ---------- onboarding (2 short steps) ----------
WELCOME = (
    "سلااام! 👋 به <b>سین جیم</b> خوش اومدی 💘\n\n"
    "اینجا آدما با جواب دادن به سین‌جیمِ همدیگه به هم وصل می‌شن؛ نه با عکس، با سلیقه و ذهن 😏\n"
    "سه قدم کوچولو مونده (دوتاش اختیاریه):"
)
ASK_SEX = "1️⃣ اول بگو ببینم، آقایی یا خانم؟ 😊\n<i>(بعداً از پروفایل هم می‌شه عوضش کرد)</i>"
BTN_MALE = "👨 آقا"
BTN_FEMALE = "👩 خانم"
ASK_PROVINCE = "2️⃣ کجایی هستی؟ 📍 شاید مچت همین نزدیکی باشه!\n<i>(اختیاری؛ می‌تونی رد شی)</i>"
BTN_SKIP_STEP = "⏭ رد شو"
BTN_USE_TG_NAME = "👤 همون اسم تلگرامم: {name}"
ASK_NAME = (
    "3️⃣ با چه اسمی صدات کنن؟ ✍️\n"
    "این اسم فقط وقتی با کسی مچ بشی، کنار آیدیت بهش نشون داده می‌شه.\n"
    "<i>(اختیاری؛ حداکثر {max} حرف. اسمتو بفرست یا رد شو)</i>\n\n"
    "<i>با ادامه دادن قبول می‌کنی که: هر کی سین‌جیمِ غیرناشناس تو رو قبول بشه، آیدی تلگرامتو می‌بینه "
    "و تو هم آیدی اونو. هر وقت خواستی با /delete حسابتو پاک کن.</i>"
)
NO_USERNAME_WARN = (
    "⚠️ تو تلگرام <b>یوزرنیم</b> نداری! حیفه، ممکنه مچ‌هات نتونن بهت پیام بدن 🥲\n"
    "از تنظیمات تلگرام یه یوزرنیم بساز تا کسی از دستت نپره."
)
ONBOARD_DONE = "🎉 تمومه، آماده‌ای! یه سین‌جیم از خودت بساز یا برو ببین کی با تو جوره 😉"
ONBOARD_FIRST = "اول ثبت‌نامتو تموم کن 👇"

TEXT_ERRORS = {
    "empty": "خالیه که! دوباره بفرست.",
    "too_short": "یه کم کوتاهه؛ حداقل {min} حرف بنویس.",
    "too_long": "زیادی بلنده؛ حداکثر {max} حرف.",
    "has_link": "لینک و آیدی ممنوعه 🙅 بذار بقیه‌ش بمونه برای بعد از مچ!",
}
SEND_TEXT_ONLY = "فقط متن بفرست لطفاً 🙏"

# ---------- create quiz ----------
CREATE_LIMIT = "الان {n} تا سین‌جیم داری که سقفشه؛ اول یکی رو پاک کن."
CREATE_GUIDE = (
    "💡 <b>چطوری یه سین‌جیم جذاب بسازی؟</b>\n\n"
    "🤖 جوابای تشریحی رو <b>هوش مصنوعی</b> با جواب تو مقایسه می‌کنه؛ غلط تایپی و فینگلیش اوکیه، "
    "ولی جواب متفاوت نه.\n\n"
    "✅ چیزی بپرس که فقط آدمِ هم‌موجت بلده.\n"
    "✅ جوابو کامل بنویس؛ اگه چند جواب درسته، همه رو بنویس.\n"
    "❌ سؤال مبهم («چی دوست دارم؟») یا بله/خیر نپرس.\n"
    "🔒 آدرس و شماره و این‌جور چیزا رو نگه دار برای بعد 😉\n\n"
    "😍 <b>چند تا ایده:</b>\n\n"
    "👍 قرار اول ایده‌آلم کجاست؟\n"
    "      جواب: یه کافهٔ دنج، یا قدم زدن زیر بارون\n\n"
    "👍 کدوم فصلو از همه بیشتر دوست دارم؟\n"
    "      جواب: پاییز\n\n"
    "👍 آهنگی که همیشه باهاش حال می‌کنم از کیه؟\n"
    "      جواب: شادمهر (یا هر آهنگی از شادمهر)\n\n"
    "👎 چی خوشحالم می‌کنه؟ ← زیادی مبهمه\n"
    "👎 چای دوست دارم؟ ← بله/خیره، با شانس درست می‌شه\n\n"
    "🔘 <b>چندگزینه‌ای هم می‌شه:</b> موقع جواب «🔘 چندگزینه‌ای» رو بزن، گزینه‌ها رو یکی‌یکی بفرست "
    "و درسته رو انتخاب کن. گزینه‌های غلط رو هم وسوسه‌انگیز بنویس 😏"
)
CREATE_ASK_TITLE = (
    "🏷 <b>سین‌جیم جدید!</b>\n\n"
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
CREATE_ASK_K = "🎯 چند تا جواب درست (از {n}) کافیه تا باهات مچ بشه؟"
CREATE_DRAFT_KEPT = (
    "📝 سین‌جیمت به‌صورت <b>پیش‌نویس</b> ذخیره شد؛ هر وقت خواستی از «😎 من» ← «🧩 سین‌جیم‌هام» ادامه بده."
)
CREATE_DONE = "🚀 <b>سین‌جیمت منتشر شد!</b> هر کی قبول شه و مچ شین، خبرت می‌کنم 💘 لینکشو بگیر و پخشش کن 👇"
PICKED = "☑️ انتخابت: {choice}"
CHOICE_LINE = "<b>{n}.</b> {c}"
CHOICES_HINT = "👇 با دکمه‌ها انتخاب کن:"
ALREADY_CONNECTED_NOTE = (
    "💘 <b>تو و سازندهٔ این سین‌جیم قبلاً مچ شدین</b> (تو «😎 من» ← «💘 مچ‌هام» هست).\n"
    "دلت براش تنگ شده؟ 😄 اگه بازم می‌خوای بازیش کنی، «🚀 بزن بریم» رو بزن."
)
PICK_A_CHOICE = "👆 یکی از گزینه‌های بالا رو انتخاب کن."
PREVIEW_CHOICE = "✅ <b>{c}</b>"

# ---------- my quizzes / quiz editor ----------
MINE_EMPTY = "هنوز سین‌جیمی نساختی! یکی بساز و ببین کی باهات جوره 😉"
MINE_TITLE = "🧩 <b>سین‌جیم‌هام</b>\n<i>یکی رو انتخاب کن تا ببینی، ویرایش کنی یا پخشش کنی.</i>"
MINE_ITEM = "{title} • {n} سؤال • {status}"
UNTITLED = "سین‌جیم {id}"
STATUS = {
    "draft": "📝 پیش‌نویس",
    "active": "🟢 روشن",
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
BTN_ED_INSIGHTS = "📊 کیا بازی کردن؟"
ED_CONTACT_TURNED_ON = "✅ از این به بعد مچ‌هات آیدیتو می‌بینن 😉"
ED_CONTACT_TURNED_OFF = "🕶 ناشناس شد: آیدیت به کسی داده نمی‌شه، فقط جایزه."
NEED_PRIZE_FOR_HIDDEN = "برای ناشناس شدن، اول یه جایزه بذار؛ وگرنه کسی که قبول می‌شه دست خالی می‌مونه 🥲"
CANT_REMOVE_LAST_REWARD = "سین‌جیم ناشناسه و این تنها جایزه‌شه؛ اول یه جایزهٔ دیگه بذار یا آیدیتو نشون بده."
NEED_REWARD = "سین‌جیم باید حداقل یه جایزه داشته باشه: آیدی تو یا یه جایزهٔ دیگه."
ED_CAPACITY = (
    "🎟 <b>ظرفیت</b>\n\n"
    "بعد از چند تا مچ، سین‌جیم خودش خاموش بشه؟ وقتی خاموش شد، دیگه به کسی نشون داده نمی‌شه تا "
    "خودت دوباره روشنش کنی.\n\n"
    "الان: {capacity}\n\n"
    "یه دکمه بزن یا یه عدد بفرست:"
)
ED_RESUME_ASK = (
    "▶️ <b>دوباره روشنش کنیم؟</b>\n\n"
    "این دور بعد از چند تا مچ دوباره خاموش بشه؟ شمارش از صفر شروع می‌شه.\n\n"
    "یه دکمه بزن یا یه عدد بفرست:"
)
ED_RESUMED = "▶️ سین‌جیمت دوباره روشن شد؛ بریم ببینیم کی میاد 😏"
ED_LIMIT_REACHED_NOW = "این ظرفیت از مچ‌های همین دور کمتره؛ سین‌جیم خاموش شد."
INSIGHTS = (
    "📊 <b>کیا سراغ «{title}» اومدن؟</b>\n\n"
    "👥 آدما: {takers} • 🎮 بازی‌ها: {attempts} • 💘 مچ‌ها: {passes} ({rate}٪)\n"
    "🎟 این دور: {round}\n\n"
    "<b>درصد جواب درست هر سؤال:</b>\n{per_question}\n\n"
    "<b>بازی‌ها</b> (جدیدترین اول؛ برای دیدن جواباشون شماره‌شو بزن):\n{rows}"
)
INSIGHTS_Q_LINE = "<b>{i}.</b> {q} — {rate}٪"
INSIGHTS_ROW = "<b>{n}.</b> {who} • {score} {mark} • {when}"
INSIGHTS_ANON = "🕶 ناشناس"
INSIGHTS_DELETED = "حساب پاک‌شده"
INSIGHTS_EMPTY = "<i>هنوز کسی بازیش نکرده؛ لینکشو پخش کن 😉</i>"
INSIGHTS_NONE = "—"
INSIGHT_ATTEMPT = "📝 <b>بازی {n}</b> • {who}\n{score} {mark} • {when}\n\n{answers}"
INSIGHT_ANSWER = "<b>{i}.</b> {q}\n{mark} <i>{a}</i>"
INSIGHT_NO_ANSWER = "—"
BTN_INSIGHTS_MORE = "⬅️ قدیمی‌ترا"
BTN_INSIGHTS_NEWER = "➡️ جدیدترا"
BTN_BACK_INSIGHTS = "🔙 آمار"
INSIGHTS_ANON_N = "🕶 ناشناس {n}"
INSIGHT_PASS = "💘"
INSIGHT_FAIL = "💔"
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
BTN_BACK_QUIZ = "🔙 برگرد به سین‌جیم"
BTN_BACK_QUESTION = "🔙 برگرد به سؤال"
BTN_BACK_MINE = "🔙 سین‌جیم‌هام"
BTN_PUBLISH = "🚀 منتشرش کن"
BTN_PAUSE = "⏸ خاموشش کن"
BTN_RESUME = "▶️ روشنش کن"
BTN_DELETE = "🗑 پاک کردن سین‌جیم"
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
ED_LAST_QUESTION = "سین‌جیم روشن حداقل یه سؤال لازم داره؛ اول خاموشش کن."
ED_MAX_QUESTIONS = "به سقف {max} سؤال رسیدی."
ED_NEED_QUESTION = "اول حداقل یه سؤال اضافه کن."
CONFIRM_DELETE_QUESTION = "⚠️ سؤال {i} پاک بشه؟\n\n<i>{q}</i>"
CONFIRM_DELETE_QUIZ = "🥺 مطمئنی؟ این سین‌جیم برای همیشه پاک می‌شه."
QUIZ_DELETED = "🗑 پاک شد."
ANSWER_UPDATED = "✅ جواب عوض شد."
# ---------- banner and prize ----------
CARD_MESSAGE = "💌 <b>یه چیزی از طرف سازنده:</b>\n<i>{text}</i>\n\n"
INLINE_MESSAGE = "💌 {text}\n\n"
CARD_REWARDS = "🎁 <b>اگه قبول شی:</b> {items}\n"
REWARD_CONTACT = "آیدی تلگرامش مال تو 😉"
REWARD_PRIZE = "جایزه: {kinds}"
REWARD_KIND_SEP = "، "
PRIZE_KIND_LINK = "🔗 لینک"
PRIZE_KIND_TEXT = "📝 متن"
REWARD_ANON = "🕶 <b>ناشناسه</b> (آیدیش رو نمی‌گیری، ولی جایزه داره)"
REWARD_JOIN = " + "
CARD_CAPACITY = "🎟 <b>عجله کن:</b> فقط {left} مچ دیگه جا داره (از {max})\n"
PRIZE_INTRO = "🎁 <b>اینم جایزه‌ت</b> از طرف سازنده:"
BTN_ED_BANNER = "🖼 بنر"
BTN_ED_PRIZE = "🎁 جایزه"
ED_BANNER = (
    "🖼 <b>بنر سین‌جیم</b>\n\nیه عکس که بالای کارت سین‌جیمت میاد و چشمارو می‌گیره (اختیاری).\n\nوضعیت: {state}"
)
ED_PRIZE = (
    "🎁 <b>جایزه‌ها</b> ({k} از حداکثر {max})\n\n"
    "هر کی سین‌جیمتو قبول بشه، همهٔ اینا خودکار براش میره. می‌تونه "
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
    "💌 <b>یه پیام برای کارت سین‌جیمت؟ (اختیاری)</b>\n\n"
    "هر کی سین‌جیمتو ببینه، <b>قبل از شروع</b> اینو می‌خونه. بگو دنبال چه‌جور آدمی هستی، "
    "یا یه جملهٔ جذاب که کنجکاوشون کنه 😏\n\n"
    "<i>حداکثر {max} حرف، بدون لینک و آیدی. نمی‌خوای؟ «بدون پیام» رو بزن.</i>"
)
BTN_NO_MESSAGE = "⏭ بدون پیام"
BTN_ED_MESSAGE = "💌 پیام کارت"
ED_MESSAGE = (
    "💌 <b>پیام کارت</b>\n\n"
    "قبل از شروع، روی کارت سین‌جیم نشون داده می‌شه (اختیاری).\n\n"
    "الان: {current}\n\n"
    "<i>پیام جدیدو بفرست (حداکثر {max} حرف، بدون لینک و آیدی).</i>"
)
BTN_MESSAGE_REMOVE = "🗑 پاک کردن پیام"
ED_MESSAGE_NONE = "<i>نداره</i>"
CREATE_ASK_CONTACT = (
    "💘 <b>وقتی یکی قبول شد…</b>\n\n"
    "<b>آیدی تلگرامتو</b> ببینه تا بهت پیام بده؟\n"
    "<i>با «ناشناس»، آیدیت داده نمی‌شه و باید حداقل یه جایزه بذاری (متن، لینک، عکس یا هر فایلی). "
    "بعداً هم می‌شه عوضش کرد.</i>"
)
BTN_CONTACT_YES = "💘 آره، آیدیمو ببینه (پیش‌فرض)"
BTN_CONTACT_NO = "🕶 ناشناس (فقط جایزه)"
CREATE_ASK_PRIZE = (
    "🎁 <b>یه سورپرایز هم براش بذاری؟ (اختیاری)</b>\n\n"
    "یه چیزی برای کسی که قبول می‌شه: یه ویس، یه آهنگ، یه عکس، یه متن… <b>هر چی دلت خواست</b> "
    "(ویس، ویدیو مسیج، فیلم، آهنگ، PDF، لینک)؛ چند تا هم می‌شه (حداکثر {max}).\n"
    "<i>نمی‌خوای؟ «بدون جایزه» رو بزن.</i>"
)
CREATE_ASK_PRIZE_REQUIRED = (
    "🎁 <b>جایزه</b>\n\n"
    "سین‌جیمت ناشناسه، پس حداقل یه سورپرایز بذار: <b>متن، لینک، عکس یا هر فایلی</b> "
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
    "چند نفر بتونن باهات مچ بشن؟ مثلاً با ۵، بعد از ۵ مچ سین‌جیم خودش خاموش می‌شه "
    "تا خودت دوباره روشنش کنی 😌\n\n"
    "یه دکمه بزن یا یه عدد بفرست:"
)
BTN_UNLIMITED = "♾ نامحدود (پیش‌فرض)"
CREATE_ASK_VISIBILITY = (
    "👁 <b>کی سین‌جیمتو ببینه؟</b>\n\n"
    "🌍 <b>عمومی:</b> شانسی به بقیه هم پیشنهاد می‌شه، با لینکش هم باز می‌شه.\n"
    "🔗 <b>خصوصی:</b> هیچ‌وقت پیشنهاد نمی‌شه؛ فقط هر کی لینکشو بهش بدی (مثلاً یه نفر خاص 😉).\n\n"
    "<i>بعداً هم می‌شه عوضش کرد.</i>"
)
BTN_VIS_PUBLIC = "🌍 عمومی (پیش‌فرض)"
BTN_VIS_PRIVATE = "🔗 خصوصی (فقط با لینک)"
VIS_PUBLIC = "🌍 عمومی"
VIS_PRIVATE = "🔗 خصوصی (فقط با لینک)"
BTN_ED_MAKE_PRIVATE = "🔗 خصوصیش کن"
BTN_ED_MAKE_PUBLIC = "🌍 عمومیش کن"
ED_VIS_PUBLIC = "🌍 عمومی شد: از این به بعد به بقیه هم پیشنهاد می‌شه."
ED_VIS_PRIVATE = "🔗 خصوصی شد: فقط کسایی که لینکشو دارن می‌بیننش."
BTN_CAPACITY_N = "{n} مچ"
BUDGET_BAD = "یه عدد بین ۱ و {max} بفرست، یا «نامحدود» رو بزن."
ASK_PRIZE = (
    "🎁 سورپرایزتو بفرست: لینک، متن، یا هر فایلی (عکس، ویس، ویدیو مسیج، فیلم، آهنگ، فایل…).\n"
    "<i>برای فایل می‌تونی کپشن هم بنویسی.</i>"
)
BANNER_NEED_PHOTO = "بنر باید عکس باشه؛ یه عکس بفرست."
PRIZE_UNSUPPORTED = "اینو نمی‌شه جایزه گذاشت؛ لینک، متن یا یه فایل بفرست."
ASSET_SAVED = "✅ ذخیره شد."
ASSET_REMOVED = "🗑 پاک شد."
ARCHIVE_NOTE = "🗂 آرشیو {kind} • سین‌جیم #{quiz} • سازنده {owner} (@{username})"
HIDDEN_CANT_RESUME = "این سین‌جیمو مدیر مخفی کرده و نمی‌شه روشنش کرد."

# ---------- play ----------
PLAY_QUOTA_DONE = (
    "😴 بازی‌های امروزت ({limit} تا) تموم شد!\n"
    "⏱ {hours} ساعت و {minutes} دقیقهٔ دیگه دوباره پر می‌شه.\n\n"
    "🎁 رفقاتو دعوت کن تا سهمیه‌ت بیشتر بشه!"
)
PLAY_NONE = (
    "🫙 فعلاً سین‌جیم تازه‌ای برات نیست.\n\n"
    "🔎 <b>فیلترهات:</b>\n"
    "• جنسیت سازنده: {pref}\n"
    "• استان سازنده: {provinces}\n\n"
    "{hint}"
)
PLAY_NONE_NARROW = "💡 فیلترهاتو یه کم بازتر کن، شاید مچت اون‌ورتر باشه 👇"
PLAY_NONE_WIDE = "⏳ یه کم دیگه سر بزن؛ آدمای تازه همش دارن میان 😉"
PLAY_CARD = (
    "🎲 <b>یه نفر منتظر توئه!</b> 👀\n"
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
BTN_NEXT_QUIZ = "🎲 بعدی"
BTN_SAVE = "📌 نشونش کن"
BTN_UNSAVE = "🗑 از نشون‌کرده‌ها برش دار"
SAVED = "📌 نشونش کردی! هر وقت دلت خواست از «😎 من» ← «📌 نشون‌کرده‌ها» بازیش کن."
UNSAVED = "از نشون‌کرده‌ها برداشته شد."
BOOKMARK_LIMIT = "حداکثر {n} تا می‌تونی نشون کنی؛ اول چند تا رو بازی یا پاک کن."
BOOKMARKS_EMPTY = "📌 هیچی نشون نکردی.\nموقع بازی، «📌 نشونش کن» رو بزن."
BOOKMARKS_TITLE = "📌 <b>نشون‌کرده‌ها</b> ({n})"
BOOKMARK_ITEM = "{title} • {sex} • {n} سؤال • قبولی با {k}"
ATTEMPTS_NOTE = "\n\n⚠️ <i>هر سین‌جیمو حداکثر {max} بار می‌تونی بازی کنی.</i>"
SKIP_LIMIT = "امروز «بعدی»هات تموم شد؛ این‌قدر سخت‌پسند نباش 😅"
QUESTION_N = "❓ <b>سؤال {i} از {n}</b>\n\n{q}"
PLAY_ASK_IDENTITY = (
    "👀 <b>قبل از شروع…</b>\n\n"
    "سازنده تو آمارش جوابای همه رو می‌بینه. می‌خوای بدونه این جوابای قشنگ مال توئه؟ 😏 "
    "یا ناشناس بمونی؟\n\n"
    "<i>اگه قبول شی و سین‌جیم ناشناس نباشه، آیدی‌ها در هر حال رد و بدل می‌شه؛ این فقط دربارهٔ آماره.</i>"
)
BTN_SHOW_ME = "👤 آره، بدونه منم"
BTN_HIDE_ME = "🕶 ناشناس بمونم"
PLAY_QUESTION = "{bar}  {done} از {n} جواب داده شده\n\n❓ <b>سؤال {i} از {n}</b>\n\n{q}"
PLAY_CURRENT_ANSWER = "☑️ <b>جوابت:</b> {a}\n<i>برای عوض کردن، جواب جدید بفرست.</i>"
PLAY_CURRENT_CHOICE = "☑️ <b>انتخابت:</b> {a}"
PLAY_TYPE_ANSWER = "✍️ جوابتو بفرست، ببینم چقدر بهش نزدیکی 😉"
BTN_Q_PREV = "⬅️ سؤال قبلی"
BTN_Q_NEXT = "➡️ سؤال بعدی"
BTN_REVIEW = "📝 مرور جوابا"
PLAY_REVIEW = (
    "📝 <b>مرور جوابا</b> قبل از فرستادن\n\n{items}\n\n"
    "<i>برای عوض کردن هر جواب، شماره‌شو بزن. بعد از فرستادن دیگه عوض نمی‌شه.</i>"
)
PLAY_REVIEW_ITEM = "<b>{i}.</b> {q}\n      ☑️ {a}"
BTN_REVIEW_EDIT = "✏️ {i}"
BTN_SUBMIT = "💘 بفرست، دلمو به دریا می‌زنم"
PLAY_ON_REVIEW = "👆 اگه آماده‌ای «💘 بفرست، دلمو به دریا می‌زنم» رو بزن، یا شمارهٔ سؤالی که می‌خوای عوض کنی."
CHECKING = "🥁 دلت شور نزنه… دارم جوابا رو چک می‌کنم"
JUDGE_DOWN = "🤖 سیستم چک کردن الان در دسترس نیست.\nسهمیه‌ت کم نشد؛ چند دقیقهٔ دیگه «دوباره امتحان کن» رو بزن."
BTN_RETRY = "🔁 دوباره امتحان کن"
BUSY = "⏳ هنوز دارم بازی قبلیتو چک می‌کنم؛ یه لحظه صبر کن…"
RESULT_FAIL = (
    "💔 <b>این دفعه مچ نشدین!</b>\n\n"
    "✍️ از {n} سؤال، {c} تا رو درست زدی.\n"
    "🎯 برای قبولی {k} تا لازم بود.\n"
    "اشکال نداره، شاید قسمت یکی دیگه‌ای 😉"
)
RESULT_FAIL_LEFT = "\n🔁 هنوز {left} فرصت دیگه داری؛ کم نیار!"
RESULT_FAIL_NONE = "\nفرصتات برای این سین‌جیم تموم شد؛ دنیا پر از آدمای جذابه، برو سراغ بعدی! 💪"
BTN_RETRY_QUIZ = "🔁 یه بار دیگه"
RESULT_PASS = (
    "🎉 <b>مچ شدین!</b> 💘\n\n"
    "✍️ از {n} سؤال، {c} تا رو درست زدی.\n"
    "🎯 برای قبولی {k} تا لازم بود.\n"
    "\nانگار ذهناتون یه‌جوری به هم می‌خوره 😍 اینم آیدیش:"
)
PASS_NEXT = "✨ آیدی بالاست؛ یه پیام بده، خجالت نکش! 🫣 سین‌جیم بعدی هم منتظرته:"
PASS_NEXT_ANON = "✨ سین‌جیم بعدی منتظرته:"
PASS_NO_CONTACT = "🕶 این سین‌جیم ناشناسه و آیدیش رو نمی‌گیری؛ ولی یه سورپرایز برات گذاشته 👇"
OWNER_NOTIFY_ANON = (
    "🔔 <b>یه نفر سین‌جیم {quiz_id} تو رو قبول شد!</b> ({c} از {n})\n"
    "<i>سین‌جیمت ناشناسه؛ پس آیدی‌ها رد و بدل نشد و فقط سورپرایزت براش رفت.</i>"
)
OWNER_FULL = (
    "🎟 <b>سین‌جیم «{title}» به {max} مچ رسید و خاموش شد!</b> چه خبره! 🔥\n"
    "دیگه به کسی نشون داده نمی‌شه؛ هر وقت خواستی از «🧩 سین‌جیم‌هام» دوباره روشنش کن "
    "(با ظرفیت تازه یا نامحدود)."
)
OWNER_NOTIFY = "🔔 <b>خبر خوب! سین‌جیم {quiz_id} تو رو قبول شد و مچ شدین</b> 💘 ({c} از {n})\n\n"
QUIZ_GONE = "این سین‌جیم دیگه نیست 🫥"

# ---------- history ----------
HISTORY_EMPTY = "🕹 هنوز هیچ سین‌جیمی بازی نکردی؛ «🎲 بازی کن» رو بزن، شاید مچت منتظره!"
HISTORY_TITLE = "🕹 <b>سین‌جیم‌هایی که بازی کردی</b>"
HISTORY_LINE = "{status} {title} {sex}\n      بهترین نتیجه: {best} از {n} • بازی: {tries} از {max}"
HISTORY_STATUS = {"passed": "💘", "revoked": "🚫", "failed": "💔", "retry": "🔁"}
HISTORY_HINT = "\n🔁 یعنی هنوز فرصت داری؛ دکمهٔ همون سین‌جیمو بزن."
HISTORY_BTN = "🔁 سین‌جیم {id}"

# ---------- share links ----------
BTN_SHARE = "🔗 لینکش"
BTN_SHARE_SEND = "📤 بفرست برای بقیه"
SHARE_TEXT = (
    "🔗 <b>لینک سین‌جیم {id}</b>\n\n"
    "پیام بعدی رو برای هر کی دوست داری بفرست، یا بذارش تو کانال و گروه؛ هر کی بزنه، مستقیم میاد سراغ سین‌جیمت 😉👇"
)
SHARE_POST = "💘 جرئتشو داری سین‌جیمِ منو جواب بدی؟ اگه قبول شی، مچ می‌شیم 😏\n\n👈 {link}"
SHARE_INVITE = "💘 جرئتشو داری سین‌جیمِ منو جواب بدی؟ اگه قبول شی، مچ می‌شیم 😏"
SHARED_OWN = "😄 این که سین‌جیم خودته! لینکشو برای بقیه بفرست."
SHARED_NOT_FOUND = "🫥 این لینک خرابه یا سین‌جیمش پاک شده."
SHARED_REASONS = {
    "inactive": "⏸ این سین‌جیم فعلاً خاموشه؛ بعداً سر بزن.",
    "unavailable": "🫥 این سین‌جیم در دسترس نیست.",
    "revoked": "🚫 دسترسیت به این سین‌جیم گرفته شده.",
    "no_attempts": "🔁 همهٔ فرصتات ({max} بار) برای این سین‌جیم تموم شده.",
    "full": "🎟 دیر رسیدی! ظرفیت این سین‌جیم همین الان پر شد 🥲",
}
PASTED_INVITE_LINK = "🎁 این لینک دعوته؛ برای رفقات بفرستش، نه برای خود ربات! 😄"

# ---------- contact card ----------
CONTACT_CARD = "{sex}{name}\n👤 آیدی: {contact}"
CONTACT_NAME = " • {name}"
NO_USERNAME_CONTACT = '<a href="tg://user?id={id}">{name}</a> <i>(بدون یوزرنیم)</i>'

# ---------- peer actions ----------
BTN_MESSAGE = "💬 بهش پیام بده"
BTN_BLOCK = "🚫 بلاک"
BTN_REPORT = "⚠️ گزارش"
REPORT_REASONS = {
    "spam": "📢 تبلیغ و اسپم",
    "abuse": "🤬 بی‌ادبی و آزار",
    "fake": "🎭 فیک",
    "other": "❓ یه چیز دیگه",
}
ASK_REPORT_REASON = "چی شده؟ دلیلشو انتخاب کن:"
REPORTED = "✅ گزارشت ثبت شد؛ مرسی که حواست هست 💛"
ALREADY_REPORTED = "قبلاً گزارشش کردی."
BLOCKED = "🚫 بلاک شد؛ دیگه سین‌جیمای همو نمی‌بینین."
NOT_ALLOWED = "اجازهٔ این کارو نداری 🙅"

# ---------- unlocks ----------
UNLOCKS_EMPTY = "هنوز با کسی مچ نشدی… ولی مطمئنم دیر نمی‌شه 😉 🎲 بازی کن یا ✨ سین‌جیم بساز!"
UNLOCKS_BY_ME = "💘 <b>کسایی که سین‌جیمشونو قبول شدی:</b>"
UNLOCKS_ME = "😍 <b>کسایی که سین‌جیمتو قبول شدن:</b>"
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
    "• سین‌جیمای کی رو ببینی: {pref}\n"
    "• از کدوم استان‌ها: {see_provinces}\n"
    "• بازی امروز: {left} از {limit} ⚡️\n"
    "• رفقایی که دعوت کردی: {refs} 👥"
)
PREF_LABEL = {"male": "👨 فقط آقایون", "female": "👩 فقط خانوما", "both": "👫 هر دو"}
ASK_PREF = "👀 سین‌جیمای کیا بهت پیشنهاد بشه؟"
BTN_PREF_MALE = "👨 فقط آقایون"
BTN_PREF_FEMALE = "👩 فقط خانوما"
BTN_PREF_BOTH = "👫 هر دو"
BTN_EDIT_PREF = "👀 فیلتر جنسیت"
BTN_EDIT_SEX = "⚧ تغییر جنسیت"
ASK_SEX_EDIT = "⚧ جنسیتتو انتخاب کن:"
SEX_UPDATED = "✅ جنسیت عوض شد."
BTN_EDIT_PROVINCE = "📍 تغییر استان"
BTN_EDIT_SEE_PROVINCES = "🗺 فیلتر استان"
ASK_PROVINCE_EDIT = "📍 کجایی هستی؟"
ASK_SEE_PROVINCES = (
    "🗺 سین‌جیمای کدوم استان‌ها بهت پیشنهاد بشه؟\n"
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
    "📍 کجایی هستی؟ رو کارت سین‌جیمت میاد و هم‌شهریات راحت‌تر پیدات می‌کنن 😉\n"
    "اختیاریه؛ هر وقت خواستی برگرد."
)
COMPLETE_PROFILE_DONE = "🎉 پروفایلت کامل شد. دمت گرم!"
SEE_PROVINCES_UPDATED = "✅ فیلتر استان ذخیره شد."
BTN_DELETE_ACCOUNT = "🗑 پاک کردن حساب"
PREF_UPDATED = "✅ فیلتر عوض شد."
CONFIRM_DELETE_ACCOUNT = (
    "🥺 <b>داری می‌ری؟</b>\n\nسین‌جیم‌ها، جوابا و مچ‌هات پاک می‌شن و از اول شروع می‌کنی. مطمئنی؟"
)
BTN_DELETE_YES = "🗑 آره، پاکش کن"
ACCOUNT_DELETED = "👋 حسابت پاک شد. دلمون برات تنگ می‌شه؛ هر وقت خواستی با /start برگرد 💛"

# ---------- invite ----------
INVITE = (
    "🎁 <b>رفقاتو بیار، شانستو بیشتر کن!</b>\n\n"
    "هر رفیقی که با لینک تو بیاد و ثبت‌نامشو تموم کنه:\n"
    "یه بازی به سهمیهٔ روزانه‌ت <b>برای همیشه</b> اضافه می‌شه (تا سقف {cap}).\n\n"
    "👥 دعوت‌های موفقت تا الان: {refs}\n\n"
    "«📨 پیام دعوت رو بده» رو بزن و پیامشو برای رفقات بفرست 👇"
)
INVITE_POST = "💘 بیا سین جیم! اینجا با جواب دادن به سین‌جیمِ همدیگه مچ می‌شیم، نه با عکس 😏\n\n👈 {link}"
REFERRAL_CREDITED = "🎁 یکی از رفقات با لینکت اومد! یه بازی به سهمیهٔ روزانه‌ت اضافه شد."

# ---------- inline mode (@bot in any chat) ----------
INLINE_QUIZ_TITLE = "💘 {title} • {n} سؤال"
INLINE_QUIZ_DESC = "قبولی با {k} جواب درست؛ بفرست ببین کی باهات مچ می‌شه"
INLINE_QUIZ_MSG = (
    "💘 <b>جرئتشو داری سین‌جیمِ منو بازی کنی؟</b>\n"
    "🏷 {title}\n\n"
    "{message}"
    "❓ {n} سؤال • 🎯 قبولی با {k} جواب درست\n"
    "اگه قبول شی، مچ می‌شیم 😏\n\n"
    "👈 {link}"
)
INLINE_INVITE_TITLE = "🎁 دعوت به سین جیم"
INLINE_INVITE_DESC = "با سین‌جیمِ همدیگه مچ بشین؛ نه با عکس، با ذهن"
BTN_INLINE_SOLVE = "💘 بازیش کن"
BTN_INLINE_JOIN = "🚀 بیا سین جیم"
INLINE_NO_QUIZ = "✨ اول یه سین‌جیم بساز"
INLINE_JOIN = "🚀 ورود به سین جیم"
BTN_SEND_IN_CHATS = "📤 بفرست تو چت‌ها"

# ---------- ops alerts ----------
ALERT_AUTOHIDE = "🚩 کاربر {id} به {n} گزارش رسید و سین‌جیماش خودکار مخفی شد."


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
