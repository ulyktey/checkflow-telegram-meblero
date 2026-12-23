"""Private Telegram receipt intake; the channel remains the only receipt source."""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import time
import traceback
import urllib.error
import urllib.request
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import text
from shared.audit import engine
from shared.project_store import create_project, normalize_project_label, ProjectStoreError
from shared.project_totals import list_project_summaries

log = logging.getLogger("receipt_bot")
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL = os.environ.get("TELEGRAM_BOT_CHANNEL_ID", "").strip()
ALLOWED = {int(x.strip()) for x in os.environ.get("TELEGRAM_BOT_ALLOWED_USER_IDS", "").split(",") if x.strip()}


class TelegramApiError(RuntimeError):
    def __init__(self, description):
        super().__init__("Telegram rejected request")
        self.description = description


def api(method, **params):
    data = json.dumps(params, ensure_ascii=False).encode()
    request = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{method}", data=data,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            description = json.load(exc).get("description", "")
        except (ValueError, OSError):
            description = ""
        raise TelegramApiError(description) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError("Telegram request failed") from exc
    if not result.get("ok"):
        raise TelegramApiError(result.get("description", ""))
    return result["result"]


def load(uid):
    with engine.connect() as db:
        return db.execute(text("SELECT state FROM bot_sessions WHERE user_id=:id"), {"id": uid}).scalar() or {}


def save(uid, state):
    with engine.begin() as db:
        db.execute(text("""INSERT INTO bot_sessions(user_id,state) VALUES (:id,CAST(:state AS jsonb))
          ON CONFLICT(user_id) DO UPDATE SET state=EXCLUDED.state,updated_at=now()"""),
                   {"id": uid, "state": json.dumps(state, ensure_ascii=False)})


def rows(statement, **params):
    with engine.connect() as db:
        return list(db.execute(text(statement), params).mappings())


def button(label, action, state):
    return {"text": label, "callback_data": f"{state['nonce']}:{action}"}


def send(uid, message, buttons=None):
    params = {"chat_id": uid, "text": message}
    if buttons:
        params["reply_markup"] = {"inline_keyboard": buttons}
    return api("sendMessage", **params)


def update_photo_prompt(uid, state):
    message = f"Отримано фото: {len(state['photos'])}. Можете додати ще."
    buttons = [[button("✅ Усі фото додано", "done", state)],
               [button("❌ Скасувати", "cancel", state)]]
    prompt_id = state.get("photo_prompt_id")
    if prompt_id:
        try:
            api("editMessageText", chat_id=uid, message_id=prompt_id, text=message,
                reply_markup={"inline_keyboard": buttons})
            return
        except TelegramApiError as exc:
            description = exc.description.lower()
            if "message is not modified" in description:
                return
            if "message to edit not found" not in description and "message can't be edited" not in description:
                raise
    result = send(uid, message, buttons)
    state["photo_prompt_id"] = result["message_id"]
    save(uid, state)


def object_menu(uid, state, archived=False, page=0, search=""):
    projects_list = rows("""SELECT id,name FROM projects WHERE is_archived=:archived
                            AND name ILIKE :query ORDER BY name,id LIMIT 9 OFFSET :offset""",
                         archived=archived, query=f"%{search}%", offset=page * 8)
    state.update(step="object_list", object_archived=archived, object_page=page, object_search=search)
    save(uid, state)
    buttons = [[button(p["name"], f"obj{p['id']}", state)] for p in projects_list[:8]]
    nav = []
    if page: nav.append(button("⬅️ Назад", f"op{page-1}", state))
    if len(projects_list) > 8: nav.append(button("Далі ➡️", f"op{page+1}", state))
    if nav: buttons.append(nav)
    buttons.append([button("🔎 Пошук", "osearch", state),
                    button("📂 Активні" if archived else "📦 Архів", "otoggle", state)])
    buttons.append([button("Закрити", "oclose", state)])
    title = "Архівні об’єкти" if archived else "Активні об’єкти"
    send(uid, f"{title}:" + ("\nОб’єктів не знайдено." if not projects_list else ""), buttons)


