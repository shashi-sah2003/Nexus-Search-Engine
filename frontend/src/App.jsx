import { useState } from 'react';

const API_URL = import.meta.env.VITE_API_URL

const SearchBar = ({ query, setQuery, handleSearch, isLoading }) => (
    <div className="flex w-full max-w-2xl mx-auto">
        <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
            placeholder="Search the web..."
            className="flex-grow p-4 text-lg border-2 border-gray-300 rounded-l-full focus:outline-none focus:border-blue-500 transition-colors"
            disabled={isLoading}
        />
        <button
            onClick={handleSearch}
            className="bg-blue-600 text-white px-8 py-4 text-lg font-semibold rounded-r-full hover:bg-blue-700 focus:outline-none disabled:bg-gray-400 transition-colors"
            disabled={isLoading}
        >
            {isLoading ? '...' : 'Search'}
        </button>
    </div>
);

const ResultItem = ({ result }) => (
    <div className="p-4 border-b border-gray-200">
        <a
            href={result.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xl text-blue-700 hover:underline"
        >
            {result.title}
        </a>
        <p className="text-sm text-green-700 mt-1">{result.url}</p>
        <p className="text-xs text-gray-500 mt-1">Relevance Score (PageRank): {result.score.toFixed(4)}</p>
    </div>
);

const ResultsList = ({ results, searchPerformed, message }) => {
    if (message) {
        return <p className="text-center text-gray-600 mt-8">{message}</p>;
    }
    if (searchPerformed && results.length === 0) {
        return <p className="text-center text-gray-600 mt-8">No results found.</p>;
    }
    return (
        <div className="w-full max-w-3xl mx-auto mt-8">
            {results.map((result) => (
                <ResultItem key={result.id} result={result} />
            ))}
        </div>
    );
};

const CrawlManager = ({ crawlStatus, handleCrawl }) => (
    <div className="absolute top-4 right-4 text-right bg-white p-4 rounded-lg shadow-md border border-gray-200">
        <button
            onClick={handleCrawl}
            disabled={crawlStatus.is_crawling}
            className="bg-green-600 text-white px-4 py-2 rounded-lg font-semibold hover:bg-green-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-colors"
        >
            Crawl & Index Pages
        </button>
    </div>
);


function App() {
    const [query, setQuery] = useState('');
    const [results, setResults] = useState([]);
    const [isLoading, setIsLoading] = useState(false);
    const [searchPerformed, setSearchPerformed] = useState(false);
    const [message, setMessage] = useState('');
    const [crawlStatus, setCrawlStatus] = useState({ is_crawling: false, status: 'Idle' });

    const handleCrawl = async () => {
        if (crawlStatus.is_crawling) return;
        
        setCrawlStatus({ is_crawling: true, status: 'Requesting crawl...' });
        try {
            const response = await fetch(`${API_URL}/crawl-and-index`, { method: 'POST' });
            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || 'Failed to start crawl');
            }
            const data = await response.json();
            setCrawlStatus(data);
        } catch (error) {
            console.error("Error starting crawl:", error);
            setCrawlStatus({ is_crawling: false, status: `Error: ${error.message}` });
        }
    };
    
    const handleSearch = async () => {
        if (!query.trim()) return;

        setIsLoading(true);
        setSearchPerformed(true);
        setMessage('');
        setResults([]);

        try {
            const response = await fetch(`${API_URL}/search?q=${encodeURIComponent(query)}`);
            if (!response.ok) throw new Error('Network response was not ok');
            const data = await response.json();
            setResults(data.results || []);
            if (data.message) {
                setMessage(data.message);
            }
        } catch (error) {
            console.error("Search failed:", error);
            setMessage('Failed to fetch search results. Is the backend running?');
        } finally {
            setIsLoading(false);
        }
    };
    

    return (
        <div className="min-h-screen bg-gray-50 font-sans text-gray-800">
            <div className="container mx-auto px-4 pt-16 pb-8 relative">
                
                <CrawlManager crawlStatus={crawlStatus} handleCrawl={handleCrawl} />

                <div className="text-center mb-12">
                    <h1 className="text-6xl font-bold text-blue-600">Nexus Search</h1>
                    <p className="text-xl text-gray-500 mt-2">A simple search engine</p>
                </div>

                <SearchBar 
                    query={query} 
                    setQuery={setQuery} 
                    handleSearch={handleSearch} 
                    isLoading={isLoading} 
                />

                {isLoading && (
                    <div className="text-center mt-8 text-lg text-gray-600">Searching...</div>
                )}
                
                {!isLoading && (
                    <ResultsList results={results} searchPerformed={searchPerformed} message={message} />
                )}

            </div>
        </div>
    );
}

export default App;