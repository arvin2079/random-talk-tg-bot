"""All user-facing Persian text (HTML parse mode).

Conventions:
- «کوییز» = a whole quiz; «سؤال» = one question inside it.
- Friendly, informal-but-written tone, addressing the user as «تو».
- Persian digits only (format numbers with views.fa); half-spaces (ZWNJ) where Persian needs them.
- Never start a line with Latin text or a bare number, so Telegram lays the message out right-to-left.
- User-provided text must be HTML-escaped before it is put into these templates.
"""

# ---------- main menu (reply keyboard) ----------
BTN_PLAY = "🎲 حل کوییز"
BTN_CREATE = "➕ ساخت کوییز"
BTN_MINE = "📋 کوییزهای من"
BTN_UNLOCKS = "🔓 آشنایی‌ها"
BTN_PROFILE = "👤 پروفایل"
BTN_INVITE = "🎁 دعوت دوستان"
BTN_TOP = "🏆 برترین‌ها"
BTN_BOOKMARKS = "🔖 ذخیره‌ها"
BTN_HISTORY = "📜 تاریخچه"

# ---------- generic ----------
GENERIC_ERROR = "😕 مشکلی پیش آمد؛ لطفاً چند لحظهٔ دیگر دوباره امتحان کن."
SLOW_DOWN = "⏳ کمی آهسته‌تر!"
CANCELLED = "❌ لغو شد."
NOT_FOUND = "این مورد پیدا نشد یا دیگر در دسترس نیست."
BANNED = "⛔️ حساب تو مسدود شده است."
MAIN_MENU = "🏠 منوی اصلی 👇"
BTN_CANCEL = "❌ انصراف"
BTN_BACK = "🔙 بازگشت"
BTN_CONFIRM = "✅ تأیید"
UNKNOWN_INPUT = "از دکمه‌های منوی پایین استفاده کن 👇"
HELP = (
    "🔮 <b>گپ‌کوییز چطور کار می‌کند؟</b>\n\n"
    "✍️ برای خودت یک کوییز بساز: چند سؤال و جواب درستِ هرکدام.\n"
    "🎯 مشخص کن حداقل چند جواب درست برای قبولی لازم است.\n"
    "🎲 بقیه کوییزت را حل می‌کنند؛ تو هم کوییز بقیه را.\n"
    "🔓 هر کس قبول شود، آیدی و bio همدیگر را می‌بینید و مستقیم گپ می‌زنید.\n"
    "🔗 لینک کوییزت را هرجا خواستی بفرست تا بقیه مستقیم به آن برسند.\n\n"
    "⚙️ <b>دستورها</b>\n"
    "• منوی اصلی: /start\n"
    "• لغو کار فعلی: /cancel\n"
    "• حذف حساب: /delete"
)

# ---------- force join ----------
JOIN_REQUIRED = "🔐 برای استفاده از ربات، اول عضو کانال‌ها و گروه‌های زیر شو و بعد «عضو شدم» را بزن:"
BTN_JOINED = "✅ عضو شدم"
JOIN_STILL_MISSING = "هنوز عضو همه نشده‌ای!"
JOIN_OK = "✅ عضویتت تأیید شد!"