MONTH_NAMES = ("січень", "лютий", "березень", "квітень", "травень", "червень",
               "липень", "серпень", "вересень", "жовтень", "листопад", "грудень")


def month_menu(uid, state, page=0, today=None):
    today = today or datetime.now(ZoneInfo("Europe/Kyiv")).date()
    page = max(0, min(page, 99))
    month_index = today.year * 12 + today.month - 1
    buttons = []
    for row in range(6):
        choices = []
        for col in range(2):
            index = month_index - page * 12 - row * 2 - col
            year, month0 = divmod(index, 12)
            month = month0 + 1
            choices.append(button(f"{MONTH_NAMES[month0].capitalize()} {year}", f"om{year:04d}{month:02d}", state))
        buttons.append(choices)
    nav = []
    if page > 0: nav.append(button("⬅️ Новіші", f"omp{page-1}", state))
    if page < 99: nav.append(button("Старіші ➡️", f"omp{page+1}", state))
    if nav: buttons.append(nav)
    buttons.append([button("За весь час", "oall", state), button("⬅️ До об’єкта", "omback", state)])
    state.update(step="object_months", month_page=page)
    save(uid, state)
    send(uid, "Оберіть місяць:", buttons)


def object_detail(uid, state, project_id, period=None):
    found = rows("SELECT id,name,is_archived,normalized_name FROM projects WHERE id=:id", id=project_id)
    if not found:
        send(uid, "Об’єкт більше не існує.")
        object_menu(uid, state, state.get("object_archived", False)); return
    project = found[0]
    filters = {"include_archived": True}
    period_label = "за весь час"
    if period:
        year, month = period
        filters.update(date_from=date(year, month, 1), date_to=date(year, month, monthrange(year, month)[1]))
        period_label = f"за {MONTH_NAMES[month-1]} {year}"
    summaries = list_project_summaries(**filters)
    summary_data = next((item for item in summaries if item["project_id"] == project_id), None)
    totals = []
    if summary_data:
        for item in summary_data["totals_by_currency"]:
            total = Decimal(item["confirmed_paid"]) + Decimal(item["payment_unverified"])
            totals.append(f"{total:.2f} {item['currency']}")
        counts = summary_data["counts"]
        count = counts["confirmed_paid"] + counts["payment_unverified"]
    else:
        count = 0
    state.update(step="object_detail", object_id=project_id)
    save(uid, state)
    buttons = []
    buttons.append([button("📅 Обрати місяць", "omonths", state)])
    if period:
        buttons.append([button("За весь час", "oall", state)])
    if project["normalized_name"] != "загальні":
        buttons.append([button("♻️ Відновити" if project["is_archived"] else "📦 Архівувати", "oask", state)])
    buttons.append([button("⬅️ До списку", "olist", state)])
    status = "архівний" if project["is_archived"] else "активний"
    send(uid, f"📍 {project['name']}\nСтатус: {status}\nПеріод: {period_label}\nПідтверджені витрати: {', '.join(totals) if totals else 'немає'}\n"
              f"Підтверджених чеків: {count}\n\nВраховано оплачені та з неперевіреною оплатою. "
              "Дата — з чека, а якщо її немає — дата повідомлення. Нові чеки з’являться після імпорту та обробки.", buttons)


def change_object_archive(uid, project_id, archived):
    with engine.begin() as db:
        project = db.execute(text("SELECT id,name,normalized_name,is_archived FROM projects WHERE id=:id FOR UPDATE"),
                             {"id": project_id}).mappings().first()
        if not project:
            return "missing"
        if project["normalized_name"] == "загальні":
            return "protected"
        if project["is_archived"] == archived:
            return "unchanged"
        if not archived:
            conflict = db.execute(text("SELECT 1 FROM projects WHERE normalized_name=:name AND NOT is_archived AND id<>:id"),
                                  {"name": project["normalized_name"], "id": project_id}).first()
            if conflict:
                return "conflict"
        db.execute(text("""UPDATE projects SET is_archived=:archived,
                           archived_at=CASE WHEN :archived THEN now() ELSE NULL END,
                           updated_at=now() WHERE id=:id"""), {"archived": archived, "id": project_id})
        db.execute(text("INSERT INTO bot_project_events(user_id,project_id,action) VALUES (:user,:project,:action)"),
                   {"user": uid, "project": project_id, "action": "archive" if archived else "restore"})
    return "changed"


