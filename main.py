"""
Бот: Профилактика травм среди подростков в спорте
Библиотека: aiogram 3.x
Установка: pip install aiogram
Запуск: python bot.py
"""

import asyncio
import random
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

TOKEN = "8276186616:AAHXg_UQfwsSZgjeqlOkSSoAWOjhKll1HAU"

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ══════════════════════════════════════════════════
#  ХРАНИЛИЩЕ
# ══════════════════════════════════════════════════
user_data: dict = {}
reminders: dict = {}   # uid -> {"hour": int, "minute": int, "active": bool}

def get_user(uid: int) -> dict:
    if uid not in user_data:
        user_data[uid] = {
            "name": "",
            "score": 0,
            "sections_visited": set(),
            "tests_done": 0,
            "warmups_done": 0,
            "joined": datetime.now().strftime("%d.%m.%Y"),
            "badges": [],
        }
    return user_data[uid]

def add_score(uid: int, points: int, section: str = ""):
    u = get_user(uid)
    u["score"] += points
    if section:
        u["sections_visited"].add(section)
    return _check_badges(uid)

def _check_badges(uid: int):
    u = get_user(uid)
    earned = u["badges"]
    score = u["score"]
    new = []
    rules = [
        ("Новичок",      lambda: score >= 10,               "🌱 Новичок"),
        ("Активный",     lambda: score >= 50,               "⚡ Активный"),
        ("Про",          lambda: score >= 100,              "🔥 Про"),
        ("Тестировщик",  lambda: u["tests_done"] >= 1,      "🧠 Тестировщик"),
        ("Разминщик",    lambda: u["warmups_done"] >= 3,    "🏃 Разминщик"),
        ("Исследователь",lambda: len(u["sections_visited"]) >= 5,  "📚 Исследователь"),
        ("Эксперт",      lambda: len(u["sections_visited"]) >= 8,  "🏆 Эксперт"),
    ]
    for key, cond, label in rules:
        if key not in " ".join(earned) and cond():
            new.append(label)
    u["badges"].extend(new)
    return new

# ══════════════════════════════════════════════════
#  FSM
# ══════════════════════════════════════════════════
class TestStates(StatesGroup):
    answering = State()

class WarmupStates(StatesGroup):
    running = State()

# ══════════════════════════════════════════════════
#  ДАННЫЕ: ТРАВМЫ
# ══════════════════════════════════════════════════
INJURIES = {
    "ushib": {
        "name": "🟣 Ушиб",
        "desc": (
            "<b>Ушиб</b> — закрытое повреждение тканей без нарушения кожи.\n\n"
            "<b>Симптомы:</b>\n"
            "• Боль в месте удара\n• Отёк и припухлость\n• Синяк (гематома)\n\n"
            "<b>Первая помощь:</b>\n"
            "1️⃣ Холод (лёд в полотенце) на 15–20 минут\n"
            "2️⃣ Покой повреждённому месту\n"
            "3️⃣ Подними конечность выше уровня сердца\n"
            "4️⃣ При нарастающей боли — к врачу\n\n"
            "⚠️ <i>Не грей в первые сутки — усилишь отёк!</i>\n\n"
            "💡 <i>Факт: лёд через ткань на 15 минут даёт ощутимый эффект уже в первые часы.</i>"
        ),
    },
    "rastyazhenie": {
        "name": "🟡 Растяжение",
        "desc": (
            "<b>Растяжение связок</b> — повреждение при резком или неловком движении.\n\n"
            "<b>Симптомы:</b>\n"
            "• Резкая боль в момент травмы\n• Быстро нарастающий отёк\n"
            "• Ограничение движений в суставе\n\n"
            "<b>Метод RICE:</b>\n"
            "🅡 <b>Rest</b> — покой, не нагружай сустав\n"
            "🅘 <b>Ice</b> — холод на 20 минут каждые 2 часа\n"
            "🅒 <b>Compression</b> — эластичный бинт (не туго!)\n"
            "🅔 <b>Elevation</b> — подними конечность вверх\n\n"
            "⚠️ <i>Обязательно к врачу — нужно исключить разрыв!</i>\n\n"
            "💡 <i>Факт: метод RICE появился в 1978 году и до сих пор — золотой стандарт.</i>"
        ),
    },
    "vyvikh": {
        "name": "🔴 Вывих",
        "desc": (
            "<b>Вывих</b> — смещение костей в суставе.\n\n"
            "<b>Симптомы:</b>\n"
            "• Очень сильная боль\n• Видимая деформация сустава\n"
            "• Полная невозможность движения\n\n"
            "<b>Первая помощь:</b>\n"
            "1️⃣ ❌ НЕ вправляй сам — можно сломать кость!\n"
            "2️⃣ Зафиксируй в текущем положении\n"
            "3️⃣ Приложи холод\n"
            "4️⃣ Немедленно в травмпункт или скорую\n\n"
            "⚠️ <i>Самостоятельное вправление — частая причина осложнений!</i>\n\n"
            "💡 <i>Факт: плечевой сустав вывихивается чаще всего — он самый подвижный.</i>"
        ),
    },
    "perelom": {
        "name": "🔴 Перелом",
        "desc": (
            "<b>Перелом</b> — нарушение целостности кости.\n\n"
            "<b>Симптомы:</b>\n"
            "• Сильная боль\n• Деформация конечности\n"
            "• Невозможность опереться\n\n"
            "<b>Первая помощь:</b>\n"
            "1️⃣ Не двигай повреждённую конечность\n"
            "2️⃣ Зафиксируй шиной выше и ниже перелома\n"
            "3️⃣ При открытом — накрой рану чистой тканью\n"
            "4️⃣ ❌ Не вправляй торчащую кость\n"
            "5️⃣ Вызови скорую немедленно\n\n"
            "⚠️ <i>До врача — минимум движений!</i>\n\n"
            "💡 <i>Факт: у подростков кости ломаются чаще, но и срастаются быстрее.</i>"
        ),
    },
    "sudoroga": {
        "name": "🟠 Судорога",
        "desc": (
            "<b>Судорога</b> — внезапное болезненное сокращение мышцы.\n\n"
            "<b>Симптомы:</b>\n"
            "• Резкая боль в мышце\n• Видимое твёрдое напряжение\n"
            "• Невозможность расслабить мышцу\n\n"
            "<b>Первая помощь:</b>\n"
            "1️⃣ Останови нагрузку\n"
            "2️⃣ Потяни мышцу в противоположном направлении\n"
            "3️⃣ Помассируй сведённое место\n"
            "4️⃣ Выпей воды с щепоткой соли\n"
            "5️⃣ Тёплое полотенце для расслабления после\n\n"
            "⚠️ <i>Главная причина судорог — обезвоживание. Пей воду!</i>\n\n"
            "💡 <i>Факт: чаще всего сводит икроножные мышцы — они под наибольшей нагрузкой.</i>"
        ),
    },
    "sontras": {
        "name": "⚫ Сотрясение мозга",
        "desc": (
            "<b>Сотрясение мозга</b> — лёгкая черепно-мозговая травма.\n\n"
            "<b>Симптомы:</b>\n"
            "• Потеря сознания (кратковременная)\n• Тошнота или рвота\n"
            "• Головная боль и головокружение\n• Потеря памяти о травме\n\n"
            "<b>Первая помощь:</b>\n"
            "1️⃣ Немедленно прекрати занятие\n"
            "2️⃣ Уложи горизонтально\n"
            "3️⃣ Вызови скорую или родителей\n"
            "4️⃣ Не оставляй одного\n"
            "5️⃣ Не давай засыпать первые 2 часа\n\n"
            "⚠️ <i>При любом подозрении — врач обязателен!</i>\n\n"
            "💡 <i>Факт: лёгкое сотрясение требует 1–2 недели покоя без экранов и нагрузок.</i>"
        ),
    },
    "noskrov": {
        "name": "🩸 Носовое кровотечение",
        "desc": (
            "<b>Носовое кровотечение</b> — частая травма в контактных видах спорта.\n\n"
            "<b>Первая помощь:</b>\n"
            "1️⃣ Наклони голову <b>вперёд</b> (не назад!)\n"
            "2️⃣ Зажми нос на 10–15 минут\n"
            "3️⃣ Приложи холод к переносице\n"
            "4️⃣ ❌ Не запрокидывай голову — кровь попадёт в горло\n"
            "5️⃣ Не останавливается 20+ мин — вызови скорую\n\n"
            "⚠️ <i>Запрокидывание головы — самая частая ошибка!</i>\n\n"
            "💡 <i>Факт: в носу огромное количество мелких сосудов, поэтому даже лёгкий удар вызывает кровотечение.</i>"
        ),
    },
}

