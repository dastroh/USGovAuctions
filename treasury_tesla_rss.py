#!/usr/bin/env python3
"""Write feed.xml listing Teslas in public U.S. Treasury vehicle auctions.

Setup:  pip install playwright && playwright install --with-deps chromium
Run:    python treasury_tesla_rss.py
"""
import re
import sys
import xml.etree.ElementTree as ET
from email.utils import formatdate
from urllib.parse import urljoin

SOURCES = [
    "https://www.treasury.gov/auctions/treasury/gp/index.html",
    "https://www.appleauctioneeringco.com/ustreasury",
]
MAX_PAGES = 10


def links(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(5000)  # let listings render
    return page.eval_on_selector_all(
        "a[href]", "els => els.map(e => [e.href, e.innerText.trim()])")


def is_treasury_catalog(href):
    h = href.lower()
    return "hibid.com/catalog/" in h and "treasury" in h and "salvage" not in h


def build_feed(items, path="feed.xml"):
    rss = ET.Element("rss", version="2.0")
    ch = ET.SubElement(rss, "channel")
    for tag, text in [("title", "Treasury auction Teslas"),
                      ("link", SOURCES[0]),
                      ("description", "Teslas in Treasury seized vehicle auctions"),
                      ("lastBuildDate", formatdate(usegmt=True))]:
        ET.SubElement(ch, tag).text = text
    for url, title in sorted(items.items()):
        item = ET.SubElement(ch, "item")
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = url
        ET.SubElement(item, "guid").text = url
    ET.ElementTree(rss).write(path, encoding="utf-8", xml_declaration=True)


def main():
    from playwright.sync_api import sync_playwright
    found, catalogs = {}, set()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for src in SOURCES:
            try:
                catalogs |= {h.split("?")[0] for h, _ in links(page, src)
                             if is_treasury_catalog(h)}
            except Exception as e:
                print(f"Could not read {src}: {e}", file=sys.stderr)
        if not catalogs:
            sys.exit("No auction catalogs found; keeping the old feed.")
        for cat in catalogs:
            seen = set()
            for n in range(1, MAX_PAGES + 1):
                url = f"{cat}?q=tesla&apage={n}"
                lots = {h: t for h, t in links(page, url) if "/lot/" in h}
                if not set(lots) - seen:
                    break
                seen |= set(lots)
                for href, text in lots.items():
                    slug = href.split("?")[0].rstrip("/").split("/")[-1]
                    if re.search(r"\btesla\b", f"{slug} {text}", re.I):
                        key = urljoin(cat, href.split("?")[0])
                        found[key] = slug.replace("-", " ").title()
            if not seen:
                sys.exit(f"No lots read from {cat}; keeping the old feed.")
        browser.close()
    build_feed(found)
    print(f"Checked {len(catalogs)} catalog(s), found {len(found)} Tesla(s).")


if __name__ == "__main__":
    main()