def projects(uid, state, page=0, search=""):
    projects_list = rows("""SELECT id,name FROM projects WHERE NOT is_archived
                            AND normalized_name NOT IN ('загальні', 'офіс') AND name ILIKE :query
                            ORDER BY name,id LIMIT 9 OFFSET :offset""", query=f"%{search}%", offset=page * 8)
    state.update(step="project", search=search, page=page)
    save(uid, state)
    buttons = [[button(p["name"], f"p{p['id']}", state)] for p in projects_list[:8]]
    nav = []
    if page: nav.append(button("⬅️ Назад", f"page{page-1}", state))
    if len(projects_list) > 8: nav.append(button("Далі ➡️", f"page{page+1}", state))
    if nav: buttons.append(nav)
    buttons += [[button("🔎 Пошук", "search", state), button("➕ Новий об’єкт", "new", state)],
                [button("📁 Загальні витрати", "general", state), button("🏢 Офіс", "office", state)],
                [button("❌ Скасувати", "cancel", state)]]
    send(uid, "Оберіть об’єкт:", buttons)


def sync_project_labels(project_id):
    """Include labels imported since the initial history migration."""
    with engine.begin() as db:
        db.execute(text("""INSERT INTO bot_labels (name, normalized_name)
                           SELECT min(name), normalized_name FROM bot_historical_project_labels
                           WHERE project_id=:project_id GROUP BY normalized_name
                           ON CONFLICT (normalized_name) DO NOTHING"""), {"project_id": project_id})
        db.execute(text("""INSERT INTO bot_project_labels (project_id, label_id)
                           SELECT DISTINCT h.project_id, l.id FROM bot_historical_project_labels h
                           JOIN bot_labels l ON l.normalized_name=h.normalized_name
                           WHERE h.project_id=:project_id ON CONFLICT (project_id,label_id) DO NOTHING"""),
                   {"project_id": project_id})


def remember_project_labels(project_id, names):
    if not names:
        return
    with engine.begin() as db:
        db.execute(text("""INSERT INTO bot_project_labels (project_id,label_id)
                           SELECT :project_id,id FROM bot_labels
                           WHERE normalized_name = ANY(CAST(:names AS TEXT[]))
                           ON CONFLICT (project_id,label_id) DO NOTHING"""),
                   {"project_id": project_id, "names": [name.strip().lower() for name in names]})


def labels(uid, state, page=0, scope=None):
    scope = scope or state.get("label_scope", "project")
    if scope == "project":
        sync_project_labels(state["project_id"])
        available = rows("""SELECT l.id,l.name FROM bot_labels l
                            JOIN bot_project_labels pl ON pl.label_id=l.id
                            WHERE pl.project_id=:project_id ORDER BY l.name,l.id LIMIT 9 OFFSET :offset""",
                         project_id=state["project_id"], offset=page*8)
    else:
        available = rows("SELECT id,name FROM bot_labels ORDER BY name,id LIMIT 9 OFFSET :offset", offset=page*8)
    state.update(step="labels", label_page=page, label_scope=scope)
    save(uid, state)
    selected = state.get("labels", [])
    buttons = [[button(("✅ " if x["name"] in selected else "") + x["name"], f"l{x['id']}", state)] for x in available[:8]]
    nav = []
    if page: nav.append(button("⬅️ Назад", f"lp{page-1}", state))
    if len(available) > 8: nav.append(button("Далі ➡️", f"lp{page+1}", state))
    if nav: buttons.append(nav)
    buttons += [[button("📋 Усі лейбли" if scope == "project" else "📍 Лейбли об’єкта",
                        "lglobal" if scope == "project" else "lproject", state)],
                [button("➕ Новий лейбл", "newlabel", state)], [button("Готово / пропустити", "ready", state)]]
    title = "Лейбли цього об’єкта" if scope == "project" else "Усі лейбли"
    chosen = ", ".join(selected) if selected else "немає"
    send(uid, f"{title}:" + ("\nПоки немає лейблів." if not available else "") + f"\nОбрано: {chosen}", buttons)


