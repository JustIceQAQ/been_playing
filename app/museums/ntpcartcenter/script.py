import asyncio
from typing import TYPE_CHECKING, cast

from selectolax.lexbor import LexborNode

from app.museums.ntpcartcenter.information import NTPCArtCenterInformation
from app.museums.ntpcartcenter.parse import NTPCArtCenterParse
from app.museums.ntpcartcenter.social_media import NTPCArtCenterSocialMedia
from helpers.crawler.headers_helper import generate_cookies, generate_headers
from helpers.crawler.niquests import NiquestsAsyncSession
from helpers.runner.helper import RunnerInit
from helpers.translation.selectolax import SelectolaxTranslation
from helpers.utils_helper import month_3

if TYPE_CHECKING:
    from helpers.storage.helper import Information
    from helpers.storage.social_media import SocialMedia


class NTPCArtCenterRunner(RunnerInit):
    translation = SelectolaxTranslation
    use_parse = NTPCArtCenterParse

    def set_cache_expire(self) -> int | None:
        return month_3()

    def set_information(self) -> "Information":
        return NTPCArtCenterInformation.get_information()

    def set_social_media(self) -> "SocialMedia":
        return NTPCArtCenterSocialMedia.get_social_media()

    async def fetch_response(self):
        headers = generate_headers(host="www.artcenter.ntpc.gov.tw")
        cookies = generate_cookies(need_asp_net_session_id=True)
        async with NiquestsAsyncSession(headers=headers, cookies=cookies) as client:
            response = await client.get(
                "https://www.artcenter.ntpc.gov.tw/xmdoc", params={"xsmsid": "0G269629197439395113"}
            )
        return response.text

    async def fetch_parsed(self):
        parsed = cast(LexborNode, await super().fetch_parsed())
        return parsed.css("#PageListContainer div.item")


async def main():
    from helpers.cache.none.helper import none_cache
    from helpers.image_hosting.none.helper import none_image_hosting

    await NTPCArtCenterRunner().run(none_cache, none_image_hosting, develop_mode=True)


if __name__ == "__main__":
    asyncio.run(main())
