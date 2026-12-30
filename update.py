"""Reads today's prices from saudigoldprice.com and saves them in live.json."""
import json, re, sys, urllib.request
from html.parser import HTMLParser

URL = "https://saudigoldprice.com/"


class Rows(HTMLParser):
    """Collects rows as lists of cell text, plus all the page's text.

    The site builds its tables from divs (divTableRow, divTableCell), so both
    those and real table tags count.
    """

    def __init__(self):
        super().__init__()
        self.rows, self.text, self.cell, self.skip = [], [], None, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        cls = dict(attrs).get("class") or ""
        if tag == "tr" or "divTableRow" in cls:
            self.rows.append([])
        if tag in ("td", "th") or "divTableCell" in cls or "divTableHead" in cls:
            if not self.rows:
                self.rows.append([])
            self.rows[-1].append("")
            self.cell = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag in ("td", "th", "tr", "table", "div"):
            self.cell = None

    def handle_data(self, data):
        if self.skip:
            return
        self.text.append(data)
        if self.cell:
            self.rows[-1][-1] += data


def num(s):
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s)
    return float(m[0].replace(",", "")) if m else None


def unit(label):
    """The app's id for a row of the site, or None."""
    k = re.search(r"عيار\s*(\d+)", label)
    if "جني" in label:
        return f"p{k[1]}" if k else None
    if "سبيك" in label:
        if "كيلو" in label:
            return "b500" if "نصف" in label else "b1000"
        if "أونصة" in label:
            return "ozhalf" if "نصف" in label else "ozbar"
        if "أوقية" in label:
            return "awqiya"
        if "تولة" in label:
            return "tola"
        g = re.search(r"(\d+(?:\.\d+)?)\s*جرام", label)
        return "b" + g[1].replace(".", "_") if g else None
    if "أونصة" in label:
        return "oz" if "بيع" in label else None
    if "جرام" in label and k:
        return f"g{k[1]}"
    return None


KNOWN = set("g24 g22 g21 g18 g14 oz b1 b2_5 b5 b10 b20 b50 b100 b500 b1000 tola ozhalf ozbar awqiya p21 p22 p24 n22 n21 n18 u22 u21 u18".split())


def parse(html):
    p = Rows()
    p.feed(html)
    text = " ".join(" ".join(p.text).split())
    units, days = {}, {}
    for r in p.rows:
        r = [" ".join(c.split()) for c in r]
        if len(r) < 2:
            continue
        if re.fullmatch(r"\d{4}-\d\d-\d\d", r[0]):
            days[r[0]] = num(r[1])
            continue
        shop = re.fullmatch(r"عيار\s*(\d+)", r[0])
        if shop and len(r) >= 3:
            found = {"u" + shop[1]: num(r[1]), "n" + shop[1]: num(r[2])}
        else:
            found = {unit(r[0]): num(r[1])}
        for i, v in found.items():
            if i in KNOWN and v and i not in units:
                units[i] = v
    d = re.search(r"(\d{4})/(\d\d)/(\d\d)", text)
    t = re.search(r"(\d\d):(\d\d):\d\d\s*([ap])m", text, re.I)
    if not d or not t:
        raise ValueError("date or time not found on the page")
    hour = int(t[1]) % 12 + (12 if t[3].lower() == "p" else 0)
    g = units.get("g24")
    if not g or abs(units.get("g21", 0) / (g * 0.875) - 1) > 0.01 or abs(units.get("oz", 0) / (g * 31.1035) - 1) > 0.01:
        raise ValueError(f"prices failed the sanity check: {units}, {len(p.rows)} rows found")
    return "-".join(d.groups()), f"{hour:02}:{t[2]}", units, days


def main():
    if len(sys.argv) > 1:
        html = open(sys.argv[1], encoding="utf-8").read()
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "gold-tracker (personal price tracker)"})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    date, time, units, days = parse(html)
    live = json.load(open("live.json", encoding="utf-8"))
    for d, g in days.items():
        if g and d != date:
            live.setdefault(d, {"g24": g})
    old = live.get(date, {})
    if old.get("time", "") <= time:
        live[date] = {"g24": units["g24"], "time": time, "units": units}
    with open("live.json", "w", encoding="utf-8") as f:
        f.write("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(live[k])}" for k in sorted(live)) + "\n}\n")
    print(date, time, units["g24"], len(units), "prices")


if __name__ == "__main__":
    main()