# ---------- onboarding (2 short steps) ----------
WELCOME = (
    "سلام! 👋 به <b>گپ‌کوییز</b> خوش آمدی.\n\n"
    "🔮 اینجا آدم‌ها با جواب دادن به کوییزِ همدیگر آشنا می‌شوند.\n"
    "فقط دو قدم کوتاه تا ساختن پروفایلت مانده:"
)
ASK_SEX = "1️⃣ جنسیتت را انتخاب کن:\n<i>(بعداً قابل تغییر نیست)</i>"
BTN_MALE = "👨 آقا"
BTN_FEMALE = "👩 خانم"
ASK_BIO = (
    "2️⃣ یک bio کوتاه برای خودت بنویس ✍️\n\n"
    "این bio روی کارتِ کوییزهایت نمایش داده می‌شود و وقتی با کسی آشنا شوی، همراه آیدی تلگرامت "
    "برایش فرستاده می‌شود.\n\n"
    "<i>بین {min} تا {max} حرف، بدون لینک و آیدی.\n"
    "با فرستادن bio، این شرایط را می‌پذیری؛ هر وقت خواستی می‌توانی با /delete حسابت را حذف کنی.</i>"
)
ASK_BIO_EDIT = "✏️ bio جدیدت را بفرست:\n\n<i>بین {min} تا {max} حرف، بدون لینک و آیدی.</i>"
NO_USERNAME_WARN = (
    "⚠️ تو در تلگرام <b>نام کاربری</b> (یوزرنیم) نداری؛ ممکن است کسانی که با تو آشنا می‌شوند "
    "نتوانند پیام بدهند.\n"
    "پیشنهاد می‌کنیم از تنظیمات تلگرام یک نام کاربری بسازی."
)
ONBOARD_DONE = "🎉 پروفایلت آماده است! حالا یک کوییز بساز یا کوییزِ بقیه را حل کن."
ONBOARD_FIRST = "اول باید ثبت‌نامت را کامل کنی 👇"

TEXT_ERRORS = {
    "empty": "متن خالی است؛ دوباره بفرست.",
    "too_short": "خیلی کوتاه است؛ حداقل {min} حرف بنویس.",
    "too_long": "خیلی طولانی است؛ حداکثر {max} حرف مجاز است.",
    "has_link": "لینک، آیدی و آدرس سایت مجاز نیست.",
}
SEND_TEXT_ONLY = "لطفاً فقط متن بفرست."

# ---------- create quiz ----------
CREATE_LIMIT = "تو الان {n} کوییز داری که حداکثرِ مجاز است؛ اول یکی را حذف کن."
CREATE_GUIDE = (
    "📚 <b>قبل از ساختن کوییز، این چند نکته را بخوان:</b>\n\n"
    "🤖 جواب‌ها را <b>هوش مصنوعی</b> با جوابی که تو می‌نویسی مقایسه می‌کند. غلط املایی، مترادف، "
    "عدد به‌جای حروف و فینگلیش را قبول می‌کند، ولی جوابِ متفاوت را نه.\n\n"
    "✅ <b>سؤال خوب</b> یک جواب مشخص دارد و فقط کسی که واقعاً با تو هم‌فکر یا هم‌سلیقه است درست جوابش می‌دهد.\n"
    "✅ <b>جواب را کامل بنویس</b>؛ اگر چند جواب درست وجود دارد، همه را بنویس تا داوری دقیق‌تر شود.\n"
    "❌ سؤال‌های مبهم (مثل «چی دوست دارم؟») یا بله/خیر (که با شانس هم درست می‌شوند) نپرس.\n"
    "🔒 اطلاعات خصوصی و حساس (آدرس، شماره تلفن، رمز و…) را در سؤال یا جواب ننویس.\n\n"
    "💡 <b>چند مثال:</b>\n\n"
    "👍 سؤال: غذای مورد علاقه‌ام چیه؟\n"
    "      جواب: قرمه‌سبزی\n\n"
    "👍 سؤال: اگر فقط یک فصل در سال وجود داشت، کدام را انتخاب می‌کردم؟\n"
    "      جواب: پاییز، به خاطر هوای خنک و باران\n\n"
    "👍 سؤال: کدام ساز را بیشتر از همه دوست دارم؟\n"
    "      جواب: تار (یا سه‌تار؛ هر دو را قبول دارم)\n\n"
    "👎 سؤال: چه چیزی خوشحالم می‌کند؟ ← خیلی مبهم است\n"
    "👎 سؤال: چای دوست دارم؟ ← بله/خیر است و با شانس درست می‌شود"
)
CREATE_INTRO = (
    "➕ <b>ساخت کوییز جدید</b>\n\n"
    "سؤال‌هایت را یکی‌یکی بفرست؛ بعد از هر سؤال، جواب درستش را می‌پرسم.\n"
    "حداکثر {max} سؤال.\n\n"
    "✏️ سؤال اول را بفرست:"
)
CREATE_ASK_ANSWER = "✅ حالا <b>جواب درستِ</b> سؤال {n} را بفرست:"
CREATE_ASK_NEXT = "👌 ثبت شد ({n} سؤال). سؤال بعدی را بفرست یا «پایان» را بزن."
CREATE_MAX_REACHED = "به حداکثر {max} سؤال رسیدی."
BTN_FINISH = "🏁 پایان"
CREATE_ASK_K = "🎯 برای قبولی، حداقل چند جواب درست (از {n}) لازم است؟"
CREATE_PREVIEW = "👀 <b>پیش‌نمایش کوییز</b>\n\n{items}\n\n🎯 حد قبولی: {k} از {n}"
PREVIEW_ITEM = "<b>{i}.</b> {q}\n      ✅ {a}"
BTN_PUBLISH = "🚀 انتشار"
CREATE_DONE = (
    "🚀 کوییزت منتشر شد! هر وقت کسی قبول شود خبرت می‌کنم.\nلینکش را هم از «📋 کوییزهای من» بگیر و پخش کن."
)

