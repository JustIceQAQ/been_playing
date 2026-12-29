from helpers.storage.coordinate import Coordinate, GeoPoint, GoogleMaps, OpenStreetMap, Wiki
from helpers.storage.helper import Information
from helpers.symbol.taiwan import Taiwan
from helpers.symbol.venue import VenueType


class NTPCArtCenterInformation:
    @staticmethod
    def get_information() -> Information:

        return Information(
            location_code=Taiwan.new_taipei.banqiao_65000010,
            fullname="新北市藝文中心",
            code_name="NTPCArtCenter",
            external_link="https://www.artcenter.ntpc.gov.tw/",
            branch_coordinates=Coordinate(
                geo_point=GeoPoint(raw_coordinates="25.026073279730664, 121.47225541009566"),
                open_street_map=OpenStreetMap(osm_url="https://www.openstreetmap.org/way/317026665"),
                wiki=Wiki(
                    wikidata=None,
                    wikipedia=None,
                ),
                google_maps=GoogleMaps(plus_code="2FGC+CW 忠翠里 新北市板橋區"),
            ),
            venue_type=VenueType.MUSEUM,
        )
