import os
import logging
from groq import Groq
from typing import Optional

logger = logging.getLogger("gyaanbox.groq_utils")

def get_groq_client(api_key: Optional[str] = None) -> Optional[Groq]:
    """
    Returns a Groq client. 
    Priority: 
    1. api_key passed as argument (from X-Groq-Key header)
    2. GROQ_API_KEY from environment variables (.env)
    """
    key = api_key or os.environ.get("GROQ_API_KEY")
    
    if not key:
        return None
        
    try:
        return Groq(api_key=key)
    except Exception as e:
        logger.error(f"Failed to initialize Groq client: {e}")
        return None
