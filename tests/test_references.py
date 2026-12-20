from gtfs_jp_kit.checks import references


def codes(findings):
    return sorted(f.code for f in findings)


def test_fixture_clean(tozai):
    for check in (
        references.attributions,
        references.stop_coordinates,
        references.fare_rules,
        references.frequencies,
        references.trip_symbols,
    ):
        assert list(check(tozai)) == []


def test_attribution_role(make_feed):
    feed = make_feed(
        attributions="organization_name,is_producer,is_operator\n東西市,1,\n運行会社,0,0\n"
    )
    assert [(f.code, f.line) for f in references.attributions(feed)] == [("attribution-role", 3)]


def test_swapped_coordinates(make_feed):
    stops = "stop_id,stop_name,stop_lat,stop_lon,location_type\nS1,駅,138.2,36.1,0\nS2,駅,0,0,0\n"
    found = list(references.stop_coordinates(make_feed(stops=stops)))
    assert len(found) == 2
    assert "swapped" in found[0].message and "swapped" not in found[1].message


def test_fare_rule_references(make_feed):
    rules = "fare_id,route_id,origin_id\nF200,R1,Z1\nNOPE,R9,Z9\n"
    found = list(references.fare_rules(make_feed(fare_rules=rules)))
    assert [f.field for f in found] == ["fare_id", "route_id", "origin_id"]


def test_symbol_without_desc(make_feed):
    trips = "route_id,service_id,trip_id,jp_trip_desc_symbol\nR1,WD,T1,◆\nR1,WD,T2,◆\n"
    assert codes(references.trip_symbols(make_feed(trips=trips))) == ["trip-symbol-without-desc"]


FARES_V2_OK = dict(
    rider_categories="rider_category_id,rider_category_name,is_default_fare_category\n"
    "ADULT,大人,1\nCHILD,こども,0\n",
    fare_media="fare_media_id,fare_media_name,fare_media_type\nCASH,現金,0\nIC,交通系IC,2\n",
    fare_products="fare_product_id,fare_product_name,rider_category_id,fare_media_id,amount,currency\n"
    "P200,大人 200円,ADULT,CASH,200,JPY\nP200,大人 200円,ADULT,IC,196,JPY\n"
    "P100,こども 100円,CHILD,,100,JPY\nP_XFER,乗継割引,,IC,-50,JPY\n",
    networks="network_id,network_name\nCITY,市内線\n",
    route_networks="network_id,route_id\nCITY,R1\nCITY,R2\n",
    areas="area_id,area_name\nA_EKI,東西駅前\n",
    stop_areas="area_id,stop_id\nA_EKI,ST_EKI\n",
    timeframes="timeframe_group_id,start_time,end_time,service_id\n"
    "DAY,06:00:00,20:00:00,WD\nDAY,06:00:00,20:00:00,SA\n",
    fare_leg_rules="leg_group_id,network_id,from_area_id,to_area_id,from_timeframe_group_id,"
    "to_timeframe_group_id,fare_product_id\n"
    "BUS,CITY,A_EKI,,DAY,,P200\nBUS,CITY,,,,,P100\n",
    fare_transfer_rules="from_leg_group_id,to_leg_group_id,transfer_count,duration_limit,"
    "duration_limit_type,fare_transfer_type,fare_product_id\nBUS,BUS,1,3600,1,0,P_XFER\n",
    fare_leg_join_rules="from_network_id,to_network_id,from_stop_id,to_stop_id\n"
    "CITY,CITY,ST_EKI,ST_EKI\n",
)


def test_fares_v2_clean(make_feed, tozai):
    assert list(references.fares_v2(make_feed(**FARES_V2_OK))) == []
    assert list(references.fares_v2(tozai)) == []  # no Fares V2 files: nothing to do


def test_fares_v2_unknown_ids(make_feed):
    files = dict(FARES_V2_OK)
    files["fare_products"] += "P300,大人 300円,SENIOR,QR,300,JPY\n"
    files["fare_leg_rules"] += "BUS,LIMITED,A_NONE,A_EKI,LATE,NIGHT,P999\n"
    files["fare_transfer_rules"] += "BUS,RAIL,1,3600,1,0,P_NONE\n"
    files["timeframes"] += "NIGHT,20:00:00,24:00:00,HOLIDAY\n"
    files["stop_areas"] += "A_EKI,ST_NONE\n"
    files["route_networks"] += "EXPRESS,R9\n"
    files["fare_leg_join_rules"] += "CITY,LIMITED,ST_EKI,ST_NONE\n"
    found = list(references.fares_v2(make_feed(**files)))
    assert {f.code for f in found} == {"fares-v2-reference"}
    assert {f.severity for f in found} == {"error"}
    assert sorted((f.file, f.field) for f in found) == sorted(
        [
            ("fare_products.txt", "rider_category_id"),
            ("fare_products.txt", "fare_media_id"),
            ("fare_leg_rules.txt", "network_id"),
            ("fare_leg_rules.txt", "from_area_id"),
            ("fare_leg_rules.txt", "from_timeframe_group_id"),
            ("fare_leg_rules.txt", "fare_product_id"),
            ("fare_transfer_rules.txt", "to_leg_group_id"),
            ("fare_transfer_rules.txt", "fare_product_id"),
            ("timeframes.txt", "service_id"),
            ("stop_areas.txt", "stop_id"),
            ("route_networks.txt", "network_id"),
            ("route_networks.txt", "route_id"),
            ("fare_leg_join_rules.txt", "to_network_id"),
            ("fare_leg_join_rules.txt", "to_stop_id"),
        ]
    )
    leg = [f for f in found if f.file == "fare_leg_rules.txt"]
    assert {f.line for f in leg} == {4}
    net = next(f for f in leg if f.field == "network_id")
    assert "routes.txt network_id or networks.txt network_id" in net.message
    assert "「LIMITED」" in net.message_ja


def test_fares_v2_network_from_routes(make_feed):
    """network_id may come from routes.network_id instead of networks.txt."""
    routes = (
        "route_id,agency_id,route_short_name,route_long_name,route_type,network_id\n"
        "R1,5000020999990,1,東西駅前～市民病院,3,CITY\n"
    )
    rules = "network_id,fare_product_id\nCITY,P200\n"
    products = "fare_product_id,amount,currency\nP200,200,JPY\n"
    feed = make_feed(routes=routes, fare_leg_rules=rules, fare_products=products)
    assert list(references.fares_v2(feed)) == []


def test_fares_v2_missing_target_file(make_feed):
    """A reference to a file that is not in the feed is reported too."""
    rules = "from_area_id,fare_product_id\nA_EKI,P200\n"
    found = list(references.fares_v2(make_feed(fare_leg_rules=rules)))
    assert sorted(f.field for f in found) == ["fare_product_id", "from_area_id"]
