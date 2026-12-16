import webbrowser
from urllib.parse import quote_plus
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
}


def open_website(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    webbrowser.open(url)
    return f"تم فتح الموقع في المتصفح: {url}"


def fetch_webpage_text(url: str, max_chars: int = 2500) -> str:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav"]):
        tag.decompose()
    title = soup.title.string.strip() if soup.title and soup.title.string else url
    text = " ".join(soup.get_text(separator=" ").split())
    return f"عنوان الصفحة: {title}\n\nالمحتوى:\n{text[:max_chars]}"


def search_web(query: str, max_results: int = 5) -> str:
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    results = []
    for item in soup.select(".result")[:max_results]:
        title_el = item.select_one(".result__a")
        snippet_el = item.select_one(".result__snippet")
        if title_el:
            t = title_el.get_text(strip=True)
            href = title_el.get("href", "")
            snip = snippet_el.get_text(strip=True) if snippet_el else ""
            results.append(f"- {t}\n  {snip}\n  {href}")
    if not results:
        return "لم أجد نتائج مباشرة للبحث."
    return "نتائج البحث:\n" + "\n".join(results)