def summary(uid, state):
    state["step"] = "confirm"
    save(uid, state)
    content = f"Фото: {len(state['photos'])}" if state.get("photos") else f"Текст: {state.get('body', '')}"
    send(uid, f"{content}\nОб’єкт: {state['project_name']}\nЛейбли: {', '.join(state.get('labels', [])) or 'немає'}\n\nУсе правильно?",
         [[button("✅ Опублікувати", "publish", state)], [button("✏️ Змінити об’єкт", "choose", state), button("🏷 Лейбли", "labels", state)], [button("❌ Скасувати", "cancel", state)]])


def publish(uid, state):
    project = rows("SELECT name FROM projects WHERE id=:id AND NOT is_archived", id=state["project_id"])
    if not project or project[0]["name"] != state["project_name"]:
        send(uid, "Об’єкт змінився або архівований. Оберіть його знову.")
        projects(uid, state)
        return
    caption = state["project_name"] + "".join(f" ({label})" for label in state.get("labels", []))
    if state.get("body"):
        caption += "\n" + state["body"]
    limit = 1024 if state.get("photos") else 4096
    if len(caption) > limit:
        send(uid, "Текст задовгий для публікації в Telegram. Скасуйте заявку та скоротіть його.")
        return
    # Persist before the external call. A crash or timeout is ambiguous and must not retry automatically.
    state["step"] = "publishing"
    save(uid, state)
    try:
        photos = state.get("photos", [])
        ids = []
        if not photos:
            ids.append(api("sendMessage", chat_id=CHANNEL, text=caption)["message_id"])
        else:
            for start in range(0, len(photos), 10):
                group = photos[start:start+10]
                if len(group) == 1:
                    result = api("sendPhoto", chat_id=CHANNEL, photo=group[0], caption=caption)
                    ids.append(result["message_id"])
                else:
                    media = [{"type": "photo", "media": p, **({"caption": caption} if i == 0 else {})} for i, p in enumerate(group)]
                    ids.extend(item["message_id"] for item in api("sendMediaGroup", chat_id=CHANNEL, media=media))
                state["published_ids"] = ids
                save(uid, state)
        state["step"] = "published"
        state["published_ids"] = ids
        save(uid, state)
    except Exception:
        state["step"] = "uncertain"
        save(uid, state)
        log.error("Publication failed or outcome unknown for user %s", uid)
        send(uid, "⚠️ Результат публікації невідомий. Перевірте канал перед повторним надсиланням. /cancel — закрити заявку.")
        return
    try:
        remember_project_labels(state["project_id"], state.get("labels", []))
    except Exception as exc:
        # The imported channel message will supply the labels on a later refresh.
        log.error("Could not remember project labels (%s)", type(exc).__name__)
    send(uid, "✅ Опубліковано в каналі. Система імпортує повідомлення за своїм розкладом.")


