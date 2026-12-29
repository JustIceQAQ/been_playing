import datetime as dt
import re

from selectolax.lexbor import LexborNode

from helpers.parse_helper import ParseInit

_DATE_RANGE_RE = re.compile(
    r"^\s*"
    r"(?P<sy>\d{2,4})/(?P<sm>\d{1,2})/(?P<sd>\d{1,2})"
    r"\s*[-–—~～]\s*"
    r"(?:(?P<ey>\d{2,4})/)?(?P<em>\d{1,2})/(?P<ed>\d{1,2})"
    r"(?P<rest>.*)$",
    re.DOTALL,
)


def _to_ad_year(year: int) -> int:
    """民國年轉西元年（<= 1911 視為民國年；西元年直接回傳）。"""
    return year + 1911 if year <= 1911 else year


def _resolve_end_year(start_ad_year: int, start_month: int, end_year_raw: str | None, end_month: int) -> int:
    if end_year_raw is not None:
        return _to_ad_year(int(end_year_raw))
    # 結束日期沒寫年份時：若結束月份小於開始月份，代表跨年到隔年
    return start_ad_year + 1 if end_month < start_month else start_ad_year


def extract_date_range(title: str) -> tuple[str | None, str]:
    """
    嘗試從 title 開頭割出日期區間。
    - 割不到：回傳 (None, 原 title)
    - 割得到：回傳 ("YYYY-MM-DD ~ YYYY-MM-DD", 剩餘標題)
    """
    m = _DATE_RANGE_RE.match(title)
    if not m:
        return None, title

    start_year = _to_ad_year(int(m.group("sy")))
    start_month = int(m.group("sm"))
    start_day = int(m.group("sd"))

    end_month = int(m.group("em"))
    end_day = int(m.group("ed"))
    end_year = _resolve_end_year(start_year, start_month, m.group("ey"), end_month)

    try:
        start_dt = dt.date(start_year, start_month, start_day)
        end_dt = dt.date(end_year, end_month, end_day)
    except ValueError:
        # 若開頭數字不是合法日期（避免誤割），退回原字串
        return None, title
    rest_title = m.group("rest").lstrip()
    date_range = f"{start_dt.isoformat()} ~ {end_dt.isoformat()}"
    return date_range, rest_title


class NTPCArtCenterParse(ParseInit):
    def __init__(self, item: LexborNode):
        self.item = item

    def get_title(self, *args, **kwargs) -> str | None:
        title = self.item.css_first("a").attrs.get("title")
        _, this_title = extract_date_range(title)
        return this_title

    def get_date(self, *args, **kwargs) -> str | None:
        title = self.item.css_first("a").attrs.get("title")
        date_range, _ = extract_date_range(title)
        return date_range

    def get_address(self, *args, **kwargs) -> str | None:
        pass

    def get_figure(self, *args, **kwargs) -> str | None:
        return self.item.css_first("img").attrs.get("src")

    def get_tags(self, *args, **kwargs) -> list[str] | None:
        pass

    def get_source_url(self, *args, **kwargs) -> str | None:
        href_value = self.item.css_first("a").attrs.get("href")
        if href_value is None:
            return None
        return "https://www.artcenter.ntpc.gov.tw" + href_value
