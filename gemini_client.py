# gemini_client.py
from google.genai import Client

# =======================================================
#  DYNAMIC GEMINI CLIENT GENERATOR
#  - Creates a fresh client per user using their API key
#  - No API key stored on backend
#  - Fully compatible with content.js (X-API-Key header)
# =======================================================

def get_client(api_key: str) -> Client:
    """
    Creates and returns a Gemini client using the user's API key.
    """
    return Client(api_key=api_key)

# Recommended model (FREE TIER — unlimited usage)
MODEL_NAME = "gemini-2.5-flash"
