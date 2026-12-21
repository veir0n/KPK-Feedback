import pytest
from app import create_app
from logic import classify, validate, export

DATA = dict(name="Тест", email="test@example.org", phone="", subject="Цена котла", body="Хочу купить котёл")


@pytest.mark.parametrize("text,expected", [
    ("Стоимость котла", "Продажи"), ("отгрузка заказа", "Доставка"),
    ("Ремонт по гарантии", "Гарантия"), ("СЧЁТ", "Бухгалтерия"),
    ("ремонт котла", "Сервис"), ("Сотрудничество", "Прочее")])
def test_category(text, expected):
    assert classify(text) == expected


@pytest.mark.parametrize("key,value", [("name", ""), ("body", ""), ("phone", "899"), ("email", "a@b"), ("subject","")])
def test_fields(key, value):
    assert validate({**DATA, key:value})


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "test.sqlite", "test")
    app.testing = True
    c = app.test_client()
    assert c.get("/").status_code == 200
    return c


def send(c, url="/", **kw):
    with c.session_transaction() as s:
        token = s["token"]
    return c.post(url, data=dict(token=token, **(kw or DATA)), follow_redirects=True)


def test_limit(client):
    for _ in range(3):
        assert send(client).status_code == 200
    assert send(client).status_code == 429


def test_access(client):
    for url in ("/desk", "/export"):
        assert client.get(url).location == "/login"
    assert client.post("/", data=DATA).status_code == 400
    assert send(client, "/login", password="no").status_code == 403
    assert "Вход для сотрудников" in send(client,"/change/1",status="Закрыто").text


def test_workflow(client):
    assert "Продажи" in send(client).text
    send(client, **{**DATA, "subject":"Доставка", "body":"<script>test</script>"})
    page = send(client, "/login", password="test")
    assert "&lt;script&gt;" in page.text
    assert "Цена котла" not in client.get("/desk?category=Доставка").text
    assert "Цена котла" in client.get("/desk?q=КОТЛА").text
    assert send(client, "/change/1", category="Прочее", status="Закрыто").status_code == 200
    csv = client.get("/export?status=Закрыто").data.decode("utf-8-sig")
    assert "Цена котла" in csv and "Прочее" in csv and "Доставка" not in csv
    send(client, "/logout", x="1")
    assert client.get("/desk").status_code == 302


def test_csv():
    assert "'=1" in export([["=1"]]).decode("utf-8-sig")

def test_restart(tmp_path):
    path = tmp_path / "restart.sqlite"
    c = create_app(path, "first").test_client()
    c.get("/")
    send(c)
    other = create_app(path, "second").test_client()
    other.get("/")
    assert "Цена котла" in send(other, "/login", password="second").text

@pytest.mark.parametrize("text,expected", [
    ("Сколько стоит котёл КВм-1,6?", "Продажи"),
    ("Возможна ли доставка экономайзера в Барнаул?", "Доставка"),
    ("Необходим ремонт системы топливоподачи", "Сервис"),
    ("Котёл вышел из строя в течение гарантийного срока", "Гарантия"),
    ("Необходимо получить счёт на оплату оборудования", "Бухгалтерия"),
    ("Не работает конвейер", "Сервис"),
    ("Подбор модульной котельной", "Продажи")])
def test_kpk(text, expected):
    assert classify(text) == expected


def test_equipment(client):
    assert send(client, **DATA, equipment="invalid").status_code == 422
    send(client, **DATA, equipment="Водогрейные котлы")
    send(client, "/login", password="test")
    assert "Цена котла" in client.get("/desk?equipment=Водогрейные+котлы").text
    assert "Цена котла" not in client.get("/desk?equipment=Экономайзеры").text
    assert "Водогрейные котлы" in client.get("/export").data.decode("utf-8-sig")
