import requests
from bs4 import BeautifulSoup
import time
from urllib.parse import urlparse, urljoin, urlunparse
import logging
from database import CrawlerDatabase

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

SEED_URLS = [
    "https://en.wikipedia.org/wiki/Web_search_engine",
    "https://en.wikipedia.org/wiki/Python_(programming_language)",
    "https://en.wikipedia.org/wiki/Machine_learning",
    "https://en.wikipedia.org/wiki/History_of_the_Internet",
    "https://en.wikipedia.org/wiki/Data_structure"
]

MAX_PAGES_TO_CRAWL = 50
OUTPUT_FILE = "crawled_data.json"
DB_FILE = "crawler.db"
DELAY_BETWEEN_REQUESTS = 1  
USER_AGENT = "Mozilla/5.0 (compatible; NexusSearchCrawler/1.0; Educational purpose)"

class WebCrawler:
    def __init__(self, seed_urls=None, max_pages=50, delay=1, db_file=DB_FILE):
        self.seed_urls = seed_urls or SEED_URLS
        self.max_pages = max_pages
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
        self.db = CrawlerDatabase(db_file)
        self.crawled_count = 0
    
    def submit_url(self, url):
        """Submit a URL to be crawled (avoiding duplicates)."""
        url = url.rstrip('/')  
        url = self.normalize_url(url)
        
        if not self.is_valid_url(url):
            return False
            
        return self.db.submit_url(url)
    
    def submit_sitemap(self, sitemap_url):
        """Submit URLs from a sitemap."""
        try:
            response = self.session.get(sitemap_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'xml')
            urls = []
            for loc in soup.find_all('loc'):
                if loc.string and self.is_valid_url(loc.string):
                    urls.append(loc.string)
            
            # Submit URLs in batch
            count = self.db.submit_multiple_urls(urls)
            logger.info(f"Submitted {count} URLs from sitemap {sitemap_url}")
            return count
        except Exception as e:
            logger.error(f"Error processing sitemap {sitemap_url}: {e}")
            return 0
    
    def normalize_url(self, url):
        """Normalize URL to avoid duplicates."""
        parsed = urlparse(url)
        normalized = urlunparse((
            parsed.scheme, 
            parsed.netloc.lower(), 
            parsed.path, 
            parsed.params, 
            parsed.query, 
            ''  
        ))
        return normalized
    
    def is_valid_url(self, url):
        """Check if URL is valid and should be crawled."""
        try:
            parsed = urlparse(url)
            
            if not parsed.scheme or not parsed.netloc:
                return False
            
            if parsed.scheme not in ['http', 'https']:
                return False
            
            allowed_domains = ['en.wikipedia.org', 'wikipedia.org']
            domain = parsed.netloc.lower()
            
            return any(domain == allowed or domain.endswith('.' + allowed) 
                      for allowed in allowed_domains)
            
        except Exception:
            return False
    
    def get_page_content(self, url):
        """Download and parse a single page."""
        try:
            time.sleep(self.delay)
            
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                logger.warning(f"Non-HTML content at {url}: {content_type}")
                return None
            
            html = response.text
            soup = BeautifulSoup(html, 'html.parser')
            
            title_tag = soup.find('title')
            title = title_tag.string.strip() if title_tag and title_tag.string else "No Title"
            
            content = self.extract_content(soup, url)
            
            links = self.extract_links(soup, url)
            
            return {
                'url': url,
                'title': title,
                'content': content,
                'html': html,
                'links': links
            }
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error for {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error crawling {url}: {e}")
            return None
    
    def extract_content(self, soup, url):
        """Extract meaningful text content from the page."""
        if 'wikipedia.org' in url:
            content_div = soup.find(id='mw-content-text')
            if content_div:
                for element in content_div.find_all(['table', 'div', 'sup'], 
                                                  class_=['navbox', 'reflist', 'reference', 'infobox']):
                    element.decompose()
                
                for element in content_div.find_all(['script', 'style']):
                    element.decompose()
                
                return content_div.get_text(separator=' ', strip=True)
        
        for element in soup.find_all(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        
        main_content = soup.find('main') or soup.find('article') or soup.find('body')
        if main_content:
            return main_content.get_text(separator=' ', strip=True)
        
        return soup.get_text(separator=' ', strip=True)
    
    def extract_links(self, soup, base_url):
        """Extract all valid links from the page."""
        links = []
        for a_tag in soup.find_all('a', href=True):
            href = a_tag.get('href')
            if not href:
                continue
            
            full_url = urljoin(base_url, href)
            full_url = self.normalize_url(full_url)
            
            if self.is_valid_url(full_url):
                links.append(full_url)
        
        return list(set(links))  
    
    def save_page(self, page_data):
        """Save crawled page to database."""
        success = self.db.save_page(page_data)
        
        if success:
            valid_links = []
            for link in page_data.get('links', []):
                if self.is_valid_url(link):
                    valid_links.append(link)
            
            if valid_links:
                self.db.submit_multiple_urls(valid_links)
        
        return success
    
    def get_next_url(self):
        """Get the next URL to crawl."""
        return self.db.get_next_url()
    
    def crawl(self):
        """Main crawling loop."""
        logger.info("Starting web crawler...")
        
        seed_count = self.db.submit_multiple_urls(self.seed_urls)
        logger.info(f"Submitted {seed_count} seed URLs")
        
        self.crawled_count = 0
        
        while self.crawled_count < self.max_pages:
            url = self.get_next_url()
            if not url:
                logger.info("No more URLs to crawl")
                break
            
            logger.info(f"Crawling ({self.crawled_count + 1}/{self.max_pages}): {url}")
            
            self.db.update_url_status(url, 'crawling')
            
            page_data = self.get_page_content(url)
            
            if page_data:
                if self.save_page(page_data):
                    self.crawled_count += 1
                    logger.info(f"Successfully crawled: {page_data['title']}")
                else:
                    logger.error(f"Failed to save page data for: {url}")
                    self.db.update_url_status(url, 'failed')
            else:
                self.db.update_url_status(url, 'failed')
                logger.warning(f"Failed to crawl: {url}")
        
        # Export to JSON
        self.export_to_json()
        logger.info(f"Crawling completed. Processed {self.crawled_count} pages.")
    
    def export_to_json(self):
        """Export crawled data to JSON file."""
        return self.db.export_to_json(OUTPUT_FILE)
    
    def get_stats(self):
        """Get crawling statistics."""
        return self.db.get_stats()
    
    def __del__(self):
        """Close database connection."""
        if hasattr(self, 'db'):
            self.db.close()


def crawl():
    """Legacy function for backward compatibility."""
    crawler = WebCrawler(seed_urls=SEED_URLS, max_pages=MAX_PAGES_TO_CRAWL)
    crawler.crawl()
    
    stats = crawler.get_stats()
    logger.info("Crawling Statistics:")
    for key, value in stats.items():
        logger.info(f"  {key}: {value}")


if __name__ == "__main__":
    crawl()