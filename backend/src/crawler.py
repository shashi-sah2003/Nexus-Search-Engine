import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import urlparse, urljoin

SEED_URLS = [
    "https://en.wikipedia.org/wiki/Web_search_engine",
    "https://en.wikipedia.org/wiki/Python_(programming_language)",
    "https://en.wikipedia.org/wiki/Machine_learning",
    "https://en.wikipedia.org/wiki/History_of_the_Internet",
    "https://en.wikipedia.org/wiki/Data_structure"
]

MAX_PAGES_TO_CRAWL = 50

OUTPUT_FILE = "crawled_data.json"

def is_valid_url(url, base_domain):
    """
    Checking if a URL is valid and belongs to the base domain.
    Just wanted to stay within the wikipedia domain for the sake of simplicity.
    """

    parsed_url = urlparse(url)
    return bool(parsed_url.scheme) and bool(parsed_url.netloc) and parsed_url.netloc == base_domain


def crawl():
    """
    Starts from SEED_URLS and follows the links.
    """
    print("Starting Crawler...")
    pages_to_crawl = list(SEED_URLS)
    crawled_urls = set()
    crawled_data = []
    base_domain = urlparse(SEED_URLS[0]).netloc

    while pages_to_crawl and len(crawled_urls) < MAX_PAGES_TO_CRAWL:
        url = pages_to_crawl.pop(0)
        if url in crawled_urls:
            continue
            
        try:
            response = requests.get(url, timeout=5)
            if response.status_code != 200:
                print(f"Failed to fetch {url}. Status code: {response.status_code}")
                continue

            crawled_urls.add(url)
            print(f"Crawling ({len(crawled_data) + 1}/{MAX_PAGES_TO_CRAWL}): {url}")

            soup = BeautifulSoup(response.content, 'html.parser')

            title = soup.title.string if soup.title else "No Title"

            content_div = soup.find(id='mw-content-text')
            text_content =""
            if content_div:
                for element in content_div.find_all(['table', 'div', 'sup'], class_=['navbox', 'reflist', 'reference']):
                    element.decompose()
                text_content = content_div.get_text(separator=' ', strip=True)

            links=[]
            for a_tag in soup.find_all('a', href=True):
                href = a_tag['href']
                full_url = urljoin(url, href)
                if is_valid_url(full_url, base_domain) and full_url not in crawled_urls:
                    links.append(full_url)
                    if full_url not in pages_to_crawl:
                        pages_to_crawl.append(full_url)
            
            crawled_data.append({
                "url": url,
                "title": title,
                "content": text_content,
                "links": list(set(links))
            })
        
        except requests.RequestException as e:
            print(f"Error crawling {url}: {e}")
    
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(crawled_data, f, indent=4, ensure_ascii=False)
    
    print(f"Crawling completed. Saved {len(crawled_data)} pages to {OUTPUT_FILE}")

if __name__ == "__main__":
    crawl()