# ══════════════════════════════════════════════════
#  ДАННЫЕ: РАЗМИНКА
# ══════════════════════════════════════════════════
WARMUP_SPORTS = {
    "football":   {
        "name": "⚽ Футбол",
        "steps": [
            ("🏃 Лёгкий бег трусцой", 180),
            ("🦵 Бег с высоким подниманием колен", 30),
            ("🦵 Бег с захлёстом голени назад", 30),
            ("↔️ Боковые приставные шаги", 30),
            ("🔄 Вращения в коленях и голеностопах", 30),
            ("🧘 Выпады вперёд с поворотом корпуса", 40),
            ("🦵 Махи ногами вперёд и в стороны", 30),
            ("⚡ Ускорения 20м × 3 раза", 60),
        ],
        "tip": "После тренировки растяни квадрицепс, бицепс бедра и икры — по 30 сек на каждую.",
    },
    "basketball": {
        "name": "🏀 Баскетбол",
        "steps": [
            ("🏃 Лёгкий бег по периметру площадки", 120),
            ("🔄 Бег спиной вперёд", 60),
            ("🦶 Вращения в голеностопных суставах", 30),
            ("💪 Круговые движения руками", 30),
            ("🔄 Вращения в плечевых суставах", 30),
            ("🦘 Прыжки на месте с поворотом 90°", 30),
            ("🧘 Приседания", 40),
            ("🏀 Броски с близкого расстояния", 120),
        ],
        "tip": "Используй высокие кроссовки или бинты — голеностоп в баскетболе под постоянным риском.",
    },
    "martial":    {
        "name": "🥊 Единоборства",
        "steps": [
            ("🪢 Прыжки со скакалкой", 180),
            ("🔄 Вращения головой (медленно!)", 30),
            ("💪 Круговые движения плечами", 30),
            ("🔄 Вращения корпусом в пояснице", 30),
            ("🦵 Вращения в тазобедренных суставах", 30),
            ("🧘 Выпады в стороны", 40),
            ("🦵 Махи ногами во все стороны", 30),
            ("💪 Отжимания", 40),
            ("👊 Лёгкие удары по воздуху", 60),
        ],
        "tip": "Никогда не пропускай разминку — спарринг без разогрева = гарантированная травма.",
    },
    "swimming":   {
        "name": "🏊 Плавание",
        "steps": [
            ("🔄 Вращения головой в стороны", 20),
            ("💪 Круговые движения руками вперёд", 30),
            ("💪 Круговые движения руками назад", 30),
            ("🤝 Сцепи руки за спиной — раскрой грудь", 30),
            ("🔄 Наклоны и вращения корпуса", 30),
            ("🦵 Приседания с прямой спиной", 40),
            ("🦶 Вращения в голеностопах", 20),
            ("🏃 Лёгкий бег на месте", 60),
        ],
        "tip": "Уделяй особое внимание плечевым суставам — в плавании они работают больше всего.",
    },
    "volleyball": {
        "name": "🏐 Волейбол",
        "steps": [
            ("🏃 Лёгкий бег трусцой", 120),
            ("💪 Вращения в плечевых суставах", 30),
            ("🤝 Растяжка грудных мышц у стены", 30),
            ("🦵 Приседания", 40),
            ("🦘 Прыжки на месте", 30),
            ("↔️ Боковые выпады", 30),
            ("🔄 Вращения в запястьях", 20),
            ("🏐 Передачи мяча (или имитация)", 60),
        ],
        "tip": "Укрепляй запястья — они получают удар при каждом касании мяча.",
    },
    "gymnastics": {
        "name": "🤸 Гимнастика",
        "steps": [
            ("🏃 Лёгкий бег", 120),
            ("🔄 Вращения: шея → плечи → поясница", 60),
            ("🧘 Наклоны вперёд — тянись к полу", 30),
            ("🧘 Поперечный шпагат (постепенно!)", 40),
            ("🦵 Махи ногами вперёд и в стороны", 30),
            ("🌉 Мост из положения лёжа", 30),
            ("💪 Отжимания", 30),
            ("🦘 Прыжки через скакалку", 60),
        ],
        "tip": "Растяжка в гимнастике должна быть плавной — резкие движения ведут к разрывам.",
    },
    "ski":        {
        "name": "🎿 Лыжи / Сноуборд",
        "steps": [
            ("🏃 Бег трусцой", 120),
            ("🧘 Приседания (имитация горнолыжной стойки)", 40),
            ("↔️ Боковые выпады", 30),
            ("🔄 Вращения в коленях", 30),
            ("🦶 Вращения в голеностопах", 30),
            ("🔄 Вращения корпуса", 30),
            ("⚡ Прыжки в сторону через линию", 30),
            ("💪 Планка", 30),
        ],
        "tip": "Всегда надевай наколенники и шлем — при падении они реально спасают.",
    },
    "general":    {
        "name": "🏃 Универсальная",
        "steps": [
            ("🚶 Ходьба на месте — постепенно ускоряясь", 60),
            ("🏃 Лёгкий бег", 120),
            ("🔄 Вращения: шея → плечи → локти → запястья", 60),
            ("🔄 Вращения в пояснице и тазе", 30),
            ("🔄 Вращения в коленях и голеностопах", 30),
            ("📐 Наклоны вперёд и в стороны", 30),
            ("🧘 Приседания", 40),
            ("🦘 Прыжки на месте", 30),
        ],
        "tip": "Принцип разминки: сверху вниз — шея → плечи → поясница → колени → стопы.",
    },
}

