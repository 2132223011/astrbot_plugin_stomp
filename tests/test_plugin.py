"""在 AstrBot 的 Python 环境中运行。无需 QQ 账号或网络连接。"""

import base64
import importlib
import json
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from astrbot.api import AstrBotConfig
from astrbot.api.message_components import At, Plain
from astrbot.api.platform import AstrBotMessage, MessageMember, MessageType, PlatformMetadata
from astrbot.core.platform.sources.aiocqhttp.aiocqhttp_message_event import (
    AiocqhttpMessageEvent,
)
from astrbot.core.star.star_handler import star_handlers_registry

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root.parent))
plugin = importlib.import_module(f"{root.name}.main")


def make_event(
    command="踩", *, platform="aiocqhttp", kind=MessageType.GROUP_MESSAGE,
    sender="11111", target="123456",
):
    msg = AstrBotMessage()
    msg.type = kind
    msg.sender = MessageMember(sender, "测试用户")
    msg.message = [Plain(command), At(qq=target), Plain(" ")]
    msg.self_id = "22222"
    msg.group_id = "33333"
    meta = PlatformMetadata(platform, "test", "test")
    return AiocqhttpMessageEvent(command, msg, meta, "33333", None)


class PluginTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.addCleanup(setattr, plugin.StompFilter, "plugin_config", None)

    def test_whitelist_config_roundtrip(self):
        schema = json.loads((root / "_conf_schema.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "plugin_config.json")
            config = AstrBotConfig(config_path=path, schema=schema)
            self.assertEqual(config["qq_whitelist"], ["2132223011"])
            parts = [Plain("踩"), At(qq=2132223011)]
            self.assertIsNone(plugin.target_qq(parts, config))
            config.save_config({"qq_whitelist": []})
            reloaded = AstrBotConfig(config_path=path, schema=schema)
            self.assertEqual(plugin.target_qq(parts, reloaded), "2132223011")

    async def test_whitelist_in_filter_and_handler(self):
        config = {"qq_whitelist": [" 123456 ", 234567, "123456"]}
        bot = plugin.AvatarStomp(None, config)
        handler, = star_handlers_registry.get_handlers_by_module_name(plugin.__name__)
        event = make_event()

        def matches(target):
            event.message_obj.message = [Plain("踩 "), At(qq=target)]
            return all(f.filter(event, {}) for f in handler.event_filters)

        with patch.object(plugin, "fetch_avatar") as fetch:
            for target in (123456, "234567"):
                self.assertFalse(matches(target))
                self.assertEqual([r async for r in bot.stomp(event)], [])
            fetch.assert_not_awaited()
        self.assertTrue(matches("2132223011"))
        self.assertTrue(matches("1234567"))
        config["qq_whitelist"] = []
        self.assertTrue(matches("123456"))
        with patch.object(plugin, "fetch_avatar", side_effect=TimeoutError) as fetch:
            result, = [r async for r in bot.stomp(event)]
        self.assertTrue(result.is_stopped())
        fetch.assert_awaited_once_with("123456")

    def test_mentions(self):
        for text in ["踩", "踩 ", "  踩　"]:
            parts = [Plain(text), Plain(" "), At(qq=123456), Plain(" ")]
            self.assertEqual(plugin.target_qq(parts), "123456")
        for parts in [
            [],
            [Plain("踩")],
            [Plain("踩@小明")],
            [Plain("踩"), At(qq="all")],
            [Plain("踩"), At(qq="12345&")],
            [At(qq=123456), Plain("踩")],
            [Plain("踩"), At(qq=123456), At(qq=234567)],
            [Plain("踩"), At(qq=123456), Plain("再来")],
            [Plain("踩踩"), At(qq=123456)],
        ]:
            with self.subTest(parts=parts):
                self.assertIsNone(plugin.target_qq(parts))

    def test_registered_filters(self):
        handler, = star_handlers_registry.get_handlers_by_module_name(plugin.__name__)

        def matches(event):
            return all(f.filter(event, {}) for f in handler.event_filters)

        self.assertTrue(matches(make_event()))
        self.assertTrue(matches(make_event("踩 ")))
        for other in ("撞", "拍", "抽", "/踩"):
            self.assertFalse(matches(make_event(other)))
        self.assertFalse(matches(make_event(platform="telegram")))
        self.assertFalse(matches(make_event(kind=MessageType.FRIEND_MESSAGE)))

    async def test_protected_target_is_ignored(self):
        bot = plugin.AvatarStomp(None)
        handler, = star_handlers_registry.get_handlers_by_module_name(plugin.__name__)
        for target in ("2132223011", 2132223011):
            with self.subTest(target=target), patch.object(plugin, "fetch_avatar") as fetch:
                event = make_event(target=target)
                self.assertFalse(all(f.filter(event, {}) for f in handler.event_filters))
                self.assertEqual([r async for r in bot.stomp(event)], [])
                fetch.assert_not_awaited()

    async def test_unrelated_message(self):
        bot = plugin.AvatarStomp(None)
        event = make_event("撞")
        with patch.object(plugin, "fetch_avatar") as fetch:
            self.assertEqual([r async for r in bot.stomp(event)], [])
        fetch.assert_not_awaited()

    async def test_protected_sender_can_request_onebot_image(self):
        avatar = BytesIO()
        Image.new("RGB", (320, 160), "blue").save(avatar, "PNG")
        bot = plugin.AvatarStomp(None)
        event = make_event(sender="2132223011")
        handler, = star_handlers_registry.get_handlers_by_module_name(plugin.__name__)
        self.assertTrue(all(f.filter(event, {}) for f in handler.event_filters))
        with patch.object(plugin, "fetch_avatar", return_value=avatar.getvalue()) as fetch:
            result, = [r async for r in bot.stomp(event)]
        fetch.assert_awaited_once_with("123456")
        self.assertFalse(event.call_llm)
        self.assertTrue(result.is_stopped())
        segment, = await event._parse_onebot_json(result)
        self.assertEqual(segment["type"], "image")
        encoded = segment["data"]["file"]
        self.assertTrue(encoded.startswith("base64://"))
        with Image.open(BytesIO(base64.b64decode(encoded[9:]))) as gif:
            self.assertEqual(gif.format, "GIF")
            self.assertTrue(gif.is_animated)
            self.assertEqual(gif.info["loop"], 0)

    async def test_download_limit(self):
        async def chunks(size):
            yield b"x" * plugin.MAX_BYTES
            yield b"y"

        with patch.object(plugin.aiohttp, "ClientSession") as client:
            session = client.return_value
            session.__aenter__.return_value = session
            response = session.get.return_value.__aenter__.return_value
            response.status = 200
            response.content.iter_chunked = chunks
            with self.assertRaisesRegex(ValueError, "too large"):
                await plugin.fetch_avatar("123456")
            response.status = 302
            with self.assertRaisesRegex(ValueError, "HTTP 302"):
                await plugin.fetch_avatar("123456")

    async def test_avatar_failure(self):
        bot = plugin.AvatarStomp(None)
        for error in [TimeoutError(), b"not an image"]:
            with patch.object(plugin, "fetch_avatar", side_effect=[error]):
                result, = [r async for r in bot.stomp(make_event())]
            self.assertIn("头像", result.chain[0].text)
            self.assertTrue(result.is_stopped())

    async def test_missing_template(self):
        bot = plugin.AvatarStomp(None)
        with (
            patch.object(plugin, "fetch_avatar", return_value=b""),
            patch.object(plugin, "render_gif", side_effect=FileNotFoundError),
            patch.object(plugin.logger, "exception"),
        ):
            result, = [r async for r in bot.stomp(make_event())]
        self.assertIn("动画素材", result.chain[0].text)
        self.assertTrue(result.is_stopped())

    async def test_busy(self):
        bot = plugin.AvatarStomp(None)
        with patch.object(plugin, "fetch_avatar") as fetch:
            async with bot.slots, bot.slots:
                result, = [r async for r in bot.stomp(make_event())]
        fetch.assert_not_awaited()
        self.assertIn("忙", result.chain[0].text)
        self.assertTrue(result.is_stopped())
