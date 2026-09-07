"""
Environment variable loading and application configuration for AgriSense AI.

Reads all required environment variables (GROQ_API_KEY, GEMINI_API_KEY,
AGMARKNET_API_KEY, MONGODB_URI) from the .env file using python-dotenv,
and exposes them as a typed settings object consumed by agents and tools
throughout the application. Referenced in Section 10 (Tech Stack).
"""
