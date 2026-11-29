"""Mileage rankings."""

from ..core.exceptions import PluginError
from ..render.templates import RANK_IMAGE_TEMPLATE
from .astrbot_compat import AstrMessageEvent, Image, MessageEventResult, logger


class RankingMixin:
    async def _get_rank_list(self, ranking_type: str = "total", limit: int = 10):
        return await self.tmp_api.mileage_ranking(2 if ranking_type == "today" else 1, ranking_count=limit)

    async def tmprank_total(self, event: AstrMessageEvent):
        async for result in self._show_rank(event, "total"):
            yield result

    async def tmprank_today(self, event: AstrMessageEvent):
        async for result in self._show_rank(event, "today"):
            yield result

    async def _show_rank(self, event: AstrMessageEvent, ranking_type: str):
        is_today = ranking_type == "today"
        icon, title = ("🏁", "今日里程排行榜") if is_today else ("🏆", "总里程排行榜")
        subtitle, scope = ("TODAY · RESET 00:00", "每日 0 点重置") if is_today else ("ALL-TIME MILEAGE", "累计里程")
        bound_id = self._get_bound_tmp_id(self._binding_key(event))
        try:
            result = await self.ranking_service.leaderboard(2 if is_today else 1, bound_id)
        except PluginError as exc:
            yield event.plain_result(f"查询排行榜失败: {exc}")
            return
        if not result.items:
            yield event.plain_result("当前无法获取排行榜数据或排行榜为空。")
            return

        message = f"{icon} TruckersMP 玩家{title} (前10名)\n" + "=" * 35 + "\n"
        me_data = None
        if result.personal:
            personal = result.personal
            km = (personal.distance or 0) / 1000
            km_text = f"{km:,.2f}".replace(",", " ").removesuffix(".00")
            name = (result.player.name if result.player else None) or "你"
            message += f"🙋 个人信息: {name} (ID:{personal.tmp_id})\n里程: {km_text} km | 排名: No.{personal.ranking}\n"
            if result.player and result.player.vtc_role:
                message += f"车队职位: {result.player.vtc_role}\n"
            message += "-" * 35 + "\n"
            me_data = {
                "name": name,
                "tmp_id": personal.tmp_id,
                "rank": personal.ranking,
                "km": km,
                "km_text": km_text,
                "vtc_role": result.player.vtc_role if result.player else "",
            }

        items = []
        for index, player in enumerate(result.items, 1):
            distance_km = int((player.distance or 0) / 1000)
            distance_text = f"{distance_km:,}".replace(",", " ")
            rank = player.ranking or index
            name = player.tmp_name or "未知玩家"
            message += f"No.{rank:<2} | {name} (ID:{player.tmp_id})\n       {distance_text} km\n"
            items.append(
                {"rank": rank, "name": name, "km": distance_km, "km_text": distance_text, "tmp_id": player.tmp_id}
            )
        message += "=" * 35 + "\n"
        get_interaction = getattr(event, "get_button_interaction", None)
        if callable(get_interaction) and get_interaction() is not None:
            yield MessageEventResult().message(message).use_t2i(False)
            return
        try:
            url = await self.html_render(
                RANK_IMAGE_TEMPLATE,
                {
                    "title": title,
                    "subtitle": subtitle,
                    "scope": scope,
                    "is_today": is_today,
                    "items": items,
                    "me": me_data,
                },
                options={"type": "jpeg", "quality": 96, "full_page": True, "omit_background": False},
            )
            if isinstance(url, str) and url:
                yield event.chain_result([Image.fromURL(url)])
                return
        except Exception as exc:
            logger.warning(f"排行榜图片渲染失败，回退为文本: {exc}")
        image = await self._render_text_to_image(message)
        if isinstance(image, (bytes, bytearray)):
            yield event.chain_result([Image.fromBytes(image)])
            return
        if isinstance(image, str) and image.startswith("http"):
            yield event.chain_result([Image.fromURL(image)])
            return
        yield event.plain_result(message)
