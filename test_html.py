import concurrent.futures

from tor import getResponseData

# Smoke test IP rotace: kazdy "typ" pouziva jinou Tor instanci (jiny SOCKS port).
# api64.ipify.org vraci aktualni vystupni IP - mela by se mezi typy lisit.
urls = [
    {'url': 'typ 1', 'typ': 1, 'socks_port': 9050, 'control_port': 9051},
    {'url': 'typ 2', 'typ': 2, 'socks_port': 9052, 'control_port': 9053},
    {'url': 'typ 3', 'typ': 3, 'socks_port': 9054, 'control_port': 9055},
]


def fetch(url):
    for page in range(1, 10):
        response = getResponseData(
            'https://api64.ipify.org',
            socks_port=url['socks_port'],
            control_port=url['control_port'],
        )
        if response is None:
            print(f'FAIL typ {url["typ"]} (page {page})')
            continue
        print(f'CODE: {response.status_code}, IP: {response.text}, typ: {url["typ"]}')


with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    results = list(executor.map(fetch, urls))

print("Vsechny stranky stazeny.")