# ══════════════════════════════════════════════════
#  ДАННЫЕ: ТЕСТ
# ══════════════════════════════════════════════════
TEST_QUESTIONS = [
    {"q": "Делаешь ли разминку перед каждой тренировкой?",
     "opts": [("Да, всегда ✅", 3), ("Чаще да", 2), ("Иногда", 1), ("Никогда", 0)]},
    {"q": "Что делаешь, если во время тренировки почувствовал боль?",
     "opts": [("Сразу останавливаюсь и говорю тренеру ✅", 3), ("Жду, потом останавливаюсь", 2), ("Терплю если несильно", 1), ("Тренируюсь через боль", 0)]},
    {"q": "Используешь ли защитную экипировку?",
     "opts": [("Да, всегда ✅", 3), ("Только на соревнованиях", 2), ("Редко", 1), ("Не использую", 0)]},
    {"q": "Делаешь ли заминку и растяжку ПОСЛЕ тренировки?",
     "opts": [("Да, всегда ✅", 3), ("Чаще да", 2), ("Иногда", 1), ("Никогда", 0)]},
    {"q": "Сколько воды пьёшь во время тренировки?",
     "opts": [("Регулярно, каждые 15–20 минут ✅", 3), ("Когда хочется пить", 2), ("Мало", 1), ("Не пью", 0)]},
    {"q": "Проходил ли медицинский осмотр для занятий спортом?",
     "opts": [("Да, недавно ✅", 3), ("Год назад", 2), ("Давно", 1), ("Нет", 0)]},
    {"q": "Сообщаешь ли тренеру о болях и старых травмах?",
     "opts": [("Да, всегда ✅", 3), ("Если сильно болит", 2), ("Редко", 1), ("Скрываю", 0)]},
    {"q": "Сколько часов спишь в дни тренировок?",
     "opts": [("8–9 часов ✅", 3), ("7 часов", 2), ("6 часов", 1), ("Меньше 6", 0)]},
    {"q": "Как долго длится твоя разминка?",
     "opts": [("10–15 минут ✅", 3), ("5–7 минут", 2), ("2–3 минуты", 1), ("Не разминаюсь", 0)]},
    {"q": "Что делаешь, если получил травму?",
     "opts": [("Сразу к врачу ✅", 3), ("Жду, потом иду", 2), ("Лечусь сам", 1), ("Продолжаю тренироваться", 0)]},
]

# ══════════════════════════════════════════════════
#  ДАННЫЕ: ФАКТЫ
# ══════════════════════════════════════════════════
FACTS = [
    "🧠 Подростки получают спортивные травмы в 2 раза чаще взрослых в пересчёте на часы тренировок.",
    "💧 Потеря всего 2% жидкости от массы тела снижает спортивные результаты на 20%.",
    "🦴 У подростков есть зоны роста костей — они мягче обычной кости и легче повреждаются.",
    "⏱️ Правильная разминка снижает риск травм на 30–50%.",
    "😴 В первые часы сна выделяется гормон роста — именно тогда мышцы восстанавливаются.",
    "🔥 Прогретые мышцы работают эффективнее и реже рвутся — поэтому разминка так важна.",
    "📊 40% всех спортивных травм у подростков — повреждения опорно-двигательного аппарата.",
    "🏅 Профессиональные спортсмены тратят на разминку и заминку до 25% времени тренировки.",
    "🦵 Голеностопный сустав — самый травмоопасный у подростков-спортсменов.",
    "💊 Обезболивающие не лечат травму — они только маскируют боль.",
    "🧊 Лёд нельзя прикладывать прямо к коже — только через ткань, иначе обморожение.",
    "📈 Большинство перегрузочных травм возникают при росте нагрузки более 10% в неделю.",
    "🏃 Статическая растяжка ДО тренировки снижает силу мышц на 5–8% — делай динамическую.",
    "🫀 При перетренированности иммунитет снижается и спортсмен чаще болеет.",
    "👟 Правильная обувь снижает ударную нагрузку на суставы в 2–3 раза.",
    "🤸 Гибкость сама по себе не защищает от травм — важен баланс гибкости и силы.",
    "🧠 Страх травмы сам по себе повышает её риск — напряжённые мышцы теряют координацию.",
    "🩹 Большинство спортивных травм у подростков можно предотвратить правильной подготовкой.",
]

