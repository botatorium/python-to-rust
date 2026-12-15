import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)

def build_grok_api_client() -> OpenAI:
    grok_api_key = os.getenv('GROK_API_KEY')
    grok_url = "https://api.x.ai/v1"

    if grok_api_key:
        print(f"Grok API Key exists and begins {grok_api_key[:4]}")
    else:
        print("Grok API Key not set (and this is optional)")

    return OpenAI(api_key=grok_api_key, base_url=grok_url)

def build_groq_api_client() -> OpenAI:
    groq_url = "https://api.groq.com/openai/v1"
    groq_api_key = os.getenv('GROQ_API_KEY')

    if groq_api_key:
        print(f"Groq API Key exists and begins {groq_api_key[:4]}")
    else:
        print("Groq API Key not set (and this is optional)")

    return OpenAI(api_key=groq_api_key, base_url=groq_url)

def build_openai_api_client() -> OpenAI:
    openai_api_key = os.getenv('OPENAI_API_KEY')
    
    if openai_api_key:
        print(f"OpenAI API Key exists and begins {openai_api_key[:8]}")
    else:
        print("OpenAI API Key not set")

    return OpenAI()