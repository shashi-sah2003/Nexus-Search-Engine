import sqlite3
import json
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class CrawlerDatabase:
    """Database manager for web crawler operations."""
    
    def __init__(self, db_file: str = "crawler.db"):
        """Initialize database connection and create tables if needed."""
        self.db_file = db_file
        self.conn = None
        self.cursor = None
        self.connect()
        self.create_tables()
    
    def connect(self):
        """Establish database connection."""
        try:
            self.conn = sqlite3.connect(self.db_file)
            self.cursor = self.conn.cursor()
            self.cursor.execute("PRAGMA foreign_keys = ON")
            logger.info(f"Connected to database: {self.db_file}")
        except sqlite3.Error as e:
            logger.error(f"Error connecting to database: {e}")
            raise
    
    def create_tables(self):
        """Create necessary tables for the crawler."""
        try:
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS urls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT UNIQUE NOT NULL,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS pages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT UNIQUE NOT NULL,
                    title TEXT,
                    content TEXT,
                    html TEXT,
                    forward_links TEXT,  -- JSON array of URLs this page links to
                    crawled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (url) REFERENCES urls (url)
                )
            ''')
            
            self.conn.commit()
            logger.info("Database tables created successfully")
            
        except sqlite3.Error as e:
            logger.error(f"Error creating tables: {e}")
            raise
    
    def submit_url(self, url: str) -> bool:
        """Submit a URL to be crawled (avoiding duplicates)."""
        try:
            self.cursor.execute("INSERT OR IGNORE INTO urls (url) VALUES (?)", (url,))
            self.conn.commit()
            return self.cursor.rowcount > 0
        except sqlite3.Error as e:
            logger.error(f"Database error when submitting URL {url}: {e}")
            return False
    
    def submit_multiple_urls(self, urls: List[str]) -> int:
        """Submit multiple URLs at once for better performance."""
        try:
            url_tuples = [(url,) for url in urls]
            self.cursor.executemany("INSERT OR IGNORE INTO urls (url) VALUES (?)", url_tuples)
            self.conn.commit()
            return self.cursor.rowcount
        except sqlite3.Error as e:
            logger.error(f"Database error when submitting multiple URLs: {e}")
            return 0
    
    def get_next_url(self) -> Optional[str]:
        """Get the next URL to crawl."""
        try:
            self.cursor.execute('''
                SELECT url FROM urls 
                WHERE status = 'pending' 
                ORDER BY created_at ASC 
                LIMIT 1
            ''')
            result = self.cursor.fetchone()
            return result[0] if result else None
        except sqlite3.Error as e:
            logger.error(f"Database error getting next URL: {e}")
            return None
    
    def update_url_status(self, url: str, status: str):
        """Update the status of a URL."""
        try:
            self.cursor.execute(
                "UPDATE urls SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE url = ?", 
                (status, url)
            )
            self.conn.commit()
        except sqlite3.Error as e:
            logger.error(f"Database error updating URL status {url}: {e}")
    
    def save_page(self, page_data: Dict[str, Any]) -> bool:
        """Save crawled page data to database."""
        try:
            self.cursor.execute('''
                INSERT OR REPLACE INTO pages (url, title, content, html, forward_links)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                page_data['url'],
                page_data['title'],
                page_data['content'],
                page_data.get('html', ''),
                json.dumps(page_data.get('links', []))
            ))
            
            self.update_url_status(page_data['url'], 'crawled')
            
            return True
            
        except sqlite3.Error as e:
            logger.error(f"Database error saving page {page_data['url']}: {e}")
            return False
    
    def get_all_pages(self) -> List[Dict[str, Any]]:
        """Retrieve all crawled pages."""
        try:
            self.cursor.execute('''
                SELECT url, title, content, forward_links, crawled_at
                FROM pages 
                ORDER BY crawled_at
            ''')
            
            pages = []
            for row in self.cursor.fetchall():
                url, title, content, forward_links, crawled_at = row
                pages.append({
                    'url': url,
                    'title': title,
                    'content': content,
                    'links': json.loads(forward_links) if forward_links else [],
                    'crawled_at': crawled_at
                })
            
            return pages
            
        except sqlite3.Error as e:
            logger.error(f"Database error retrieving pages: {e}")
            return []
    
    def get_page_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        """Get a specific page by URL."""
        try:
            self.cursor.execute('''
                SELECT url, title, content, forward_links, crawled_at
                FROM pages 
                WHERE url = ?
            ''', (url,))
            
            row = self.cursor.fetchone()
            if row:
                url, title, content, forward_links, crawled_at = row
                return {
                    'url': url,
                    'title': title,
                    'content': content,
                    'links': json.loads(forward_links) if forward_links else [],
                    'crawled_at': crawled_at
                }
            return None
            
        except sqlite3.Error as e:
            logger.error(f"Database error retrieving page {url}: {e}")
            return None
    
    def get_stats(self) -> Dict[str, int]:
        """Get crawling statistics."""
        stats = {}
        
        try:
            self.cursor.execute("SELECT status, COUNT(*) FROM urls GROUP BY status")
            for status, count in self.cursor.fetchall():
                stats[f"urls_{status}"] = count
            
            self.cursor.execute("SELECT COUNT(*) FROM pages")
            stats['pages_crawled'] = self.cursor.fetchone()[0]
            
            self.cursor.execute("""
                SELECT COUNT(DISTINCT 
                    CASE 
                        WHEN url LIKE 'http://%' THEN SUBSTR(url, 8, INSTR(SUBSTR(url, 8), '/') - 1)
                        WHEN url LIKE 'https://%' THEN SUBSTR(url, 9, INSTR(SUBSTR(url, 9), '/') - 1)
                        ELSE url
                    END
                ) FROM pages
            """)
            stats['unique_domains'] = self.cursor.fetchone()[0]
            
        except sqlite3.Error as e:
            logger.error(f"Database error getting stats: {e}")
        
        return stats
    
    def export_to_json(self, output_file: str) -> bool:
        """Export all crawled data to JSON file."""
        try:
            pages = self.get_all_pages()
            
            for page in pages:
                page.pop('crawled_at', None)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(pages, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Exported {len(pages)} pages to {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting to JSON: {e}")
            return False
    
    def clear_all_data(self):
        """Clear all data from the database (useful for testing)."""
        try:
            self.cursor.execute("DELETE FROM pages")
            self.cursor.execute("DELETE FROM urls")
            self.conn.commit()
            logger.info("All data cleared from database")
        except sqlite3.Error as e:
            logger.error(f"Error clearing database: {e}")
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
    
    def __del__(self):
        """Destructor to ensure connection is closed."""
        self.close()