# ══════════════════════════════════════════════════
#  ДАННЫЕ: ПИТАНИЕ
# ══════════════════════════════════════════════════
NUTRITION = {
    "before":   {
        "name": "🍌 До тренировки",
        "text": (
            "<b>За 2–3 часа до тренировки:</b>\n"
            "• Каши (гречка, овсянка, рис)\n"
            "• Куриная грудка или рыба\n"
            "• Овощи и немного фруктов\n\n"
            "<b>За 30–60 минут:</b>\n"
            "• Банан или яблоко\n"
            "• Горсть орехов или стакан кефира\n\n"
            "❌ <b>Нельзя:</b> жирное, жареное, сильно наедаться\n"
            "💧 <b>Вода:</b> выпей 400–600 мл за час до тренировки"
        ),
    },
    "during":   {
        "name": "🚰 Во время",
        "text": (
            "<b>Питьевой режим:</b>\n"
            "• Каждые 15–20 минут — 150–200 мл воды\n"
            "• При тренировке 1.5ч+ — изотоник или вода с щепоткой соли\n\n"
            "<b>При длительной нагрузке:</b>\n"
            "• Небольшой банан или энергетический батончик\n\n"
            "❌ <b>Нельзя:</b> газировка, соки, сладкие напитки\n\n"
            "⚠️ Жажда = уже обезвоживание. Пей до того, как захотел пить!"
        ),
    },
    "after":    {
        "name": "🥩 После тренировки",
        "text": (
            "<b>В первые 30 минут (белково-углеводное окно):</b>\n"
            "• Творог с бананом\n• Яйца с хлебом\n• Протеиновый коктейль\n\n"
            "<b>Через 1–2 часа — полноценный приём пищи:</b>\n"
            "• Мясо / рыба / птица\n"
            "• Гарнир: рис, гречка, картошка\n"
            "• Овощной салат\n\n"
            "💧 Восстанови жидкость: примерно 500–800 мл воды\n\n"
            "😴 Ложись спать сытым — во сне идёт восстановление мышц!"
        ),
    },
    "vitamins": {
        "name": "💊 Витамины",
        "text": (
            "<b>Самые важные для спортсмена-подростка:</b>\n\n"
            "🦴 <b>Кальций</b> — молоко, творог, сыр\n"
            "   Укрепляет кости, снижает риск переломов\n\n"
            "🔋 <b>Железо</b> — красное мясо, гречка\n"
            "   Переносит кислород к мышцам\n\n"
            "⚡ <b>Магний</b> — орехи, бананы, шоколад\n"
            "   Предотвращает мышечные судороги\n\n"
            "☀️ <b>Витамин D</b> — рыба, яйца, солнце\n"
            "   Помогает усваивать кальций\n\n"
            "💪 <b>Белок</b> — мясо, рыба, яйца, молочка\n"
            "   Строительный материал для мышц\n\n"
            "⚠️ Добавки — только по назначению врача!"
        ),
    },
}

SAFETY_RULES = (
    "📋 <b>10 правил безопасной тренировки</b>\n\n"
    "1️⃣ <b>Всегда делай разминку</b>\n   8–10 минут перед любой нагрузкой\n\n"
    "2️⃣ <b>Используй защитную экипировку</b>\n   Щитки, бинты, шлем — это необходимость\n\n"
    "3️⃣ <b>Не тренируйся через боль</b>\n   Боль — сигнал организма, а не слабость\n\n"
    "4️⃣ <b>Пей воду регулярно</b>\n   150–200 мл каждые 20 минут\n\n"
    "5️⃣ <b>Соблюдай технику упражнений</b>\n   Неправильная техника = главная причина травм\n\n"
    "6️⃣ <b>Не форсируй нагрузку</b>\n   Увеличивай не более чем на 10% в неделю\n\n"
    "7️⃣ <b>Делай заминку после тренировки</b>\n   5–10 минут растяжки снижают боль на следующий день\n\n"
    "8️⃣ <b>Высыпайся</b>\n   8–9 часов: именно во сне мышцы восстанавливаются\n\n"
    "9️⃣ <b>Сообщай тренеру о самочувствии</b>\n   Он скорректирует нагрузку — это его работа\n\n"
    "🔟 <b>Проходи медосмотр раз в год</b>\n   Чтобы вовремя выявить противопоказания"
)

REHAB = (
    "🩹 <b>Реабилитация после травмы</b>\n\n"
    "Возвращение в спорт — это процесс. Не торопись!\n\n"
    "━━━━━━━━━━━━━━━━\n"
    "📍 <b>Этап 1 — Острый период (1–3 дня)</b>\n"
    "• Покой, холод, компрессия, подъём (RICE)\n"
    "• ❌ Никакого тепла и массажа в первые сутки!\n\n"
    "━━━━━━━━━━━━━━━━\n"
    "📍 <b>Этап 2 — Восстановление функций</b>\n"
    "• Физиотерапия (электрофорез, магнит, УВЧ)\n"
    "• Лечебная физкультура от врача\n\n"
    "━━━━━━━━━━━━━━━━\n"
    "📍 <b>Этап 3 — Возврат к спорту</b>\n"
    "• ✅ Только с разрешения врача!\n"
    "• Начинай с лёгкой нагрузки\n"
    "• Используй тейп или бинт для поддержки\n\n"
    "━━━━━━━━━━━━━━━━\n"
    "⚠️ Лучше пропустить 2 недели сейчас, чем выбыть на полгода!"
)

