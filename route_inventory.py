"""SmartAPI method/path/SDK alias inventory and optional upstream source.

The independent SDK and proxy-policy tests verify this metadata.
"""

# (method, path, SDK route keys, upstream source or None for local-only)
SPECS = [
    ("POST", "/rest/auth/angelbroking/user/v1/loginByPassword", "api.login", None),
    ("POST", "/rest/secure/angelbroking/user/v1/logout", "api.logout", None),
    ("POST", "/rest/auth/angelbroking/jwt/v1/generateTokens", "api.token, api.refresh", None),
    ("GET", "/rest/secure/angelbroking/user/v1/getProfile", "api.user.profile", None),
    ("POST", "/rest/secure/angelbroking/order/v1/placeOrder", "api.order.place, api.order.placefullresponse", "order_data"),
    ("POST", "/rest/secure/angelbroking/order/v1/modifyOrder", "api.order.modify", "order_data"),
    ("POST", "/rest/secure/angelbroking/order/v1/cancelOrder", "api.order.cancel", "order_data"),
    ("GET", "/rest/secure/angelbroking/order/v1/getOrderBook", "api.order.book", "order_data"),
    ("POST", "/rest/secure/angelbroking/order/v1/getLtpData", "api.ltp.data", "market_data_source"),
    ("GET", "/rest/secure/angelbroking/order/v1/getTradeBook", "api.trade.book", "order_data"),
    ("GET", "/rest/secure/angelbroking/user/v1/getRMS", "api.rms.limit", "account_data"),
    ("GET", "/rest/secure/angelbroking/portfolio/v1/getHolding", "api.holding", "order_data"),
    ("GET", "/rest/secure/angelbroking/order/v1/getPosition", "api.position", "order_data"),
    ("POST", "/rest/secure/angelbroking/order/v1/convertPosition", "api.convert.position", "order_data"),
    ("POST", "/gtt-service/rest/secure/angelbroking/gtt/v1/createRule", "api.gtt.create", None),
    ("POST", "/gtt-service/rest/secure/angelbroking/gtt/v1/modifyRule", "api.gtt.modify", None),
    ("POST", "/gtt-service/rest/secure/angelbroking/gtt/v1/cancelRule", "api.gtt.cancel", None),
    ("POST", "/rest/secure/angelbroking/gtt/v1/ruleDetails", "api.gtt.details", None),
    ("POST", "/rest/secure/angelbroking/gtt/v1/ruleList", "api.gtt.list", None),
    ("POST", "/rest/secure/angelbroking/historical/v1/getCandleData", "api.candle.data", "market_data_source"),
    ("POST", "/rest/secure/angelbroking/historical/v1/getOIData", "api.oi.data", "market_data_source"),
    ("POST", "/rest/secure/angelbroking/market/v1/quote", "api.market.data", "market_data_source"),
    ("POST", "/rest/secure/angelbroking/order/v1/searchScrip", "api.search.scrip", None),
    ("GET", "/rest/secure/angelbroking/portfolio/v1/getAllHolding", "api.allholding", "order_data"),
    ("GET", "/rest/secure/angelbroking/order/v1/details/{order_id}", "api.individual.order.details", "order_data"),
    ("POST", "/rest/secure/angelbroking/margin/v1/batch", "api.margin.api", "account_data"),
    ("POST", "/rest/secure/angelbroking/brokerage/v1/estimateCharges", "api.estimateCharges", None),
    ("POST", "/rest/secure/angelbroking/edis/v1/verifyDis", "api.verifyDis", None),
    ("POST", "/rest/secure/angelbroking/edis/v1/generateTPIN", "api.generateTPIN", None),
    ("POST", "/rest/secure/angelbroking/edis/v1/getTranStatus", "api.getTranStatus", None),
    ("POST", "/rest/secure/angelbroking/marketData/v1/optionGreek", "api.optionGreek", None),
    ("POST", "/rest/secure/angelbroking/marketData/v1/gainersLosers", "api.gainersLosers", None),
    ("GET", "/rest/secure/angelbroking/marketData/v1/putCallRatio", "api.putCallRatio", None),
    ("POST", "/rest/secure/angelbroking/marketData/v1/OIBuildup", "api.oIBuildup", None),
    ("GET", "/rest/secure/angelbroking/marketData/v1/nseIntraday", "api.nseIntraday", None),
    ("GET", "/rest/secure/angelbroking/marketData/v1/bseIntraday", "api.bseIntraday", None),
]
SDK_ROUTES = [(method, path, keys) for method, path, keys, _ in SPECS]
PROXY_ROUTES = {path: (method, source) for method, path, _, source in SPECS if source is not None}
