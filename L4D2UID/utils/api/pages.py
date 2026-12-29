import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import local

from gsuid_core.logger import logger

_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="l4-pages")
_worker = local()


def _read(url: str, image: bool):
    import cloudscraper

    if not hasattr(_worker, "client"):
        _worker.client = cloudscraper.create_scraper()
    with _worker.client.get(url, timeout=(5, 12), stream=image) as response:
        if response.status_code != 200:
            return response.status_code
        if not image:
            return response.text
        data = bytearray()
        for chunk in response.iter_content(65536):
            if len(data) + len(chunk) > 8 * 1024 * 1024:
                return 413
            data.extend(chunk)
        return bytes(data)


async def fetch(url: str, *, image: bool = False) -> str | bytes | None:
    attempts = 1 if image else 3
    for attempt in range(attempts):
        try:
            result = await asyncio.get_running_loop().run_in_executor(_pool, _read, url, image)
        except ImportError:
            logger.warning("[l4] 缺少 cloudscraper")
            return None
        except OSError as error:
            logger.warning(f"[l4] 页面请求失败 {type(error).__name__}")
        except Exception as error:
            logger.warning(f"[l4] 页面不可用 {type(error).__name__}")
            return None
        else:
            if not isinstance(result, int):
                return result
            if result not in (502, 503, 504):
                logger.warning(f"[l4] HTTP {result}")
                return None
        if attempt + 1 < attempts:
            await asyncio.sleep(attempt + 1)
    return None


async def fetch_html(url: str) -> str | None:
    result = await fetch(url)
    return result if isinstance(result, str) else None
