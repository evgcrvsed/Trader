import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import requests
from requests.exceptions import ProxyError, RequestException, SSLError, Timeout

from core.language import TranslatedError
from db.session import get_db
from models import Proxy
from repositories.proxy import ProxyRepository
from schemas.proxy import ProxyCheck, ProxyRead, normalize_proxy
from steam.session import ProxyAdapter

CHECK_URL = 'https://steamcommunity.com/'
CHECK_TIMEOUT = (8, 12)
CHECK_EVERY = timedelta(hours=1)
CHECK_DEAD_EVERY = timedelta(minutes=10)
CHECKS_AT_ONCE = 12

log = logging.getLogger('Прокси')


class ProxyListError(TranslatedError):
    """В списке есть строки, которые не похожи на прокси."""


class ProxyService:
    def get_all(self) -> list[ProxyRead]:
        with get_db() as session:
            return [ProxyRead.model_validate(proxy) for proxy in ProxyRepository(session).get_sorted()]

    def get(self, proxy_id: int) -> ProxyRead | None:
        with get_db() as session:
            proxy = ProxyRepository(session).get_by_id(proxy_id)
            return ProxyRead.model_validate(proxy) if proxy else None

    def get_working(self) -> list[ProxyRead]:
        return [proxy for proxy in self.get_all() if proxy.is_working]

    def save_refusal(self, proxy_id: int, until: datetime | None) -> None:
        """До какого времени Steam просил не частить с этого прокси. None — снова отвечает."""
        with get_db() as session:
            if proxy := ProxyRepository(session).get_by_id(proxy_id):
                proxy.refused_until = until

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
            raise ProxyListError('Не похоже на прокси, строка %s. Нужен вид host:port:логин:пароль', ', '.join(wrong))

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
        return result

    def check_old(self) -> None:
        """Проверяет сразу по нескольку новые прокси и те, что давно не проверяли."""
        now = datetime.now(UTC)
        proxies = [
            proxy for proxy in self.get_all()
            if proxy.checked_at is None or proxy.checked_at < now - (CHECK_EVERY if proxy.is_working else CHECK_DEAD_EVERY)
        ]
        if not proxies:
            return
        with ThreadPoolExecutor(CHECKS_AT_ONCE, thread_name_prefix='proxy') as pool:
            list(pool.map(self.check, proxies))
        proxies = self.get_all()
        log.info('Работают %d из %d', sum(bool(proxy.is_working) for proxy in proxies), len(proxies))

    def forget_checks(self) -> None:
        """Проверить всё заново, не дожидаясь срока."""
        with get_db() as session:
            for proxy in ProxyRepository(session).get_sorted():
                proxy.is_working = proxy.checked_at = None

    @staticmethod
    def _try_connect(url: str) -> ProxyCheck:
        """Текст ошибки requests содержит пароль прокси, поэтому наружу отдаём только свои слова.

        Они лежат в базе, а переводит их кабинет, поэтому ничего в них не подставляем.
        """
        started = time.monotonic()
        try:
            with requests.Session() as session:
                session.mount('https://', ProxyAdapter())
                response = session.get(CHECK_URL, proxies={'https': url}, timeout=CHECK_TIMEOUT)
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
            return ProxyCheck(is_working=False, error='Steam ответил с ошибкой')
        return ProxyCheck(is_working=True, latency=round((time.monotonic() - started) * 1000))


class ProxyWatch:
    """Сам следит, какие прокси живы: новые проверяет сразу, живые раз в час, замолчавшие чаще."""

    def __init__(self) -> None:
        self._changed = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._work, name='proxies', daemon=True).start()

    def wake(self) -> None:
        self._changed.set()

    def _work(self) -> None:
        while True:
            self._changed.clear()
            try:
                ProxyService().check_old()
            except Exception:
                log.exception('Не вышло проверить прокси')
            self._changed.wait(CHECK_DEAD_EVERY.total_seconds())
