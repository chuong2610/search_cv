import json
from dotenv import load_dotenv
from openai import AzureOpenAI
from typing import Any, Dict, List
import os

import prompts

load_dotenv()

class LLMService:
    def __init__(self):
        self._mode = "azure"
        self._client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT")
        )
        self.chat_model = os.getenv("AZURE_OPENAI_CHAT_MODEL", "gpt-4")
        self.embedding_model = os.getenv("AZURE_OPENAI_EMBEDDING_MODEL", "text-embedding-ada-002")

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        if self._mode == "azure":
            resp = self._client.chat.completions.create(
                model=self.chat_model, messages=messages, temperature=0.2
            )
            return (resp.choices[0].message.content or "").strip()

        return ""

    def embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        
        if self._mode == "azure":
            response = self._client.embeddings.create(
                model=self.embedding_model,
                input=texts,
            )
            return [d.embedding for d in response.data]
        
        return []
    

    
    async def analyze_cv_with_ai(self, cv_text: str) -> Dict[str, Any]:
        system_prompt = prompts.SYSTEM_PROMPT_CV_ANALYSIS
        
        user_prompt = f"Please analyze this CV and extract the information in the specified JSON format:\n\n{cv_text}"
        
        try:
            response = self.chat(system_prompt, user_prompt)
            try:
                parsed_data = json.loads(response)
                return parsed_data
            except json.JSONDecodeError:
                return {
                    "raw_analysis": response,
                    "error": "Failed to parse structured data"
                }
        except Exception as e:
            return {
                "error": f"AI analysis failed: {str(e)}"
            }