REMINDER_MESSAGES = [
    "🏃 Время тренироваться! Не забудь сделать разминку перед занятием — это важно!",
    "💪 Напоминание о тренировке! Выпей воды и сделай разминку перед стартом.",
    "⚡ Пора на тренировку! Помни: 10 минут разминки снижают риск травм на 50%.",
    "🎯 Время тренировки! Удачи — и не забывай про технику безопасности!",
    "🔥 Тренировка ждёт! Разомнись, выпей воды и покажи всё на что способен!",
]

# ══════════════════════════════════════════════════
#  ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ══════════════════════════════════════════════════

def fmt_time(secs: int) -> str:
    m, s = divmod(secs, 60)
    if m and s:
        return f"{m} мин {s} сек"
    return f"{m} мин" if m else f"{s} сек"

def progress_bar(current: int, total: int) -> str:
    return "🟢" * current + "🔵" + "⚪" * (total - current - 1)

# ══════════════════════════════════════════════════
#  КЛАВИАТУРЫ
# ══════════════════════════════════════════════════

def kb_main():
    kb = InlineKeyboardBuilder()
    kb.button(text="📚 Виды травм",          callback_data="m_injuries")
    kb.button(text="🏃 Разминка с таймером", callback_data="m_warmup")
    kb.button(text="🆘 Первая помощь",       callback_data="m_firstaid")
    kb.button(text="⚠️ Тест безопасности",  callback_data="m_test")
    kb.button(text="📋 Правила",             callback_data="m_rules")
    kb.button(text="🩹 Реабилитация",        callback_data="m_rehab")
    kb.button(text="🍌 Питание спортсмена",  callback_data="m_nutrition")
    kb.button(text="💡 Факт дня",            callback_data="m_fact")
    kb.button(text="🔔 Напоминания",         callback_data="m_reminder")
    kb.button(text="🏅 Мой профиль",         callback_data="m_profile")
    kb.adjust(2, 2, 2, 2, 2)
    return kb.as_markup()

def kb_back_main():
    """Просто кнопка 'В главное меню'."""
    kb = InlineKeyboardBuilder()
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    return kb.as_markup()

def kb_back_and_main(back_cb: str, skip_back_if_same: bool = False):
    """Кнопки 'Назад' + 'В главное меню'."""
    kb = InlineKeyboardBuilder()
    if not skip_back_if_same:
        kb.button(text="◀️ Назад", callback_data=back_cb)
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    kb.adjust(2 if not skip_back_if_same else 1)
    return kb.as_markup()

def kb_injuries_list(back_cb: str):
    kb = InlineKeyboardBuilder()
    for k, v in INJURIES.items():
        kb.button(text=v["name"], callback_data=f"inj_{k}_from_{back_cb}")
    kb.button(text="◀️ Назад",          callback_data=back_cb)
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    kb.adjust(2)
    return kb.as_markup()

def kb_warmup_sports():
    kb = InlineKeyboardBuilder()
    for k, v in WARMUP_SPORTS.items():
        kb.button(text=v["name"], callback_data=f"wu_{k}")
    kb.button(text="◀️ Назад",          callback_data="m_warmup")
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    kb.adjust(2)
    return kb.as_markup()

def kb_warmup_step(sport_key: str, step_idx: int, total: int):
    kb = InlineKeyboardBuilder()
    if step_idx < total - 1:
        kb.button(text="➡️ Следующее упражнение",
                  callback_data=f"wustep_{sport_key}_{step_idx + 1}")
    else:
        kb.button(text="✅ Завершить разминку!",
                  callback_data=f"wudone_{sport_key}")
    kb.button(text="❌ Прервать",         callback_data="m_warmup")
    kb.button(text="🏠 В главное меню",  callback_data="m_main")
    kb.adjust(1, 2)
    return kb.as_markup()

def kb_nutrition_list():
    kb = InlineKeyboardBuilder()
    for k, v in NUTRITION.items():
        kb.button(text=v["name"], callback_data=f"nutr_{k}")
    kb.button(text="◀️ Назад",          callback_data="m_nutrition")
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    kb.adjust(2)
    return kb.as_markup()

def kb_test_options(q_idx: int):
    kb = InlineKeyboardBuilder()
    for text, score in TEST_QUESTIONS[q_idx]["opts"]:
        kb.button(text=text, callback_data=f"ta_{q_idx}_{score}")
    kb.button(text="❌ Отменить тест",   callback_data="m_main")
    kb.adjust(1)
    return kb.as_markup()

def kb_after_test():
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Пройти снова",       callback_data="m_test")
    kb.button(text="📋 Правила безопасности", callback_data="m_rules")
    kb.button(text="🏠 В главное меню",     callback_data="m_main")
    kb.adjust(1)
    return kb.as_markup()

# ── Напоминания: выбор часа ──────────────────────
def kb_reminder_hours():
    kb = InlineKeyboardBuilder()
    for h in range(7, 24):
        kb.button(text=f"{h:02d}:__", callback_data=f"remh_{h}")
    kb.button(text="◀️ Назад",          callback_data="m_reminder")
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    kb.adjust(4)
    return kb.as_markup()

def kb_reminder_minutes(hour: int):
    kb = InlineKeyboardBuilder()
    for m in [0, 15, 30, 45]:
        kb.button(text=f"{hour:02d}:{m:02d}", callback_data=f"remm_{hour}_{m}")
    kb.button(text="◀️ Назад (выбор часа)", callback_data="rem_pick_hour")
    kb.button(text="🏠 В главное меню",     callback_data="m_main")
    kb.adjust(4, 2)
    return kb.as_markup()

