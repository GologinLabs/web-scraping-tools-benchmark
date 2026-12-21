TARGETS = {
    "static": "https://books.toscrape.com/catalogue/page-1.html",
    "spa": "https://quotes.toscrape.com/scroll",
    "decathlon": "https://www.decathlon.co.uk/p/mens-mountain-and-trekking-padded-and-hooded-jacket-mt500-10degc/331150/c98c98m8619766",
    "bayut": "https://www.bayut.com/property/details-12407213.html",
    "login": "https://quotes.toscrape.com/login",
    "ip": "https://httpbin.org/ip",
}


def target_from_args(argv, default="static"):
    name = argv[1] if len(argv) > 1 else default
    return TARGETS.get(name, name)