# ---------- my quizzes ----------
MINE_EMPTY = "هنوز کوییزی نساخته‌ای؛ با «➕ ساخت کوییز» شروع کن."
MINE_TITLE = "📋 <b>کوییزهای من</b>"
MINE_ITEM = "کوییز {id} • {n} سؤال • {status}"
STATUS = {"active": "🟢 فعال", "paused": "⏸ متوقف", "hidden": "🚫 مخفی (بررسی مدیر)", "deleted": "🗑 حذف‌شده"}
QUIZ_DETAIL = (
    "📋 <b>کوییز {id}</b> — {status}\n\n{items}\n\n"
    "🎯 حد قبولی: {k} از {n}\n"
    "👥 تلاش‌ها: {attempts} • ✅ قبولی‌ها: {passes}\n"
    "📊 سختی: {difficulty}"
)
BTN_PAUSE = "⏸ توقف"
BTN_RESUME = "▶️ فعال‌سازی"
BTN_DELETE = "🗑 حذف"
BTN_CHANGE_K = "🎯 تغییر حد قبولی"
BTN_EDIT_ANSWER = "✏️ ویرایش جواب‌ها"
CONFIRM_DELETE_QUIZ = "⚠️ مطمئنی؟ این کوییز برای همیشه حذف می‌شود."
QUIZ_DELETED = "🗑 حذف شد."
CHOOSE_QUESTION = "جواب کدام سؤال را ویرایش می‌کنی؟"
ASK_NEW_ANSWER = "✏️ جواب جدیدِ سؤال {i} را بفرست:\n\n<i>{q}</i>"
ANSWER_UPDATED = "✅ جواب به‌روز شد."
HIDDEN_CANT_RESUME = "این کوییز را مدیریت مخفی کرده و قابل فعال‌سازی نیست."

DIFFICULTY = {
    "new": "🆕 تازه",
    "easy": "🟢 آسان",
    "medium": "🟡 متوسط",
    "hard": "🔴 سخت",
    "legendary": "🔥 تقریباً غیرممکن",
}

