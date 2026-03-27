import os
from dotenv import load_dotenv

load_dotenv()

# Supabase Configuration
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Hugging Face Model Configuration
HF_MODEL_NAME = os.getenv("HF_MODEL_NAME", "TinyLlama/Tiny-Llama-1.1B-Chat-v1.0")

# API Configuration
API_HOST = os.getenv("API_HOST", "localhost")
API_PORT = int(os.getenv("API_PORT", "8000"))
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

# Validate required settings
required_settings = ["SUPABASE_URL", "SUPABASE_KEY"]
missing = [s for s in required_settings if not os.getenv(s)]
if missing:
    print(f"Warning: Missing environment variables: {', '.join(missing)}")
    print("Please set these in your .env file before proceeding.")

# Check HF model is configured
print(f"Using Hugging Face model: {HF_MODEL_NAME}")
