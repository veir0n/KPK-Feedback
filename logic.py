import re
import csv
import io

RULES = {
    "Гарантия": "гарант рекламац",
    "Сервис": "неисправ ремонт полом слом неисправн протек неисправност перегрев",
    "Бухгалтерия": "счет акт оплат накладн",
    "Доставка": "достав отгруз перевоз транспортиров",
    "Продажи": "цен стоимост купи коммерческ заказ приобрест прайс",
}
CATEGORIES = [*RULES, "Прочее"]
STATES = ["Новое", "В работе", "Закрыто"]
FIELDS = ("name", "email", "phone", "subject", "body")


def classify(text):
    words = re.findall(r"[а-я]+", text.lower().replace("ё", "е"))
    for category, roots in RULES.items():
        if any(word.startswith(tuple(roots.split())) for word in words):
            return category
    return "Прочее"


def validate(data):
    for key, limit in zip(FIELDS, (100, 160, 25, 150, 3000)):
        if key != "phone" and not data[key]:
            return "Заполните все обязательные поля."
        if len(data[key]) > limit or "\x00" in data[key]:
            return "Проверьте длину и содержимое полей."
    if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", data["email"]):
        return "Проверьте адрес электронной почты."
    phone = data["phone"]
    if phone and not re.fullmatch(r"(?:\+7|8)[0-9]{10}", re.sub(r"[() -]", "", phone)):
        return "Укажите российский номер с +7 или 8 и десятью цифрами."


def export(rows):
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter=";")
    writer.writerow(["№", "Дата", "Имя", "Почта", "Телефон", "Тема", "Сообщение", "Категория", "Статус"])
    for row in rows:
        writer.writerow(["'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
                         for s in map(str, row)])
    return stream.getvalue().encode("utf-8-sig")