def kb_reminder_menu(uid: int):
    r = reminders.get(uid)
    kb = InlineKeyboardBuilder()
    if r and r["active"]:
        kb.button(text="✏️ Изменить время",  callback_data="rem_pick_hour")
        kb.button(text="🔕 Отключить",       callback_data="rem_off")
    else:
        kb.button(text="⏰ Установить напоминание", callback_data="rem_pick_hour")
    kb.button(text="◀️ Назад",          callback_data="m_reminder")
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    kb.adjust(1, 2)
    return kb.as_markup()

# ══════════════════════════════════════════════════
#  ХЭНДЛЕРЫ: СТАРТ + МЕНЮ
# ══════════════════════════════════════════════════

@dp.message(CommandStart())
async def cmd_start(message: Message):
    uid = message.from_user.id
    u = get_user(uid)
    name = message.from_user.first_name or "спортсмен"
    if not u["name"]:
        u["name"] = name
    add_score(uid, 5, "start")
    await message.answer(
        f"👋 Привет, <b>{name}</b>!\n\n"
        f"Я бот по <b>профилактике спортивных травм у подростков</b>.\n\n"
        f"Здесь ты найдёшь:\n"
        f"🏃 Разминку с таймером под твой вид спорта\n"
        f"📚 Информацию о травмах и первой помощи\n"
        f"⚠️ Тест — насколько ты в безопасности\n"
        f"🍌 Советы по питанию для спортсменов\n"
        f"💡 Интересные факты о спорте и здоровье\n"
        f"🏅 Систему достижений за активность\n\n"
        f"Выбирай раздел 👇",
        reply_markup=kb_main(),
        parse_mode="HTML"
    )

@dp.message(Command("menu"))
async def cmd_menu(message: Message):
    await message.answer("Главное меню 👇", reply_markup=kb_main())

