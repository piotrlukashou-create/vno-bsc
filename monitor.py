"""Следит за ценой VNO - BCN (туда-обратно) и пишет в Telegram."""
import datetime
import json
import os
import urllib.parse
import urllib.request

TARGET = 180          # целевая цена в евро, туда-обратно, 1 взрослый
DATES = [             # (туда, обратно)
    ("2027-06-24", "2027-06-27"),
    ("2027-06-24", "2027-06-28"),
    ("2027-06-25", "2027-06-27"),
    ("2027-06-25", "2027-06-28"),
]


def get_json(url, data=None):
    with urllib.request.urlopen(url, data=data, timeout=90) as response:
        return json.load(response)


def cheapest(out_date, back_date):
    params = {
        "engine": "google_flights",
        "departure_id": "VNO",
        "arrival_id": "BCN",
        "outbound_date": out_date,
        "return_date": back_date,
        "type": "1",          # туда и обратно
        "adults": "1",
        "currency": "EUR",
        "hl": "en",
        "deep_search": "true",
        "api_key": os.environ["SERPAPI_KEY"],
    }
    result = get_json("https://serpapi.com/search.json?" + urllib.parse.urlencode(params))
    if "error" in result:
        raise RuntimeError(result["error"])
    offers = result.get("best_flights", []) + result.get("other_flights", [])
    offers = [o for o in offers if "price" in o]
    if not offers:
        raise RuntimeError("цены не найдены")
    best = min(offers, key=lambda o: o["price"])
    airlines = ", ".join(sorted({f["airline"] for f in best["flights"]}))
    stops = len(best["flights"]) - 1
    return best["price"], airlines, stops


def send(text):
    url = "https://api.telegram.org/bot%s/sendMessage" % os.environ["TELEGRAM_TOKEN"]
    data = urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text})
    get_json(url, data.encode())


def main():
    lines, hit, failed = [], False, False
    for out_date, back_date in DATES:
        label = "%s.06 - %s.06" % (out_date[-2:], back_date[-2:])
        try:
            price, airlines, stops = cheapest(out_date, back_date)
        except Exception as error:
            failed = True
            lines.append("%s: ошибка (%s)" % (label, error))
            continue
        mark = ""
        if price <= TARGET:
            hit, mark = True, "  <-- ЦЕЛЬ"
        route = "прямой" if stops == 0 else "пересадок: %d" % stops
        lines.append("%s: %s EUR, %s, туда %s%s" % (label, price, airlines, route, mark))

    report = "\n".join(lines)
    print(report)
    monday = datetime.date.today().weekday() == 0
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if hit or failed or monday or manual:
        title = "Есть цена не выше %d EUR!" % TARGET if hit else "Цены VNO - BCN"
        link = "https://www.google.com/travel/flights/saves"
        send("%s\n\n%s\n\n%s" % (title, report, link))


if __name__ == "__main__":
    main()