def handle(update):
    callback = update.get("callback_query")
    message = update.get("message") if not callback else callback.get("message", {})
    user = callback.get("from", {}) if callback else (message or {}).get("from", {})
    uid = user.get("id")
    chat = (message or {}).get("chat", {})
    if not uid or uid not in ALLOWED or chat.get("type") != "private" or chat.get("id") != uid:
        if callback:
            api("answerCallbackQuery", callback_query_id=callback["id"], text="Доступ заборонено")
        return
    state = load(uid)
    if callback:
        try:
            api("answerCallbackQuery", callback_query_id=callback["id"])
        except RuntimeError:
            # Telegram can expire the callback while an update is being retried.
            # The selected action must still be processed.
            log.warning("Could not acknowledge callback")
        data = callback.get("data", "")
        if not state or not data.startswith(state.get("nonce", "!") + ":"):
            return
        action = data.split(":", 1)[1]
        step = state.get("step")
        if action == "cancel" and step not in ("publishing", "uncertain"):
            save(uid, {})
            send(uid, "Заявку скасовано. Надішліть фото або текст витрати.")
        elif step == "home" and action == "objects": object_menu(uid, state)
        elif step == "object_list" and action == "otoggle": object_menu(uid, state, not state.get("object_archived", False))
        elif step == "object_list" and action == "osearch":
            state["step"] = "object_search"; save(uid, state); send(uid, "Введіть частину назви об’єкта:")
        elif step == "object_list" and action.startswith("op") and action[2:].isdigit():
            object_menu(uid, state, state.get("object_archived", False), int(action[2:]), state.get("object_search", ""))
        elif step == "object_list" and action.startswith("obj") and action[3:].isdigit():
            object_detail(uid, state, int(action[3:]))
        elif step == "object_detail" and action == "omonths": month_menu(uid, state)
        elif step == "object_months" and action.startswith("omp") and action[3:].isdigit():
            month_menu(uid, state, int(action[3:]))
        elif step == "object_months" and re.fullmatch(r"om\d{6}", action):
            year, month = int(action[2:6]), int(action[6:8])
            if 1 <= year <= 9999 and 1 <= month <= 12:
                object_detail(uid, state, state["object_id"], (year, month))
        elif step in ("object_months", "object_detail") and action in ("oall", "omback"):
            object_detail(uid, state, state["object_id"])
        elif step in ("object_detail", "object_confirm") and action == "olist":
            object_menu(uid, state, state.get("object_archived", False), state.get("object_page", 0), state.get("object_search", ""))
        elif step == "object_detail" and action == "oask":
            found = rows("SELECT name,is_archived,normalized_name FROM projects WHERE id=:id", id=state["object_id"])
            if not found or found[0]["normalized_name"] == "загальні":
                send(uid, "Цей об’єкт недоступний для архівування."); return
            target = not found[0]["is_archived"]
            state.update(step="object_confirm", archive_target=target); save(uid, state)
            verb = "Архівувати" if target else "Відновити"
            send(uid, f"{verb} об’єкт «{found[0]['name']}»?", [[button("✅ Так", "oyes", state)], [button("⬅️ Назад", "oback", state)]])
        elif step == "object_confirm" and action == "oback": object_detail(uid, state, state["object_id"])
        elif step == "object_confirm" and action == "oyes":
            target = state["archive_target"]
            outcome = change_object_archive(uid, state["object_id"], target)
            messages = {"changed": "✅ Об’єкт архівовано." if target else "✅ Об’єкт відновлено.",
                        "unchanged": "Статус об’єкта вже змінився.", "missing": "Об’єкт більше не існує.",
                        "protected": "Загальні витрати не можна архівувати.",
                        "conflict": "Є активний об’єкт із такою назвою. Спершу змініть назву в системі."}
            send(uid, messages[outcome])
            if outcome == "missing": object_menu(uid, state)
            else: object_detail(uid, state, state["object_id"])
        elif step == "object_list" and action == "oclose":
            save(uid, {}); send(uid, "Надішліть фото або текст витрати. Об’єкти: /objects")
        elif step == "photos" and action == "done": projects(uid, state)
        elif action == "choose" and step == "confirm": projects(uid, state)
        elif action == "labels" and step == "confirm": labels(uid, state, scope="project")
        elif step == "project" and action.startswith("page") and action[4:].isdigit(): projects(uid, state, int(action[4:]), state.get("search", ""))
        elif step == "project" and action == "search":
            state["step"] = "search"; save(uid, state); send(uid, "Введіть частину назви об’єкта:")
        elif step == "project" and action == "new":
            state["step"] = "new_project"; save(uid, state); send(uid, "Введіть назву й уточнення через дефіс, наприклад: Винники - Галицька 23")
        elif step == "confirm_project" and action == "create_project":
            try:
                project = create_project(state["proposed_project"])
            except ProjectStoreError:
                send(uid, "Назва вже використовується. Оберіть об’єкт або уточніть назву.")
                projects(uid, state, search=state["proposed_project"]); return
            state.update(project_id=project["id"], project_name=project["name"], labels=[], label_scope="project")
            labels(uid, state)
        elif step == "confirm_project" and action == "choose_existing":
            projects(uid, state, search=state["proposed_project"])
        elif step == "project" and (action in ("general", "office") or (action.startswith("p") and action[1:].isdigit())):
            if action in ("general", "office"):
                found = rows("SELECT id,name FROM projects WHERE NOT is_archived AND normalized_name=:name",
                             name="загальні" if action == "general" else "офіс")
            else:
                found = rows("SELECT id,name FROM projects WHERE NOT is_archived AND id=:id", id=int(action[1:]))
            if not found: send(uid, "Активний об’єкт не знайдено. Якщо його архівовано, спершу відновіть його в розділі «Мої об’єкти»."); projects(uid, state); return
            state.update(project_id=found[0]["id"], project_name=found[0]["name"], labels=[], label_scope="project")
            labels(uid, state)
        elif step == "labels" and action == "lglobal": labels(uid, state, scope="global")
        elif step == "labels" and action == "lproject": labels(uid, state, scope="project")
        elif step == "labels" and action.startswith("lp") and action[2:].isdigit(): labels(uid, state, int(action[2:]))
        elif step == "labels" and action.startswith("l") and action[1:].isdigit():
            found = rows("SELECT name FROM bot_labels WHERE id=:id", id=int(action[1:]))
            if found:
                chosen = state.setdefault("labels", []); name = found[0]["name"]
                chosen.remove(name) if name in chosen else chosen.append(name)
            labels(uid, state, state.get("label_page", 0))
        elif step == "labels" and action == "newlabel":
            state["step"] = "new_label"; save(uid, state); send(uid, "Введіть назву лейбла без дужок:")
        elif step == "labels" and action == "ready": summary(uid, state)
        elif step == "confirm" and action == "publish": publish(uid, state)
        return
    body = (message or {}).get("text", "").strip()
    if body == "/cancel":
        if state.get("step") == "publishing": send(uid, "Публікація виконується. Зачекайте."); return
        save(uid, {}); send(uid, "Заявку закрито. Надішліть фото або текст витрати."); return
    if body == "/start":
        if state and state.get("step") not in ("published", "home"):
            send(uid, "Завершіть поточну дію або натисніть /cancel. Об’єкти: /objects"); return
        state = {"step": "home", "nonce": secrets.token_hex(4)}; save(uid, state)
        api("sendMessage", chat_id=uid, text="Надішліть або перешліть фото чеків чи текст витрати.",
            reply_markup={"keyboard": [[{"text": "📷 Додати витрату"}, {"text": "📁 Мої об’єкти"}]], "resize_keyboard": True,
                          "is_persistent": True}); return
    if body == "📷 Додати витрату":
        if state and state.get("step") not in ("published", "home", "object_list", "object_detail", "object_confirm", "object_search", "object_months"):
            send(uid, "Спочатку завершіть поточну заявку або натисніть /cancel."); return
        save(uid, {"step": "home", "nonce": secrets.token_hex(4)})
        send(uid, "Надішліть або перешліть фото чеків чи текст витрати."); return
    if body in ("/objects", "📁 Мої об’єкти"):
        if state and state.get("step") not in ("published", "home", "object_list", "object_detail", "object_confirm", "object_search", "object_months"):
            send(uid, "Спочатку завершіть поточну заявку або натисніть /cancel."); return
        state = {"nonce": secrets.token_hex(4)}; object_menu(uid, state); return
    step = state.get("step")
    if step in ("publishing", "uncertain"):
        send(uid, "Перевірте канал перед повторним надсиланням. /cancel — закрити заявку."); return
    if step == "search" and body: projects(uid, state, search=body); return
    if step == "object_search" and body: object_menu(uid, state, state.get("object_archived", False), search=body); return
    if step == "new_project" and body:
        if len(body) > 120 or "(" in body or ")" in body or "\n" in body:
            send(uid, "Назва має бути одним рядком до 120 символів, без дужок."); return
        matches = rows("SELECT name FROM projects WHERE NOT is_archived AND normalized_name=:name LIMIT 1",
                       name=normalize_project_label(body))
        if not matches and not re.match(r"^\s*[^\s\-–—][^\-–—]*\s*[-–—]\s*\S", body):
            send(uid, "Введіть назву та уточнення через дефіс, наприклад: Винники - Галицька 23."); return
        state.update(step="confirm_project", proposed_project=body)
        save(uid, state)
        prompt = "Така назва вже існує. Оберіть наявний об’єкт або уточніть назву." if matches else f"Створити об’єкт «{body}»?"
        buttons = [[button("🔎 Переглянути наявні", "choose_existing", state)]]
        if not matches: buttons.insert(0, [button("✅ Створити", "create_project", state)])
        buttons.append([button("❌ Скасувати", "cancel", state)])
        send(uid, prompt, buttons); return
    if step == "new_label" and body:
        if len(body) > 80 or any(c in body for c in "()\n"):
            send(uid, "Лейбл має бути одним рядком до 80 символів, без дужок."); return
        with engine.begin() as db:
            db.execute(text("INSERT INTO bot_labels(name,normalized_name) VALUES (:name,:norm) ON CONFLICT (normalized_name) DO NOTHING"), {"name": body, "norm": body.lower()})
            canonical = db.execute(text("SELECT name FROM bot_labels WHERE normalized_name=:norm"), {"norm": body.lower()}).scalar_one()
        if canonical not in state.setdefault("labels", []):
            state["labels"].append(canonical)
        labels(uid, state); return
    photos = (message or {}).get("photo")
    message_id = (message or {}).get("message_id")
    if message_id in state.get("source_message_ids", []):
        return
    if photos and (not state or step in ("photos", "published", "home")):
        if not state or step in ("published", "home"): state = {"nonce": secrets.token_hex(4), "photos": [], "source_message_ids": [], "step": "photos"}
        if len(state["photos"]) >= 30: send(uid, "Максимум 30 фото в заявці. Натисніть «Усі фото додано»."); return
        state["photos"].append(photos[-1]["file_id"]); state["source_message_ids"].append(message_id); save(uid, state)
        update_photo_prompt(uid, state)
    elif body and (not state or step in ("published", "home")) and not body.startswith("/"):
        state = {"nonce": secrets.token_hex(4), "body": body, "photos": [], "source_message_ids": [message_id]}; projects(uid, state)
    else:
        send(uid, "Завершіть поточну заявку або натисніть /cancel. Підтримуються фото та текст.")