# ---------- play ----------
PLAY_QUOTA_DONE = (
    "😴 سهمیهٔ امروزت ({limit} کوییز) تمام شد.\n"
    "⏱ {hours} ساعت و {minutes} دقیقهٔ دیگر دوباره پر می‌شود.\n\n"
    "🎁 با دعوت دوستانت، سهمیهٔ روزانه‌ات را بیشتر کن!"
)
PLAY_NONE = "🫙 فعلاً کوییز تازه‌ای برایت نیست.\nکمی بعد سر بزن، یا از «👤 پروفایل» فیلتر نمایش را عوض کن."
PLAY_CARD = (
    "🔮 <b>یک کوییز مرموز!</b>\n\n"
    "👤 سازنده: {sex}\n"
    "📝 <b>bio سازنده:</b>\n<i>{bio}</i>\n\n"
    "❓ تعداد سؤال: {n}\n"
    "🎯 برای قبولی: {k} جواب درست\n"
    "📊 سختی: {difficulty}\n"
    "👥 تلاش‌ها: {attempts} • ✅ قبولی: {passes}\n"
    "🔁 فرصت‌های تو: {mine} از {max} استفاده شده\n"
    "⚡️ سهمیهٔ امروزت: {left} کوییز"
)
SEX_ICON = {"male": "👨 آقا", "female": "👩 خانم"}
BTN_START = "🚀 شروع"
BTN_SKIP = "⏭ بعدی"
BTN_NEXT_QUIZ = "🎲 کوییز بعدی"
BTN_SAVE = "🔖 ذخیره برای بعد"
BTN_UNSAVE = "🗑 حذف از ذخیره‌ها"
SAVED = "🔖 ذخیره شد! هر وقت خواستی از «🔖 ذخیره‌ها» جوابش بده."
UNSAVED = "از ذخیره‌ها حذف شد."
BOOKMARK_LIMIT = "حداکثر {n} کوییز می‌توانی ذخیره کنی؛ اول چندتا را حل یا حذف کن."
BOOKMARKS_EMPTY = "🔖 هیچ کوییز ذخیره‌شده‌ای نداری.\nموقع حل کوییز، «🔖 ذخیره برای بعد» را بزن."
BOOKMARKS_TITLE = "🔖 <b>کوییزهای ذخیره‌شده</b> ({n})"
BOOKMARK_ITEM = "{sex} • {n} سؤال • قبولی با {k} • {difficulty}"
ATTEMPTS_NOTE = "\n\n⚠️ <i>هر کوییز را حداکثر {max} بار می‌توانی حل کنی.</i>"
SKIP_LIMIT = "امروز به سقفِ «بعدی» رسیدی."
QUESTION_N = "❓ <b>سؤال {i} از {n}</b>\n\n{q}"
CHECKING = "⏳ در حال بررسی جواب‌ها…"
JUDGE_DOWN = "🤖 سیستم بررسی جواب‌ها الان در دسترس نیست.\nسهمیه‌ات کم نشد؛ چند دقیقهٔ دیگر «تلاش دوباره» را بزن."
BTN_RETRY = "🔁 تلاش دوباره"
BUSY = "⏳ هنوز در حال بررسی تلاش قبلی هستیم؛ کمی صبر کن…"
RESULT_FAIL = (
    "😔 <b>قبول نشدی!</b>\n\n"
    "✍️ از {n} سؤال، به {c} سؤال درست جواب دادی.\n"
    "🎯 برای قبولی حداقل {k} جواب درست لازم بود."
)
RESULT_FAIL_LEFT = "\n🔁 هنوز {left} فرصت دیگر برای این کوییز داری."
RESULT_FAIL_NONE = "\nفرصت‌هایت برای این کوییز تمام شد؛ برو سراغ بعدی! 💪"
BTN_RETRY_QUIZ = "🔁 حل دوباره"
RESULT_PASS = (
    "🎉 <b>قبول شدی!</b>\n\n"
    "✍️ از {n} سؤال، به {c} سؤال درست جواب دادی.\n"
    "🎯 برای قبولی حداقل {k} جواب درست لازم بود.\n"
    "⭐️ {p} امتیاز گرفتی.\n\n"
    "🔓 قفل آشنایی باز شد:"
)
OWNER_NOTIFY = "🔔 <b>یک نفر کوییز {quiz_id} تو را قبول شد!</b> ({c} از {n})\n\n"
QUIZ_GONE = "این کوییز دیگر در دسترس نیست."

# ---------- history ----------
HISTORY_EMPTY = "📜 هنوز کوییزی حل نکرده‌ای؛ با «🎲 حل کوییز» شروع کن!"
HISTORY_TITLE = "📜 <b>کوییزهایی که حل کردی</b>"
HISTORY_LINE = "{status} کوییز {id} {sex}\n      بهترین نتیجه: {best} از {n} • تلاش: {tries} از {max}"
HISTORY_STATUS = {"passed": "✅", "revoked": "🚫", "failed": "❌", "retry": "🔁"}
HISTORY_HINT = "\n🔁 یعنی هنوز فرصت داری؛ دکمهٔ همان کوییز را بزن."
HISTORY_BTN = "🔁 کوییز {id}"

