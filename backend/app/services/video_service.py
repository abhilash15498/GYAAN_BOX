"""
YouTube video suggestions service.
Uses YouTube Data API v3 if available, falls back to curated mock results.
"""

import os
from typing import List, Dict

# Try to import requests for API calls
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY", "")


def _search_youtube_api(query: str, max_results: int = 3) -> List[Dict]:
    """
    Search YouTube using the Data API v3.
    Only called if API key is available.
    """
    if not HAS_REQUESTS or not YOUTUBE_API_KEY:
        return []

    url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": max_results,
        "key": YOUTUBE_API_KEY,
        "relevanceLanguage": "en",
        "safeSearch": "strict"
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        results = []
        for item in data.get("items", []):
            video_id = item["id"]["videoId"]
            title = item["snippet"]["title"]
            results.append({
                "title": title,
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "reason": f"Relevant to your study topic: covers {query}"
            })
        return results

    except Exception:
        return []


def _get_mock_videos(topic: str) -> List[Dict]:
    """
    Fallback: return curated educational video links when no API key is available.
    These are real, popular educational channels.
    """
    # Build a search URL so the user can click through to YouTube search results
    search_query = topic.replace(" ", "+")
    search_url = f"https://www.youtube.com/results?search_query={search_query}+explained+tutorial"

    return [
        {
            "title": f"{topic} — Comprehensive Explanation",
            "url": search_url,
            "reason": f"Search results for '{topic}' on YouTube — find the best explanation videos"
        },
        {
            "title": f"{topic} — Khan Academy Style Explanation",
            "url": f"https://www.youtube.com/results?search_query={search_query}+khan+academy",
            "reason": "Khan Academy-style videos break down concepts step by step"
        },
        {
            "title": f"{topic} — Quick Revision",
            "url": f"https://www.youtube.com/results?search_query={search_query}+revision+summary",
            "reason": "Quick revision videos help reinforce key points before exams"
        }
    ]


def get_video_suggestions(topic: str) -> Dict:
    """
    Get YouTube video suggestions for a topic.
    Uses API if key available, otherwise returns curated search links.
    """
    # Build a study-oriented search query
    search_query = f"{topic} explained tutorial study"

    # Try API first
    videos = []
    if YOUTUBE_API_KEY:
        videos = _search_youtube_api(search_query)

    # Fallback to mock/curated results
    if not videos:
        videos = _get_mock_videos(topic)

    return {
        "topic": topic,
        "videos": videos
    }
