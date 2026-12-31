import logging
import time
from datetime import UTC, datetime

import requests
from requests.exceptions import ProxyError, RequestException, SSLError, Timeout

from db.session import get_db
from models import Proxy
from repositories.proxy import ProxyRepository
from schemas.proxy import ProxyCheck, ProxyRead, normalize_proxy

CHECK_URL = 'https://steamcommunity.com/'
CHECK_TIMEOUT = (8, 12)

log = logging.getLogger('Прокси')


class ProxyListError(Exception):
    """В списке есть строки, которые не похожи на прокси."""


class ProxyService:
    def get_all(self) -> list[ProxyRead]:
        with get_db() as session:
            return [ProxyRead.model_validate(proxy) for proxy in ProxyRepository(session).get_sorted()]

    def get(self, proxy_id: int) -> ProxyRead | None:
        with get_db() as session:
            proxy = ProxyRepository(session).get_by_id(proxy_id)
            return ProxyRead.model_validate(proxy) if proxy else None

    def save_list(self, text: str) -> None:
        """Заменяет список. У строк, которые не менялись, результат проверки остаётся."""
        urls, wrong = [], []
        for number, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                urls.append(normalize_proxy(line))
            except ValueError:
                wrong.append(str(number))
        if wrong:
            raise ProxyListError(f'Не похоже на прокси, строка {", ".join(wrong)}. Нужен вид host:port:логин:пароль')

        with get_db() as session:
            repo = ProxyRepository(session)
            known = {proxy.url: proxy for proxy in repo.get_sorted()}
            for url, proxy in known.items():
                if url not in urls:
                    repo.delete(proxy)
            for url in dict.fromkeys(urls):
                if url not in known:
                    repo.add(Proxy(url=url))

    def check(self, proxy: ProxyRead) -> ProxyCheck:
        """Проверяет, пускает ли прокси в Steam, и запоминает результат."""
        result = self._try_connect(proxy.url)
        if not result.is_working and proxy.url.startswith('http://'):
            socks = proxy.with_scheme('socks5h')
            if (socks_result := self._try_connect(socks.url)).is_working:
                proxy, result = socks, socks_result

        with get_db() as session:
            if saved := ProxyRepository(session).get_by_id(proxy.id):
                saved.url = proxy.url
                saved.is_working = result.is_working
                saved.latency = result.latency
                saved.error = result.error
                saved.checked_at = datetime.now(UTC)
        if not result.is_working:
            log.warning('%s: %s', proxy.label, result.error)
        return result

    @staticmethod
    def _try_connect(url: str) -> ProxyCheck:
        """Текст ошибки requests содержит пароль прокси, поэтому наружу отдаём только свои слова."""
        started = time.monotonic()
        try:
            response = requests.get(CHECK_URL, proxies={'http': url, 'https': url}, timeout=CHECK_TIMEOUT)
        except Timeout:
            return ProxyCheck(is_working=False, error='молчит: выключен или привязан к другому IP')
        except ProxyError as error:
            reason = 'неверный логин или пароль' if '407' in str(error) else 'порт закрыт'
            return ProxyCheck(is_working=False, error=reason)
        except SSLError:
            return ProxyCheck(is_working=False, error='подменяет сертификат Steam')
        except (RequestException, ValueError):
            return ProxyCheck(is_working=False, error='не отвечает')

        if not response.ok:
            return ProxyCheck(is_working=False, error=f'Steam ответил {response.status_code}')
        return ProxyCheck(is_working=True, latency=round((time.monotonic() - started) * 1000))