@dp.callback_query(F.data == "m_main")
async def cb_main(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Главное меню 👇", reply_markup=kb_main())

# ══════════════════════════════════════════════════
#  ТРАВМЫ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_injuries")
async def cb_injuries(callback: CallbackQuery):
    add_score(callback.from_user.id, 2, "injuries")
    await callback.message.edit_text(
        "📚 <b>Виды травм</b>\n\nВыбери тип — узнаешь симптомы и что делать:",
        reply_markup=kb_injuries_list("m_injuries"),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("inj_"))
async def cb_injury_detail(callback: CallbackQuery):
    parts = callback.data.split("_from_")
    key  = parts[0][4:]
    back = parts[1] if len(parts) > 1 else "m_injuries"
    inj  = INJURIES.get(key)
    if not inj:
        return
    
    # Проверяем — не тот же ли это раздел?
    current_text = callback.message.text if callback.message.text else ""
    if inj["desc"] in current_text:
        await callback.answer("Вы уже в этом разделе")
        return
    
    add_score(callback.from_user.id, 3, f"inj_{key}")
    await callback.message.edit_text(
        inj["desc"],
        reply_markup=kb_back_and_main(back),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  ПЕРВАЯ ПОМОЩЬ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_firstaid")
async def cb_firstaid(callback: CallbackQuery):
    add_score(callback.from_user.id, 2, "firstaid")
    await callback.message.edit_text(
        "🆘 <b>Первая помощь</b>\n\nПри какой травме нужна помощь?",
        reply_markup=kb_injuries_list("m_firstaid"),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  РАЗМИНКА С ТАЙМЕРОМ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_warmup")
async def cb_warmup(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    
    # Проверка — не в разделе ли разминки уже?
    if "Разминка с таймером" in (callback.message.text or ""):
        await callback.answer("Вы уже в разделе разминки")
        return
    
    add_score(callback.from_user.id, 2, "warmup")
    await callback.message.edit_text(
        "🏃 <b>Разминка с таймером</b>\n\nВыбери свой вид спорта:",
        reply_markup=kb_warmup_sports(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("wu_"))
async def cb_warmup_start(callback: CallbackQuery, state: FSMContext):
    key   = callback.data[3:]
    sport = WARMUP_SPORTS.get(key)
    if not sport:
        return
    await state.set_state(WarmupStates.running)
    total = len(sport["steps"])
    name, secs = sport["steps"][0]
    await callback.message.edit_text(
        f"🏃 <b>Разминка: {sport['name']}</b>\n\n"
        f"{'⚪' * total}\n"
        f"Упражнение <b>1 из {total}</b>\n\n"
        f"<b>{name}</b>\n"
        f"⏱ Время: {fmt_time(secs)}\n\n"
        f"Выполни и нажми «Следующее»",
        reply_markup=kb_warmup_step(key, 0, total),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("wustep_"))
async def cb_warmup_step_handler(callback: CallbackQuery):
    _, key, idx_str = callback.data.split("_", 2)
    step_idx = int(idx_str)
    sport = WARMUP_SPORTS.get(key)
    if not sport:
        return
    total = len(sport["steps"])
    name, secs = sport["steps"][step_idx]
    bar = progress_bar(step_idx, total)
    await callback.message.edit_text(
        f"🏃 <b>Разминка: {sport['name']}</b>\n\n"
        f"{bar}\n"
        f"Упражнение <b>{step_idx + 1} из {total}</b>\n\n"
        f"<b>{name}</b>\n"
        f"⏱ Время: {fmt_time(secs)}\n\n"
        f"Выполни и нажми «Следующее»",
        reply_markup=kb_warmup_step(key, step_idx, total),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("wudone_"))
async def cb_warmup_done(callback: CallbackQuery, state: FSMContext):
    key   = callback.data[7:]
    sport = WARMUP_SPORTS.get(key)
    uid   = callback.from_user.id
    u     = get_user(uid)
    u["warmups_done"] += 1
    new_badges = add_score(uid, 10, "warmup_done")
    await state.clear()
    total = len(sport["steps"])
    badge_text = f"\n\n🎉 Новые достижения: {' '.join(new_badges)}" if new_badges else ""
    await callback.message.edit_text(
        f"{'🟢' * total}\n\n"
        f"✅ <b>Разминка завершена!</b>\n\n"
        f"Отличная работа! Ты прошёл полную разминку для {sport['name']}.\n\n"
        f"💡 <b>Совет:</b> {sport['tip']}"
        f"{badge_text}\n\n"
        f"⭐ +10 очков к профилю!",
        reply_markup=kb_back_and_main("m_warmup"),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  ТЕСТ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_test")
async def cb_test_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(TestStates.answering)
    await state.update_data(score=0, q=0)
    add_score(callback.from_user.id, 2, "test")
    total = len(TEST_QUESTIONS)
    q = TEST_QUESTIONS[0]
    await callback.message.edit_text(
        f"⚠️ <b>Тест: насколько ты в безопасности?</b>\n\n"
        f"{'⚪' * total}\n"
        f"Вопрос <b>1 из {total}</b>:\n\n<b>{q['q']}</b>",
        reply_markup=kb_test_options(0),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("ta_"))
async def cb_test_answer(callback: CallbackQuery, state: FSMContext):
    _, q_str, s_str = callback.data.split("_")
    q_idx      = int(q_str)
    score_add  = int(s_str)
    data       = await state.get_data()
    total_score = data.get("score", 0) + score_add
    next_q     = q_idx + 1
    total      = len(TEST_QUESTIONS)

    if next_q < total:
        await state.update_data(score=total_score, q=next_q)
        q   = TEST_QUESTIONS[next_q]
        bar = "🟢" * next_q + "🔵" + "⚪" * (total - next_q - 1)
        await callback.message.edit_text(
            f"⚠️ <b>Тест: насколько ты в безопасности?</b>\n\n"
            f"{bar}\n"
            f"Вопрос <b>{next_q + 1} из {total}</b>:\n\n<b>{q['q']}</b>",
            reply_markup=kb_test_options(next_q),
            parse_mode="HTML"
        )
    else:
        await state.clear()
        uid = callback.from_user.id
        u   = get_user(uid)
        u["tests_done"] += 1
        max_score  = total * 3
        pct        = total_score / max_score
        new_badges = add_score(uid, 15, "test_done")

        if pct >= 0.85:
            emoji, title = "🟢", "Отлично!"
            text   = "Ты очень ответственно подходишь к безопасности. Так держать!"
            advice = "Поделись ботом с друзьями — помоги им тоже избежать травм 💪"
        elif pct >= 0.65:
            emoji, title = "🟡", "Хорошо, но есть над чем работать"
            text   = "Ты знаешь основы, но некоторые правила нарушаешь."
            advice = "Загляни в раздел «Правила» и начни делать разминку перед каждой тренировкой."
        elif pct >= 0.40:
            emoji, title = "🟠", "Средний уровень безопасности"
            text   = "Ты подвергаешь себя риску. Нужно пересмотреть привычки."
            advice = "Начни с малого: разминка + вода каждые 20 минут."
        else:
            emoji, title = "🔴", "Высокий риск травм!"
            text   = "Ты пренебрегаешь важными правилами."
            advice = "Изучи все разделы бота — особенно разминку и правила!"

        badge_text = f"\n\n🎉 Новые достижения: {' '.join(new_badges)}" if new_badges else ""
        await callback.message.edit_text(
            f"{emoji} <b>Результат теста</b>\n\n"
            f"<b>{total_score} из {max_score} баллов</b>\n\n"
            f"<b>{title}</b>\n{text}\n\n"
            f"💡 <b>Совет:</b> {advice}"
            f"{badge_text}\n\n⭐ +15 очков к профилю!",
            reply_markup=kb_after_test(),
            parse_mode="HTML"
        )

# ══════════════════════════════════════════════════
#  ПРАВИЛА
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_rules")
async def cb_rules(callback: CallbackQuery):
    add_score(callback.from_user.id, 3, "rules")
    await callback.message.edit_text(
        SAFETY_RULES,
        reply_markup=kb_back_main(),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  РЕАБИЛИТАЦИЯ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_rehab")
async def cb_rehab(callback: CallbackQuery):
    add_score(callback.from_user.id, 3, "rehab")
    await callback.message.edit_text(
        REHAB,
        reply_markup=kb_back_main(),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  ПИТАНИЕ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_nutrition")
async def cb_nutrition(callback: CallbackQuery):
    # Проверка — не в разделе ли питания уже?
    if "Питание спортсмена" in (callback.message.text or ""):
        await callback.answer("Вы уже в разделе питания")
        return
    
    add_score(callback.from_user.id, 2, "nutrition")
    await callback.message.edit_text(
        "🍌 <b>Питание спортсмена</b>\n\nПравильное питание — часть профилактики травм! Выбери раздел:",
        reply_markup=kb_nutrition_list(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("nutr_"))
async def cb_nutrition_item(callback: CallbackQuery):
    key  = callback.data[5:]
    item = NUTRITION.get(key)
    if not item:
        return
    
    # Проверка — не тот же ли это пункт?
    if item["text"] in (callback.message.text or ""):
        await callback.answer("Вы уже просматриваете этот раздел")
        return
    
    add_score(callback.from_user.id, 2, f"nutr_{key}")
    await callback.message.edit_text(
        item["text"],
        reply_markup=kb_back_and_main("m_nutrition"),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  ФАКТ ДНЯ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_fact")
async def cb_fact(callback: CallbackQuery):
    add_score(callback.from_user.id, 2, "fact")
    fact = random.choice(FACTS)
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Ещё факт",        callback_data="m_fact")
    kb.button(text="🏠 В главное меню",  callback_data="m_main")
    kb.adjust(2)
    await callback.message.edit_text(
        f"💡 <b>Знаешь ли ты?</b>\n\n{fact}",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  НАПОМИНАНИЯ — кнопочный выбор времени
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_reminder")
async def cb_reminder_menu(callback: CallbackQuery):
    uid = callback.from_user.id
    r   = reminders.get(uid)
    if r and r["active"]:
        status = f"✅ Напоминание активно\n⏰ Каждый день в <b>{r['hour']:02d}:{r['minute']:02d}</b>"
    else:
        status = "❌ Напоминание не установлено"
    await callback.message.edit_text(
        f"🔔 <b>Напоминания о тренировке</b>\n\n"
        f"{status}\n\n"
        f"Каждый день в выбранное время я буду присылать напоминание "
        f"о тренировке с мотивацией и кнопкой «Открыть разминку».",
        reply_markup=kb_reminder_menu(uid),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "rem_pick_hour")
async def cb_reminder_pick_hour(callback: CallbackQuery):
    await callback.message.edit_text(
        "⏰ <b>Выбери час напоминания</b>\n\n"
        "Доступное время: с 7:00 до 23:00",
        reply_markup=kb_reminder_hours(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("remh_"))
async def cb_reminder_pick_minute(callback: CallbackQuery):
    hour = int(callback.data[5:])
    await callback.message.edit_text(
        f"⏰ <b>Выбери минуты для {hour:02d}:__</b>",
        reply_markup=kb_reminder_minutes(hour),
        parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("remm_"))
async def cb_reminder_save(callback: CallbackQuery):
    _, h_str, m_str = callback.data.split("_")
    hour   = int(h_str)
    minute = int(m_str)
    uid    = callback.from_user.id
    reminders[uid] = {"hour": hour, "minute": minute, "active": True}
    add_score(uid, 5, "reminder")
    await callback.message.edit_text(
        f"✅ <b>Напоминание установлено!</b>\n\n"
        f"⏰ Каждый день в <b>{hour:02d}:{minute:02d}</b> я буду напоминать тебе о тренировке.\n\n"
        f"Ты можешь изменить или отключить его в разделе 🔔 Напоминания.",
        reply_markup=kb_back_and_main("m_reminder"),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "rem_off")
async def cb_reminder_off(callback: CallbackQuery):
    uid = callback.from_user.id
    if uid in reminders:
        reminders[uid]["active"] = False
    await callback.message.edit_text(
        "🔕 <b>Напоминание отключено</b>\n\n"
        "Ты всегда можешь включить его снова в разделе 🔔 Напоминания.",
        reply_markup=kb_back_and_main("m_reminder"),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  ПРОФИЛЬ
# ══════════════════════════════════════════════════

@dp.callback_query(F.data == "m_profile")
async def cb_profile(callback: CallbackQuery):
    uid   = callback.from_user.id
    u     = get_user(uid)
    score = u["score"]
    if score < 20:   level = "🌱 Новичок"
    elif score < 60: level = "⚡ Активный"
    elif score < 120:level = "🔥 Опытный"
    else:            level = "🏆 Эксперт"
    badges_text = "\n".join(u["badges"]) if u["badges"] else "Пока нет достижений"
    kb = InlineKeyboardBuilder()
    kb.button(text="🏅 Все достижения",  callback_data="m_badges")
    kb.button(text="🏠 В главное меню", callback_data="m_main")
    kb.adjust(1)
    await callback.message.edit_text(
        f"👤 <b>Мой профиль</b>\n\n"
        f"Имя: <b>{u['name']}</b>\n"
        f"В боте с: {u['joined']}\n\n"
        f"⭐ Очки: <b>{score}</b>\n"
        f"📊 Уровень: <b>{level}</b>\n"
        f"📚 Изучено разделов: <b>{len(u['sections_visited'])}</b>\n"
        f"⚠️ Тестов пройдено: <b>{u['tests_done']}</b>\n"
        f"🏃 Разминок завершено: <b>{u['warmups_done']}</b>\n\n"
        f"🏅 Мои достижения:\n{badges_text}",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "m_badges")
async def cb_badges(callback: CallbackQuery):
    ALL_BADGES = [
        ("Новичок",       "🌱 Новичок",       "Набери 10 очков"),
        ("Активный",      "⚡ Активный",       "Набери 50 очков"),
        ("Про",           "🔥 Про",            "Набери 100 очков"),
        ("Тестировщик",   "🧠 Тестировщик",    "Пройди тест"),
        ("Разминщик",     "🏃 Разминщик",      "Заверши 3 разминки"),
        ("Исследователь", "📚 Исследователь",  "Изучи 5 разделов"),
        ("Эксперт",       "🏆 Эксперт",        "Изучи 8+ разделов"),
    ]
    earned = get_user(callback.from_user.id)["badges"]
    lines  = []
    for key, label, cond in ALL_BADGES:
        if any(key in b for b in earned):
            lines.append(f"✅ {label}")
        else:
            lines.append(f"🔒 {label} — <i>{cond}</i>")
    await callback.message.edit_text(
        "🏅 <b>Все достижения</b>\n\n" + "\n".join(lines),
        reply_markup=kb_back_and_main("m_profile"),
        parse_mode="HTML"
    )

# ══════════════════════════════════════════════════
#  ФОНОВАЯ ЗАДАЧА — НАПОМИНАНИЯ
# ══════════════════════════════════════════════════

async def reminder_loop():
    while True:
        now = datetime.now()
        for uid, r in list(reminders.items()):
            if r["active"] and r["hour"] == now.hour and r["minute"] == now.minute:
                try:
                    msg = random.choice(REMINDER_MESSAGES)
                    kb  = InlineKeyboardBuilder()
                    kb.button(text="🏃 Открыть разминку", callback_data="m_warmup")
                    kb.button(text="💡 Факт дня",         callback_data="m_fact")
                    kb.button(text="🏠 В меню",           callback_data="m_main")
                    kb.adjust(2, 1)
                    await bot.send_message(
                        uid, msg + "\n\n👇 Нажми чтобы открыть бота!",
                        reply_markup=kb.as_markup()
                    )
                except Exception:
                    pass
        await asyncio.sleep(60)

# ══════════════════════════════════════════════════
#  ЗАПУСК
# ══════════════════════════════════════════════════

async def main():
    print("🤖 Бот запущен! Нажми Ctrl+C для остановки.")
    asyncio.create_task(reminder_loop())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())