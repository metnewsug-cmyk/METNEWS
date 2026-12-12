"""Where the wire looks. Every story's credit (src + url) comes from these feeds,
never from the AI, so attribution is always the real outlet and the real link.

cont: africa | americas | europe | mideast | asia | global
kind: news | sport | music | style   (news covers politics, war, economy, tech, climate)
w:    weight, 1.0 = normal. Wire services and big outlets slightly higher.
A feed that fails is skipped and logged; the run carries on.
"""

FEEDS = [
    # Africa (East Africa weighted)
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/world/africa/rss.xml", "cont": "africa", "kind": "news", "w": 1.2},
    {"src": "Nile Post", "url": "https://nilepost.co.ug/feed", "cont": "africa", "kind": "news", "w": 1.1},
    {"src": "Kenyans.co.ke", "url": "https://www.kenyans.co.ke/feeds/news", "cont": "africa", "kind": "news", "w": 1.0},
    {"src": "The Citizen", "url": "https://www.thecitizen.co.tz/tanzania/rss", "cont": "africa", "kind": "news", "w": 1.0},
    {"src": "Africanews", "url": "https://www.africanews.com/feed/rss", "cont": "africa", "kind": "news", "w": 1.0},
    {"src": "Premium Times", "url": "https://www.premiumtimesng.com/feed", "cont": "africa", "kind": "news", "w": 0.9},
    {"src": "TechCabal", "url": "https://techcabal.com/feed/", "cont": "africa", "kind": "news", "w": 1.0},
    {"src": "BBC Sport", "url": "https://feeds.bbci.co.uk/sport/football/african/rss.xml", "cont": "africa", "kind": "sport", "w": 1.0},
    {"src": "OkayAfrica", "url": "https://www.okayafrica.com/feeds/feed.rss", "cont": "africa", "kind": "music", "w": 1.0},
    {"src": "BellaNaija", "url": "https://www.bellanaija.com/feed/", "cont": "africa", "kind": "style", "w": 0.8},

    # Americas
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml", "cont": "americas", "kind": "news", "w": 1.2},
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/world/latin_america/rss.xml", "cont": "americas", "kind": "news", "w": 1.2},
    {"src": "NPR", "url": "https://feeds.npr.org/1001/rss.xml", "cont": "americas", "kind": "news", "w": 1.0},
    {"src": "MercoPress", "url": "https://en.mercopress.com/rss", "cont": "americas", "kind": "news", "w": 0.9},
    {"src": "ESPN", "url": "https://www.espn.com/espn/rss/news", "cont": "americas", "kind": "sport", "w": 1.0},
    {"src": "Billboard", "url": "https://www.billboard.com/feed/", "cont": "americas", "kind": "music", "w": 1.0},

    # Europe
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/world/europe/rss.xml", "cont": "europe", "kind": "news", "w": 1.2},
    {"src": "The Guardian", "url": "https://www.theguardian.com/world/europe-news/rss", "cont": "europe", "kind": "news", "w": 1.1},
    {"src": "DW", "url": "https://rss.dw.com/rdf/rss-en-all", "cont": "europe", "kind": "news", "w": 1.0},
    {"src": "Euronews", "url": "https://www.euronews.com/rss", "cont": "europe", "kind": "news", "w": 0.9},
    {"src": "BBC Sport", "url": "https://feeds.bbci.co.uk/sport/football/rss.xml", "cont": "europe", "kind": "sport", "w": 1.0},
    {"src": "NME", "url": "https://www.nme.com/news/music/feed", "cont": "europe", "kind": "music", "w": 0.9},
    {"src": "The Guardian", "url": "https://www.theguardian.com/fashion/rss", "cont": "europe", "kind": "style", "w": 0.9},

    # Middle East
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml", "cont": "mideast", "kind": "news", "w": 1.2},
    {"src": "The Guardian", "url": "https://www.theguardian.com/world/middleeast/rss", "cont": "mideast", "kind": "news", "w": 1.1},
    {"src": "Al Jazeera", "url": "https://www.aljazeera.com/xml/rss/all.xml", "cont": "mideast", "kind": "news", "w": 1.0},
    {"src": "The Times of Israel", "url": "https://www.timesofisrael.com/feed/", "cont": "mideast", "kind": "news", "w": 0.8},

    # Asia-Pacific
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/world/asia/rss.xml", "cont": "asia", "kind": "news", "w": 1.2},
    {"src": "South China Morning Post", "url": "https://www.scmp.com/rss/91/feed", "cont": "asia", "kind": "news", "w": 1.0},
    {"src": "The Hindu", "url": "https://www.thehindu.com/news/international/feeder/default.rss", "cont": "asia", "kind": "news", "w": 0.9},
    {"src": "ABC News Australia", "url": "https://www.abc.net.au/news/feed/51120/rss.xml", "cont": "asia", "kind": "news", "w": 0.9},
    {"src": "The Straits Times", "url": "https://www.straitstimes.com/news/asia/rss.xml", "cont": "asia", "kind": "news", "w": 0.9},
    {"src": "BBC Sport", "url": "https://feeds.bbci.co.uk/sport/cricket/rss.xml", "cont": "asia", "kind": "sport", "w": 0.8},

    # Global: economy, tech, science, climate
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/business/rss.xml", "cont": "global", "kind": "news", "w": 1.1},
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/technology/rss.xml", "cont": "global", "kind": "news", "w": 1.1},
    {"src": "BBC News", "url": "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "cont": "global", "kind": "news", "w": 1.0},
    {"src": "The Verge", "url": "https://www.theverge.com/rss/index.xml", "cont": "global", "kind": "news", "w": 1.0},
    {"src": "TechCrunch", "url": "https://techcrunch.com/feed/", "cont": "global", "kind": "news", "w": 1.0},
    {"src": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/index", "cont": "global", "kind": "news", "w": 0.9},
    {"src": "The Guardian", "url": "https://www.theguardian.com/environment/rss", "cont": "global", "kind": "news", "w": 0.9},
    {"src": "CNBC", "url": "https://www.cnbc.com/id/100727362/device/rss/rss.html", "cont": "global", "kind": "news", "w": 1.0},
    {"src": "BBC Sport", "url": "https://feeds.bbci.co.uk/sport/rss.xml", "cont": "global", "kind": "sport", "w": 0.9},
    {"src": "Pitchfork", "url": "https://pitchfork.com/feed/feed-news/rss", "cont": "global", "kind": "music", "w": 0.8},
]
