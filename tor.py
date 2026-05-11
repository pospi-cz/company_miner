import logging
import time

import requests
from fake_useragent import UserAgent
from stem import Signal
from stem.control import Controller

# ---------------------------------------------------------------------------
# Logger - jmeno 'AppLogger', soubor app.log na DEBUG, konzole na INFO.
# Guard `if not logger.handlers` zabrani duplicitnimu pridavani handleru
# pri reimportu modulu.
# ---------------------------------------------------------------------------
logger = logging.getLogger('AppLogger')
logger.setLevel(logging.DEBUG)

if not logger.handlers:
    file_handler = logging.FileHandler('app.log')
    file_handler.setLevel(logging.DEBUG)
    file_handler.mode = 'a'

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

# UserAgent instancujeme jednou na urovni modulu, per-request bereme jen .random
_ua = UserAgent(platforms='desktop',
                os=['Windows', 'Linux', 'Ubuntu', 'Chrome OS', 'Mac OS X'])

# Globalni citac uspesnych requestu - kazdych 30 si vyzadame novou IP.
counter = 0


def new_tor_ip(control_port):
    with Controller.from_port(port=control_port) as controller:
        controller.authenticate()
        controller.signal(Signal.NEWNYM)
    time.sleep(5)  # Pockej, aby se IP opravdu zmenila


def getResponseData(url, socks_port=9050, control_port=9051):
    global counter

    proxies = {
        'http': f'socks5h://127.0.0.1:{socks_port}',
        'https': f'socks5h://127.0.0.1:{socks_port}',
    }

    max_attempts = 5
    backoff = 1
    for attempt in range(1, max_attempts + 1):
        try:
            headers = {'User-Agent': _ua.random}
            if counter % 30 == 0:
                with Controller.from_port(port=control_port) as controller:
                    controller.authenticate()
                    controller.signal(Signal.NEWNYM)
                    logger.info('### Nova IP ###')
                time.sleep(5)
            logger.debug(f'URL: {url} @@@ userAgent: {headers["User-Agent"]}')
            response = requests.get(url, proxies=proxies, headers=headers, timeout=30)
            if response.status_code == 200:
                counter += 1
                return response
            logger.warning(
                f'Stranku se nepodarilo nacist: {url} (code={response.status_code}, '
                f'pokus {attempt}/{max_attempts})'
            )
        except requests.RequestException as req_err:
            logger.warning(
                f'Network error pri {url}: {req_err} (pokus {attempt}/{max_attempts})'
            )
        except Exception as err:
            logger.error(f'Neocekavana chyba pri {url}: {err}')
            return None

        if attempt < max_attempts:
            time.sleep(backoff)
            backoff = min(backoff * 2, 16)

    logger.warning(f'Prekrocen pocet pokusu pro {url}')
    return None
