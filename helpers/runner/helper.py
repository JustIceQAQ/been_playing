import abc
import asyncio
import hashlib
import json
import time
from typing import Any

from helpers.cache.base import CacheBase
from helpers.crawler.retry_helper import call_with_retry
from helpers.image_hosting.base import ImageHostingBase
from helpers.logs import log
from helpers.parse_helper import ParseInit
from helpers.storage.helper import Exhibition, ExhibitionItem, Information
from helpers.storage.social_media import SocialMedia
from helpers.suffix_helper import suffix_helper
from helpers.translation.base import TranslationInit
from helpers.translation.json import JsonTranslation


class RunnerInit(abc.ABC):
    is_enable: bool = True
    translation: type[TranslationInit] = JsonTranslation
    use_parse: type[ParseInit]
    use_suffix_item_from_file_func: bool = False
    use_suffix_item_from_url_auto: bool = False
    is_unique: bool = True
    is_sort: bool = True
    output_rss: bool = False
    output_ics: bool = False

    retry_on_empty: bool = True
    retry_on_error: bool = True
    retry_times: int = 3
    retry_interval: int = 10

    image_save_to_hosting: bool = False

    def set_cache_expire(self) -> int | None:
        return

    @abc.abstractmethod
    def set_information(self) -> "Information":
        raise NotImplementedError

    def set_social_media(self) -> "SocialMedia":
        return SocialMedia()

    @abc.abstractmethod
    async def fetch_response(self):
        raise NotImplementedError

    async def fetch_response_with_retry(self):
        if not self.retry_on_error:
            return await self.fetch_response()
        return await call_with_retry(
            self.fetch_response,
            retries=self.retry_times,
            interval=self.retry_interval,
            name=self.__class__.__name__,
        )

    async def items_check(self):
        if not self.items_:
            import sentry_sdk

            class_name = self.__class__.__name__
            sentry_sdk.capture_message(f"{class_name} items is empty")

    async def fetch_parsed(self, *args, **kwargs) -> list[Any] | Any | dict[str, list[Any]]:
        this_translation = self.translation()
        if isinstance(self.response, list):
            responses = self.response
            return [
                this_translation.translation_to_object(response, *args, **kwargs) if response is not None else None
                for response in responses
            ]
        elif isinstance(self.response, dict) and all(isinstance(i, list) for i in self.response.values()):
            translation_data = {}
            for key in self.response.keys():
                translation_data[key] = []
            for key, value in self.response.items():
                for v in value:
                    translation_data[key].append(this_translation.translation_to_object(v, *args, **kwargs))
            return translation_data
        else:
            return self.translation().translation_to_object(self.response, *args, **kwargs)

    async def fetch_items(self, *args, **kwargs):
        exhibition_items = []
        items = self.parsed_
        if items is None:
            return exhibition_items
        for item in items:
            data = self.use_parse(item).parse_to_base_model(ExhibitionItem, *args, **kwargs)
            if data.source_url is None:
                continue
            exhibition_items.append(data)
        return exhibition_items

    async def suffix_item_from_url_auto(self, items: list[ExhibitionItem]):
        return items

    async def suffix_item_from_file(self, items: list[ExhibitionItem]):
        information = self.set_information()
        code = information.code_name
        suffix_data = suffix_helper.get_code_name_items(code)
        for item in items:
            this_suffix: dict | None = suffix_data.get(item.UUID, None)
            if this_suffix:
                for column in item.model_fields.keys():
                    this_column = this_suffix.get(column, None)
                    if this_column:
                        setattr(item, column, this_column)

    @property
    def information(self):
        return self.information_

    @property
    def response(self):
        return self.response_

    @property
    def parsed(self):
        return self.parsed_

    @property
    def items(self):
        return self.items_

    @property
    def exhibition(self):
        return self.exhibition_

    async def cache_image_url(self, information: Information, item: ExhibitionItem, sem: asyncio.Semaphore):

        async with sem:
            prefix = information.code_name
            hash_source_url = hashlib.sha256(item.source_url.encode("utf-8")).hexdigest()
            cache_key = f"{hash_source_url}"
            cache_figure_url = await self.cache.aget(cache_key)
            if cache_figure_url:
                item.figure = cache_figure_url
            else:
                if item.figure:
                    result = await self.image.upload(item.figure)
                    if result:
                        await self.cache.aset(cache_key, result, expire=self.set_cache_expire(), tag=prefix)
                        item.figure = result
                    else:
                        pass

    def hash_content(self, content: str | dict):
        if isinstance(content, dict):
            content = json.dumps(content, sort_keys=True)
        elif not isinstance(content, str):
            raise ValueError("Content must be a string or a dictionary")

        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    async def run(
        self,
        cache: CacheBase,
        image: ImageHostingBase,
        prefix: str | None = None,
        image_sem: asyncio.Semaphore | None = None,
        develop_mode: bool = False,
    ):
        if not self.is_enable:
            return
        start_time = time.time()
        self.cache = cache
        self.image = image
        self.information_ = self.set_information()

        if self.output_rss:
            self.information_.has_rss = True
        if self.output_ics:
            self.information_.has_ics = True

        self.response_ = await self.fetch_response_with_retry()
        self.parsed_ = await self.fetch_parsed()
        self.items_ = await self.fetch_items()

        if self.retry_on_empty:
            for attempt in range(1, self.retry_times + 1):
                if self.items_:
                    break
                await asyncio.sleep(self.retry_interval * attempt)
                self.response_ = await self.fetch_response_with_retry()
                self.parsed_ = await self.fetch_parsed()
                self.items_ = await self.fetch_items()
        if hasattr(self, "set_social_media"):
            social_media = self.set_social_media()
        else:
            social_media = None
        self.exhibition_ = Exhibition(information=self.information_, items=self.items_, social_media=social_media)

        _image_sem = image_sem if image_sem is not None else asyncio.Semaphore(5)
        if self.image_save_to_hosting:
            cache_tasks = [self.cache_image_url(self.information_, item, _image_sem) for item in self.exhibition_.items]
            await asyncio.gather(*cache_tasks)

        if self.use_suffix_item_from_url_auto:
            await self.suffix_item_from_url_auto(self.exhibition_.items)
        if self.use_suffix_item_from_file_func:
            await self.suffix_item_from_file(self.exhibition_.items)

        end_time = time.time()
        execution_time = end_time - start_time

        self.exhibition_.execution_time = execution_time

        if develop_mode:
            log.info(self.exhibition_.model_dump_json(indent=2))
        else:
            await self.exhibition_.save_to_json(
                f"{self.information_.code_name}",
                is_unique=self.is_unique,
                is_sort=self.is_sort,
                prefix=prefix,
            )
            if self.output_rss:
                await self.exhibition_.save_to_rss()
            if self.output_ics:
                await self.exhibition_.save_to_ics()