def main():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    if not TOKEN or not CHANNEL or not ALLOWED:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN, TELEGRAM_BOT_CHANNEL_ID and TELEGRAM_BOT_ALLOWED_USER_IDS")
    with engine.begin() as db:
        # A previous process may have stopped after Telegram accepted a post.
        # Never retry such a publication without a person checking the channel.
        db.execute(text("""UPDATE bot_sessions SET state=jsonb_set(state, '{step}', '"uncertain"'::jsonb)
                           WHERE state->>'step'='publishing'"""))
        offset = db.execute(text("SELECT update_id FROM bot_cursor WHERE id=TRUE")).scalar() or 0
    while True:
        try:
            updates = api("getUpdates", offset=offset, timeout=30, allowed_updates=["message", "callback_query"])
            for update in updates:
                handle(update)
                offset = update["update_id"] + 1
                with engine.begin() as db:
                    db.execute(text("""INSERT INTO bot_cursor(id,update_id) VALUES(TRUE,:offset)
                        ON CONFLICT(id) DO UPDATE SET update_id=EXCLUDED.update_id"""), {"offset": offset})
            Path("/tmp/receipt-bot-heartbeat").touch()
        except Exception as exc:
            frames = traceback.extract_tb(exc.__traceback__)
            location = frames[-1] if frames else None
            log.error("Bot polling cycle failed (%s at %s:%s)", type(exc).__name__,
                      location.name if location else "unknown", location.lineno if location else 0)
            time.sleep(5)


if __name__ == "__main__":
    main()
