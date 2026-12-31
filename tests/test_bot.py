import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zalo_bot"))
import bot
from reports import Reports, summarize

CODE = "aB12" * 6
OWNER = "user-test"
START = datetime(2026, 3, 1, tzinfo=timezone.utc)
END = START + timedelta(days=1)


def event(text, who=OWNER, mid="m1", kind="PRIVATE"):
    return {"event_name": "message.text.received", "message": {
        "message_id": mid, "text": text, "from": {"is_bot": False, "id": who},
        "chat": {"chat_type": kind, "id": who}}}


def point(hour, value, unit=""):
    return {"state": value, "last_changed": (START + timedelta(hours=hour)).isoformat(),
            "attributes": {"unit_of_measurement": unit}}


class BotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "owner.json"
        self.pair = bot.Pair(self.path, "bot1", CODE)
        self.cfg = {"bot_token": "x" * 24, "timezone": "Asia/Ho_Chi_Minh", "entities": [
            {"name": "Độ ẩm", "kind": "value", "entity_id": "sensor.demo"}]}
        self.api = Mock()
        self.ha = Mock(return_value=point(0, "68", "%"))
        self.b = bot.Bot(self.cfg, self.pair, self.ha, self.api)

    def test_pairing(self):
        self.b.receive(event("/ghep wrong"))
        self.assertFalse(self.path.exists())
        self.b.receive(event("/ghep " + CODE))
        self.assertEqual(self.pair.owner, OWNER)
        self.assertNotIn(CODE, self.path.read_text())
        self.assertEqual(bot.Pair(self.path, "bot1", CODE).owner, OWNER)
        self.b.receive(event("/ghep " + CODE, "other"))
        self.assertEqual(self.pair.owner, OWNER)
        self.assertIsNone(bot.Pair(self.path, "bot1", CODE + "z").owner)
        self.assertFalse(self.path.exists())

    def test_expired(self):
        self.pair.deadline = -1
        self.b.receive(event("/ghep " + CODE))
        self.assertIsNone(self.pair.owner)

    def test_other_bot(self):
        self.pair.accept(OWNER, "/ghep " + CODE)
        self.assertIsNone(bot.Pair(self.path, "bot2", CODE).owner)

    def test_private_only(self):
        self.pair.owner = OWNER
        for bad in [None, {}, event("ping", "other"), event("ping", kind="GROUP"),
                    event("ping", mid=""), event("/ai abc", "other")]:
            self.b.receive(bad)
        for key, value in [("is_bot", True), ("is_bot", None), ("id", "other")]:
            bad = event("ping")
            bad["message"]["from"][key] = value
            self.b.receive(bad)
        self.api.assert_not_called()
        self.ha.assert_not_called()

    def test_dedup(self):
        self.pair.owner = OWNER
        self.b.receive(event("ping"))
        self.b.receive(event("ping"))
        self.ha.assert_called_once_with("")
        self.assertEqual(self.api.call_count, 1)

    def test_whitelist(self):
        self.b.answer("sensor.private")
        self.b.answer("/ai bật đèn")
        self.ha.assert_not_called()
        self.assertIn("68 %", self.b.answer("xem do am"))
        self.ha.assert_called_once_with("states/sensor.demo")
        self.assertIn("Độ ẩm", self.b.answer("danh sách"))

    def test_stdin_destination(self):
        line = json.dumps({"message": "Báo\nmới", "chat_id": "other"}) + "\n"
        with self.assertLogs("zalo", level="WARNING"):
            self.b.notifications(io.StringIO(line))
        self.api.assert_not_called()
        self.pair.owner = OWNER
        with self.assertLogs("zalo", level="WARNING"):
            self.b.notifications(io.StringIO("bad\n{}\n" + line))
        self.api.assert_called_once_with(self.cfg["bot_token"], "sendMessage",
                                         chat_id=OWNER, text="Báo\nmới")

    @patch("bot.time.sleep")
    def test_split(self, sleep):
        self.pair.owner = OWNER
        self.b.send("à" * 5000)
        self.assertEqual([len(c.kwargs["text"]) for c in self.api.call_args_list], [1900, 1900, 1200])

    def test_agent_opt_in(self):
        self.b.agent = "conversation.demo"
        self.ha.return_value = {"conversation_id": "c1", "response": {
            "speech": {"plain": {"speech": "Trả lời"}}}}
        self.b.answer("chào")
        self.ha.assert_not_called()
        self.assertEqual(self.b.answer("/ai chào"), "Trả lời")
        self.b.answer("/ai hỏi tiếp")
        self.assertEqual(self.ha.call_args.args[1]["conversation_id"], "c1")
        self.b.answer("làm mới")
        self.assertIsNone(self.b.session)
        self.b.answer("/ai chào")
        self.b.last -= 901
        self.b.answer("/ai hỏi")
        self.assertNotIn("conversation_id", self.ha.call_args.args[1])

    @patch("bot.request")
    def test_api(self, request):
        request.return_value = {"ok": True, "result": {"message_id": "m"}}
        self.assertEqual(bot.zalo("dummy", "sendMessage")["message_id"], "m")
        request.return_value = {"ok": True, "result": {}}
        with self.assertRaisesRegex(bot.Error, "unconfirmed"):
            bot.zalo("dummy", "sendMessage")
        request.side_effect = bot.Error("408")
        self.assertEqual(bot.zalo("dummy", "getUpdates"), {})
        request.side_effect = bot.Error("409")
        with self.assertRaisesRegex(bot.Error, "409"):
            bot.zalo("dummy", "getUpdates")

    @patch("bot.build_opener")
    def test_no_secret_in_error(self, opener):
        opener.return_value.open.side_effect = ValueError("private-string")
        with self.assertRaisesRegex(bot.Error, "^network$"):
            bot.zalo("private-string", "getMe")
        self.assertIsNone(bot.NoRedirect().redirect_request())

    def test_history(self):
        self.ha.return_value = [[point(0, "20", "%"), point(2, "60", "%")]]
        answer = self.b.reports.ask("So sánh độ ẩm hôm qua và hôm kia", END)
        self.assertEqual(self.ha.call_count, 2)
        self.assertIn("cao nhất 60 %", answer)
        self.assertIn("filter_entity_id=sensor.demo", self.ha.call_args.args[0])
        self.assertIn("Độ ẩm", self.b.reports.ask("Còn hôm qua?", END))

    def test_counter(self):
        self.assertIn("2.500", summarize("counter", [point(0, "1"), point(8, "3.5")], START, END))
        self.assertIn("đặt lại", summarize("counter", [point(0, "9"), point(1, "0")], START, END))

    def test_missing(self):
        self.assertIn("thiếu", summarize("value", [point(3, "3")], START, END))
        self.assertIn("mất", summarize("switch", [point(0, "unavailable")], START, END))
        self.assertIn("đơn vị", summarize("value", [point(0, "1", "W"), point(1, "2", "kW")], START, END))

    def test_switch(self):
        result = summarize("switch", [point(-1, "on"), point(2, "off"), point(23, "on")], START, END)
        self.assertIn("180.0 phút", result)

    def test_bad_config(self):
        with self.assertRaises(ValueError):
            Reports([dict(self.cfg["entities"][0], entity_id="sensor.xxx/../config")], self.ha)

    def test_packaging(self):
        app = ROOT / "zalo_bot"
        config = yaml.safe_load((app / "config.yaml").read_text(encoding="utf8"))
        repo = yaml.safe_load((ROOT / "repository.yaml").read_text(encoding="utf8"))
        self.assertEqual(config["url"], repo["url"])
        self.assertTrue(config["stdin"] and config["homeassistant_api"])
        self.assertEqual(config["options"]["bot_token"], "")
        self.assertEqual(set(config["options"]), set(config["schema"]))
        for file in (app / "translations").glob("*.yaml"):
            self.assertEqual(set(yaml.safe_load(file.read_text(encoding="utf8"))["configuration"]),
                             set(config["schema"]))
        for file in (ROOT / "examples").glob("*.yaml"):
            self.assertTrue(yaml.safe_load(file.read_text(encoding="utf8")))


if __name__ == "__main__":
    unittest.main()
