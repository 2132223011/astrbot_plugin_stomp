"""踩踩头像 · AstrBot / OneBot v11."""

import asyncio
import re

import aiohttp
from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import At, Image, Plain
from astrbot.api.star import Context, Star

from .animation import render_gif

MAX_BYTES = 2 * 1024 * 1024
PROTECTED_QQ = "2132223011"


def target_qq(segments) -> str | None:
    """只匹配“踩”和一个真实的 QQ 提及，忽略空白消息段。"""
    parts = [s for s in segments if not isinstance(s, Plain) or s.text.strip()]
    if len(parts) != 2:
        return None
    command, mention = parts
    if not isinstance(command, Plain) or command.text.strip() != "踩":
        return None
    if not isinstance(mention, At):
        return None
    qq = str(mention.qq)
    if qq == PROTECTED_QQ:
        return None
    return qq if re.fullmatch(r"[1-9][0-9]{4,11}", qq) else None


class StompFilter(filter.CustomFilter):
    def filter(self, event: AstrMessageEvent, cfg) -> bool:
        return target_qq(event.get_messages()) is not None


async def fetch_avatar(qq: str) -> bytes:
    timeout = aiohttp.ClientTimeout(total=6)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(
            "https://q1.qlogo.cn/g",
            params={"b": "qq", "nk": qq, "s": "640"},
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise ValueError(f"avatar HTTP {response.status}")
            data = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                if len(data) + len(chunk) > MAX_BYTES:
                    raise ValueError("avatar too large")
                data.extend(chunk)
            return bytes(data)


class AvatarStomp(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        self.slots = asyncio.Semaphore(2)

    @filter.platform_adapter_type(filter.PlatformAdapterType.AIOCQHTTP)
    @filter.event_message_type(filter.EventMessageType.GROUP_MESSAGE)
    @filter.custom_filter(StompFilter, False)
    async def stomp(self, event: AstrMessageEvent):
        """踩 @群成员"""
        qq = target_qq(event.get_messages())
        if not qq:
            return
        event.should_call_llm(False)
        if self.slots.locked():
            yield event.plain_result("踩踩头像正忙，过几秒再试吧。").stop_event()
            return

        async with self.slots:
            try:
                avatar = await fetch_avatar(qq)
                gif = await asyncio.to_thread(render_gif, avatar)
            except FileNotFoundError:
                logger.exception("踩踩头像缺少动画素材，请检查 template.gif")
                result = event.plain_result("缺少动画素材，请重新安装完整插件。")
            except (aiohttp.ClientError, TimeoutError, OSError, ValueError) as exc:
                logger.warning("踩踩头像无法读取头像 (%s)", type(exc).__name__)
                result = event.plain_result("暂时读不到 QQ 头像，稍后再试吧。")
            except Exception:
                logger.exception("踩踩头像动图生成失败")
                result = event.plain_result("动图生成失败，请联系管理员检查插件日志。")
            else:
                result = event.chain_result([Image.fromBytes(gif)])
        yield result.stop_event()