# ---------- share links ----------
BTN_SHARE = "🔗 لینک اشتراک"
BTN_SHARE_SEND = "📤 فرستادن برای دوستان"
SHARE_TEXT = (
    "🔗 <b>لینک کوییز {id}</b>\n\n"
    "پیام بعدی را برای دوستانت فوروارد کن یا لینکش را در کانال، گروه یا هرجای دیگر بگذار؛ "
    "هر کس رویش بزند، مستقیم به همین کوییز می‌رسد. 👇"
)
SHARE_POST = "🔮 کوییز من در گپ‌کوییز را حل کن؛ اگر قبول شوی با هم آشنا می‌شویم!\n\n👈 {link}"
SHARE_INVITE = "🔮 کوییز من در گپ‌کوییز را حل کن؛ اگر قبول شوی با هم آشنا می‌شویم!"
SHARED_OWN = "🙂 این کوییز خودت است! لینکش را برای بقیه بفرست."
SHARED_NOT_FOUND = "😕 این لینک معتبر نیست یا کوییزش حذف شده است."
SHARED_REASONS = {
    "inactive": "⏸ این کوییز فعلاً فعال نیست؛ بعداً دوباره امتحان کن.",
    "unavailable": "😕 این کوییز در دسترس نیست.",
    "passed": "✅ تو قبلاً قفل سازندهٔ این کوییز را باز کرده‌ای؛ از «🔓 آشنایی‌ها» ببینش.",
    "revoked": "🚫 دسترسی تو به این کوییز لغو شده است.",
    "no_attempts": "🔁 همهٔ فرصت‌هایت ({max} بار) برای این کوییز تمام شده است.",
}
PASTED_INVITE_LINK = "🎁 این لینک دعوت است؛ آن را برای دوستانت بفرست، نه برای خود ربات! 🙂"

# ---------- contact card ----------
CONTACT_CARD = "{sex} • سطح {level}\n👤 آیدی: {contact}\n\n📝 {bio}"
NO_USERNAME_CONTACT = '<a href="tg://user?id={id}">{name}</a> <i>(بدون نام کاربری)</i>'

# ---------- peer actions ----------
BTN_BLOCK = "🚫 بلاک"
BTN_REPORT = "⚠️ گزارش"
REPORT_REASONS = {
    "spam": "📢 تبلیغ و اسپم",
    "abuse": "🤬 توهین و آزار",
    "fake": "🎭 جعلی",
    "other": "❓ سایر",
}
ASK_REPORT_REASON = "دلیل گزارش را انتخاب کن:"
REPORTED = "✅ گزارش ثبت شد؛ ممنون!"
ALREADY_REPORTED = "قبلاً این کاربر را گزارش کرده‌ای."
BLOCKED = "🚫 بلاک شد؛ دیگر کوییزهای همدیگر را نمی‌بینید."
NOT_ALLOWED = "اجازهٔ این کار را نداری."

# ---------- unlocks ----------
UNLOCKS_EMPTY = "هنوز با کسی آشنا نشده‌ای؛ 🎲 کوییز حل کن یا ➕ کوییز بساز!"
UNLOCKS_BY_ME = "🔓 <b>کسانی که قفلشان را باز کردی:</b>"
UNLOCKS_ME = "🗝 <b>کسانی که قفل تو را باز کردند:</b>"
UNLOCK_LINE = "{n}. {sex}: {contact}\n      <i>{bio}</i>"
UNLOCKS_HINT = "\n🗑 برای حذف کسی از این فهرست، دکمهٔ شماره‌اش را بزن."
BTN_UNLOCK_REMOVE = "🗑 حذف {n}"
UNLOCK_REMOVED = "🗑 از فهرست آشنایی‌هایت حذف شد."

