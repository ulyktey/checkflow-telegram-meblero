"""Tests of bot authorization and channel publication without Telegram or PostgreSQL."""
import importlib.util
import sys
import types
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sqlalchemy = types.ModuleType("sqlalchemy")
sqlalchemy.text = lambda value: value
shared = types.ModuleType("shared")
audit = types.ModuleType("shared.audit")
audit.engine = object()
store = types.ModuleType("shared.project_store")
store.create_project = lambda value: None
store.normalize_project_label = lambda value: " ".join(value.split()).casefold()
store.ProjectStoreError = type("ProjectStoreError", (ValueError,), {})
totals = types.ModuleType("shared.project_totals")
totals.list_project_summaries = lambda **kwargs: []
with patch.dict(sys.modules, {"sqlalchemy": sqlalchemy, "shared": shared, "shared.audit": audit, "shared.project_store": store, "shared.project_totals": totals}):
    spec = importlib.util.spec_from_file_location("intake_bot", Path(__file__).resolve().parents[1] / "application/bot/main.py")
    bot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bot)


class BotIntakeTests(unittest.TestCase):
    def test_project_labels_are_shown_before_global_labels(self):
        state = {"nonce": "abc", "project_id": 9, "labels": []}
        with patch.object(bot, "sync_project_labels") as sync, patch.object(bot, "rows", return_value=[{"id": 1, "name": "Доставка"}]) as query, \
             patch.object(bot, "save"), patch.object(bot, "send") as send:
            bot.labels(10, state)
        sync.assert_called_once_with(9)
        self.assertEqual(query.call_args.kwargs["project_id"], 9)
        self.assertIn("Лейбли цього об’єкта", send.call_args.args[1])
        self.assertIn("Усі лейбли", str(send.call_args))

    def test_global_labels_remain_available_separately(self):
        state = {"nonce": "abc", "project_id": 9, "labels": []}
        with patch.object(bot, "sync_project_labels") as sync, patch.object(bot, "rows", return_value=[]), \
             patch.object(bot, "save"), patch.object(bot, "send") as send:
            bot.labels(10, state, scope="global")
        sync.assert_not_called()
        self.assertEqual(state["label_scope"], "global")
        self.assertIn("Лейбли об’єкта", str(send.call_args))

    def test_month_selection_includes_year_boundary(self):
        state = {"nonce": "abc", "object_id": 7}
        with patch.object(bot, "save"), patch.object(bot, "send") as send:
            bot.month_menu(10, state, today=date(2025, 1, 15))
        buttons = send.call_args.args[2]
        self.assertEqual(buttons[0][0]["callback_data"], "abc:om202501")
        self.assertEqual(buttons[0][1]["callback_data"], "abc:om202412")
        self.assertEqual(state["step"], "object_months")

    def test_month_totals_filter_leap_february_including_archived(self):
        project = {"id": 7, "name": "Об’єкт 7", "is_archived": True, "normalized_name": "об’єкт 7"}
        state = {"nonce": "abc"}
        with patch.object(bot, "rows", return_value=[project]), patch.object(bot, "list_project_summaries", return_value=[]) as summary_query, \
             patch.object(bot, "save"), patch.object(bot, "send") as send:
            bot.object_detail(10, state, 7, (2024, 2))
        summary_query.assert_called_once_with(include_archived=True, date_from=date(2024, 2, 1), date_to=date(2024, 2, 29))
        self.assertIn("лютий 2024", send.call_args.args[1])

    def test_quick_office_selects_existing_project(self):
        state = {"step": "project", "nonce": "abc"}
        update = {"callback_query": {"id": "1", "from": {"id": 10}, "message": {"chat": {"id": 10, "type": "private"}}, "data": "abc:office"}}
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value=state), \
             patch.object(bot, "api"), patch.object(bot, "rows", return_value=[{"id": 5, "name": "Офіс"}]) as query, \
             patch.object(bot, "labels") as labels:
            bot.handle(update)
        self.assertEqual(query.call_args.kwargs["name"], "офіс")
        self.assertEqual(state["project_id"], 5)
        labels.assert_called_once()

    def test_archived_project_displays_same_confirmed_totals_as_application(self):
        project = {"id": 7, "name": "Об’єкт 7", "is_archived": True, "normalized_name": "об’єкт 7"}
        summary = {"project_id": 7, "totals_by_currency": [{"currency": "UAH", "confirmed_paid": "120.10", "payment_unverified": "5.90"}],
                   "counts": {"confirmed_paid": 2, "payment_unverified": 1}}
        state = {"nonce": "abc"}
        with patch.object(bot, "rows", return_value=[project]), patch.object(bot, "list_project_summaries", return_value=[summary]) as totals_query, \
             patch.object(bot, "save"), patch.object(bot, "send") as send:
            bot.object_detail(10, state, 7)
        totals_query.assert_called_once_with(include_archived=True)
        self.assertIn("126.00 UAH", send.call_args.args[1])
        self.assertIn("Підтверджених чеків: 3", send.call_args.args[1])
        self.assertIn("Відновити", str(send.call_args))

    def test_opening_objects_does_not_discard_receipt_draft(self):
        state = {"step": "photos", "nonce": "abc", "photos": ["one"]}
        update = {"message": {"from": {"id": 10}, "chat": {"id": 10, "type": "private"}, "text": "/objects"}}
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value=state), \
             patch.object(bot, "save") as save, patch.object(bot, "send") as send:
            bot.handle(update)
        save.assert_not_called()
        self.assertIn("завершіть", send.call_args.args[1])
        self.assertEqual(state["photos"], ["one"])

    def test_persistent_objects_button_opens_list(self):
        update = {"message": {"from": {"id": 10}, "chat": {"id": 10, "type": "private"}, "text": "📁 Мої об’єкти"}}
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value={}), \
             patch.object(bot, "object_menu") as menu:
            bot.handle(update)
        self.assertEqual(menu.call_args.args[0], 10)

    def test_start_shows_persistent_objects_keyboard(self):
        update = {"message": {"from": {"id": 10}, "chat": {"id": 10, "type": "private"}, "text": "/start"}}
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value={}), \
             patch.object(bot, "save"), patch.object(bot, "api") as api:
            bot.handle(update)
        keyboard = api.call_args.kwargs["reply_markup"]
        self.assertTrue(keyboard["is_persistent"])
        self.assertEqual([item["text"] for item in keyboard["keyboard"][0]], ["📷 Додати витрату", "📁 Мої об’єкти"])

    def test_add_expense_leaves_object_management_without_creating_an_expense(self):
        update = {"message": {"from": {"id": 10}, "chat": {"id": 10, "type": "private"}, "text": "📷 Додати витрату"}}
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value={"step": "object_list"}), \
             patch.object(bot, "save") as save, patch.object(bot, "send") as send:
            bot.handle(update)
        self.assertEqual(save.call_args.args[1]["step"], "home")
        self.assertIn("фото", send.call_args.args[1])

    def test_add_expense_does_not_discard_existing_draft(self):
        update = {"message": {"from": {"id": 10}, "chat": {"id": 10, "type": "private"}, "text": "📷 Додати витрату"}}
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value={"step": "photos", "photos": ["a"]}), \
             patch.object(bot, "save") as save, patch.object(bot, "send"):
            bot.handle(update)
        save.assert_not_called()

    def test_new_project_requires_two_parts_but_no_digits(self):
        for value, valid in [("Кава - рро оо. Тото", True), ("Винники — Галицька", True),
                             ("Винники", False), (" - Галицька", False), ("Винники - ", False)]:
            with self.subTest(value=value):
                state = {"step": "new_project", "nonce": "abc"}
                update = {"message": {"from": {"id": 10}, "chat": {"id": 10, "type": "private"},
                                      "text": value, "message_id": 5}}
                with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value=state), \
                     patch.object(bot, "rows", return_value=[]), patch.object(bot, "save"), patch.object(bot, "send"):
                    bot.handle(update)
                self.assertEqual(state["step"], "confirm_project" if valid else "new_project")

    def test_existing_general_name_is_detected_before_address_validation(self):
        state = {"step": "new_project", "nonce": "abc"}
        update = {"message": {"from": {"id": 10}, "chat": {"id": 10, "type": "private"},
                              "text": "Загальні", "message_id": 5}}
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", return_value=state), \
             patch.object(bot, "rows", return_value=[{"name": "Загальні"}]), \
             patch.object(bot, "save"), patch.object(bot, "send") as send:
            bot.handle(update)
        self.assertEqual(state["step"], "confirm_project")
        self.assertIn("вже існує", send.call_args.args[1])
        self.assertNotIn("create_project", str(send.call_args))

    def test_general_is_a_separate_button(self):
        state = {"nonce": "abc"}
        with patch.object(bot, "rows", return_value=[]) as query, patch.object(bot, "save"), patch.object(bot, "send") as send:
            bot.projects(10, state)
        self.assertIn("normalized_name NOT IN ('загальні', 'офіс')", query.call_args.args[0])
        self.assertEqual(str(send.call_args).count("Загальні витрати"), 1)
        self.assertEqual(str(send.call_args).count("🏢 Офіс"), 1)

    def test_photo_counter_reuses_message_and_keeps_buttons(self):
        state = {"nonce": "abcdef", "photos": ["a"]}
        with patch.object(bot, "send", return_value={"message_id": 42}) as send, patch.object(bot, "save"), patch.object(bot, "api") as api:
            bot.update_photo_prompt(10, state)
            state["photos"].append("b")
            bot.update_photo_prompt(10, state)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(state["photo_prompt_id"], 42)
        args, kwargs = api.call_args
        self.assertEqual(args[0], "editMessageText")
        self.assertEqual(kwargs["message_id"], 42)
        self.assertIn("2", kwargs["text"])
        self.assertEqual(kwargs["reply_markup"]["inline_keyboard"][0][0]["callback_data"], "abcdef:done")

    def test_deleted_photo_counter_gets_replaced(self):
        state = {"nonce": "abcdef", "photos": ["a", "b"], "photo_prompt_id": 42}
        with patch.object(bot, "api", side_effect=bot.TelegramApiError("Bad Request: message to edit not found")), patch.object(bot, "send", return_value={"message_id": 43}), patch.object(bot, "save"):
            bot.update_photo_prompt(10, state)
        self.assertEqual(state["photo_prompt_id"], 43)

    def test_project_search_accepts_query_parameter(self):
        class Result:
            def mappings(self):
                return [{"id": 1, "name": "Винники 23"}]
        class Connection:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def execute(self, statement, params):
                self.params = params
                return Result()
        connection = Connection()
        with patch.object(bot, "engine", types.SimpleNamespace(connect=lambda: connection)):
            result = bot.rows("SELECT :query", query="Винники")
        self.assertEqual(connection.params, {"query": "Винники"})
        self.assertEqual(result[0]["id"], 1)

    def test_unauthorized_and_group_messages_do_not_reach_storage(self):
        with patch.object(bot, "ALLOWED", {10}), patch.object(bot, "load", side_effect=AssertionError("accessed storage")):
            bot.handle({"message": {"from": {"id": 11}, "chat": {"id": 11, "type": "private"}, "text": "test"}})
            bot.handle({"message": {"from": {"id": 10}, "chat": {"id": -1, "type": "group"}, "text": "test"}})

    def test_album_caption_and_channel_are_preserved(self):
        calls, states = [], []
        state = {"step": "confirm", "project_id": 7, "project_name": "Винники - Галицька 23", "labels": ["Матеріали"], "photos": ["a", "b"]}
        def fake_api(method, **kwargs):
            calls.append((method, kwargs))
            return [{"message_id": 1}, {"message_id": 2}]
        with patch.object(bot, "CHANNEL", "-100123"), patch.object(bot, "rows", return_value=[{"name": state["project_name"]}]), patch.object(bot, "save", side_effect=lambda uid, s: states.append(s.copy())), patch.object(bot, "api", side_effect=fake_api), patch.object(bot, "send"), patch.object(bot, "remember_project_labels") as remember:
            bot.publish(10, state)
        remember.assert_called_once_with(7, ["Матеріали"])
        self.assertEqual(calls[0][0], "sendMediaGroup")
        self.assertEqual(calls[0][1]["chat_id"], "-100123")
        self.assertEqual(calls[0][1]["media"][0]["caption"], "Винники - Галицька 23 (Матеріали)")
        self.assertEqual(states[0]["step"], "publishing")
        self.assertEqual(state["step"], "published")

    def test_ambiguous_failure_does_not_retry(self):
        state = {"step": "confirm", "project_id": 7, "project_name": "Об’єкт 1", "photos": ["a"], "labels": []}
        with patch.object(bot, "rows", return_value=[{"name": "Об’єкт 1"}]), patch.object(bot, "save"), patch.object(bot, "api", side_effect=RuntimeError("timeout")) as api, patch.object(bot, "send"), patch.object(bot, "remember_project_labels") as remember:
            bot.publish(10, state)
        remember.assert_not_called()
        self.assertEqual(api.call_count, 1)
        self.assertEqual(state["step"], "uncertain")


if __name__ == "__main__":
    unittest.main()