# ---------- profile ----------
PROFILE = (
    "👤 <b>پروفایل تو</b>\n\n"
    "• جنسیت: {sex}\n"
    "• کوییزهای پیشنهادی: {pref}\n"
    "• امتیاز: {points} ⭐️ — سطح {level} 🏅\n"
    "• تا سطح بعد: {to_next} امتیاز\n"
    "• رتبه: {rank} 🏆\n"
    "• سهمیهٔ امروز: {left} از {limit} ⚡️\n"
    "• دعوت موفق: {refs} 👥\n\n"
    "📝 <b>bio تو:</b>\n{bio}"
)
PREF_LABEL = {"male": "👨 فقط آقایان", "female": "👩 فقط خانم‌ها", "both": "👫 هر دو"}
ASK_PREF = "👀 کوییزِ چه کسانی به تو پیشنهاد شود؟"
BTN_PREF_MALE = "👨 فقط آقایان"
BTN_PREF_FEMALE = "👩 فقط خانم‌ها"
BTN_PREF_BOTH = "👫 هر دو"
BTN_EDIT_BIO = "✏️ ویرایش bio"
BTN_EDIT_PREF = "👀 تغییر فیلتر"
BTN_DELETE_ACCOUNT = "🗑 حذف حساب"
BIO_UPDATED = "✅ bio به‌روز شد."
PREF_UPDATED = "✅ فیلتر به‌روز شد."
CONFIRM_DELETE_ACCOUNT = (
    "⚠️ <b>حذف حساب</b>\n\nbio، کوییزها، جواب‌ها و آشنایی‌هایت برای همیشه حذف می‌شوند. مطمئنی؟"
)
BTN_DELETE_YES = "🗑 بله، حذف کن"
ACCOUNT_DELETED = "👋 حسابت حذف شد. هر وقت خواستی، با /start دوباره شروع کن."

# ---------- invite ----------
INVITE = (
    "🎁 <b>دعوت دوستان</b>\n\n"
    "به ازای هر دوستی که با لینک تو بیاید و ثبت‌نامش را کامل کند:\n"
    "• یک کوییز به سهمیهٔ روزانه‌ات <b>برای همیشه</b> اضافه می‌شود (تا سقف {cap})\n"
    "• {points} امتیاز می‌گیری\n\n"
    "👥 دعوت‌های موفق تا الان: {refs}\n\n"
    "پیام بعدی را برای دوستانت فوروارد کن 👇"
)
INVITE_POST = "🔮 بیا گپ‌کوییز؛ با حل کوییزِ همدیگر آشنا می‌شویم!\n\n👈 {link}"
REFERRAL_CREDITED = (
    "🎁 یکی از دوستانت با لینک تو عضو شد! یک کوییز به سهمیهٔ روزانه‌ات اضافه شد و {points} امتیاز گرفتی."
)

# ---------- leaderboard ----------
TOP = (
    "🏆 <b>برترین‌ها</b>\n\n"
    "🔓 <b>بیشترین آشنایی در ۷ روز اخیر:</b>\n{week}\n\n"
    "⭐️ <b>بیشترین امتیاز:</b>\n{points}"
)
TOP_LINE = "{medal} کاربر ناشناس {sex} — {value}"
TOP_EMPTY = "هنوز کسی نیست!"
MEDALS = ["🥇", "🥈", "🥉"]

# ---------- ops alerts ----------
ALERT_AUTOHIDE = "🚩 کاربر {id} به {n} گزارش رسید و کوییزهایش خودکار مخفی شد."


# ---------------------------------------------------------------- RTL guard (keep last)
_RLM = "\u200f"


def _first_strong_is_latin(line: str) -> bool:
    import re

    plain = re.sub(r"<[^>]+>|\{[^}]*\}", "", line)  # ignore HTML tags and {placeholders}
    for ch in plain:
        if ch == _RLM or "\u0600" <= ch <= "\u06ff" or "\ufb50" <= ch <= "\ufeff":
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
