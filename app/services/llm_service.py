import asyncio
import aiohttp
import json
from typing import Dict, Any, Optional, List
from app.helpers.config import get_settings
import logging

logger = logging.getLogger(__name__)

class LLMService:
    """Unified LLM service supporting multiple providers"""
    
    def __init__(self):
        self.settings = get_settings()
        self.session = None
        
    async def _get_session(self):
        """Get or create aiohttp session"""
        if self.session is None:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=self.settings.timeout_seconds)
            )
        return self.session
    
    async def close(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def generate_response(
        self, 
        prompt: str, 
        provider: Optional[str] = None,
        system_message: Optional[str] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """Generate response using the specified LLM provider"""
        
        provider = provider or self.settings.default_llm_provider
        max_tokens = max_tokens or self.settings.max_tokens
        
        try:
            if provider == "openai":
                return await self._call_openai(prompt, system_message, max_tokens)
            elif provider == "anthropic":
                return await self._call_anthropic(prompt, system_message, max_tokens)
            else:
                raise ValueError(f"Unsupported LLM provider: {provider}")
                
        except Exception as e:
            logger.error(f"LLM generation failed: {str(e)}")
            # Return a fallback response
            return self._get_fallback_response(prompt)
    
    async def _call_openai(
        self, 
        prompt: str, 
        system_message: Optional[str] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """Call OpenAI API"""
        
        if not self.settings.openai_api_key:
            raise ValueError("OpenAI API key not configured")
        
        session = await self._get_session()
        
        # Prepare messages
        messages = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        messages.append({"role": "user", "content": prompt})
        
        # Prepare headers
        headers = {
            "Authorization": f"Bearer {self.settings.openai_api_key}",
            "Content-Type": "application/json"
        }
        
        # Prepare payload
        payload = {
            "model": self.settings.openai_model,
            "messages": messages
        }
        
        # Use max_completion_tokens for newer models, max_tokens for older ones
        if max_tokens or self.settings.max_tokens:
            # Try max_completion_tokens first (for newer models)
            payload["max_completion_tokens"] = max_tokens or self.settings.max_tokens
        
        # Add base URL if configured (for custom endpoints)
        if self.settings.openai_base_url:
            url = f"{self.settings.openai_base_url}/v1/chat/completions"
        else:
            url = "https://api.openai.com/v1/chat/completions"
        
        async with session.post(url, headers=headers, json=payload) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"OpenAI API error: {response.status} - {error_text}")
            
            result = await response.json()
            llm_response = result["choices"][0]["message"]["content"]
            
            # Log the complete LLM response for debugging
            logger.info(f"OpenAI API Response for prompt: {prompt[:100]}...")
            logger.info(f"Full LLM Response: {llm_response}")
            
            return llm_response
    
    async def _call_anthropic(
        self, 
        prompt: str, 
        system_message: Optional[str] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """Call Anthropic Claude API"""
        
        if not self.settings.anthropic_api_key:
            raise ValueError("Anthropic API key not configured")
        
        session = await self._get_session()
        
        # Prepare headers
        headers = {
            "x-api-key": self.settings.anthropic_api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }
        
        # Prepare payload
        payload = {
            "model": self.settings.anthropic_model,
            "max_tokens": max_tokens or self.settings.max_tokens,
            "temperature": self.settings.temperature,
            "messages": [
                {
                    "role": "user",
                    "content": f"{system_message + '\n\n' if system_message else ''}{prompt}"
                }
            ]
        }
        
        url = "https://api.anthropic.com/v1/messages"
        
        async with session.post(url, headers=headers, json=payload) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"Anthropic API error: {response.status} - {error_text}")
            
            result = await response.json()
            llm_response = result["content"][0]["text"]
            
            # Log the complete LLM response for debugging
            logger.info(f"Anthropic API Response for prompt: {prompt[:100]}...")
            logger.info(f"Full LLM Response: {llm_response}")
            
            return llm_response
    
    def _get_fallback_response(self, prompt: str) -> str:
        """Provide fallback response when LLM fails"""
        
        # Simple fallback based on prompt content
        if "question" in prompt.lower():
            return "I'm unable to generate a question at the moment. Please try again later."
        elif "evaluate" in prompt.lower():
            return "I'm unable to evaluate this answer at the moment. Please try again later."
        elif "recommend" in prompt.lower():
            return "I'm unable to provide recommendations at the moment. Please try again later."
        else:
            return "I'm experiencing technical difficulties. Please try again later."
    
    async def generate_structured_response(
        self, 
        prompt: str, 
        expected_format: str,
        provider: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate structured response in specific format"""
        
        structured_prompt = f"""
{prompt}

Please respond in the following JSON format:
{expected_format}

Ensure the response is valid JSON and follows the exact structure specified.
"""
        
        response = await self.generate_response(structured_prompt, provider)
        
        try:
            # Try to parse JSON response
            return json.loads(response)
        except json.JSONDecodeError:
            logger.warning(f"Failed to parse JSON response: {response}")
            # Return a basic structured response
            return {"error": "Failed to generate structured response", "raw_response": response}
    
    async def batch_generate(
        self, 
        prompts: List[str], 
        provider: Optional[str] = None
    ) -> List[str]:
        """Generate responses for multiple prompts"""
        
        tasks = [self.generate_response(prompt, provider) for prompt in prompts]
        return await asyncio.gather(*tasks, return_exceptions=True)
    
    def is_available(self, provider: Optional[str] = None) -> bool:
        """Check if the specified provider is available"""
        
        provider = provider or self.settings.default_llm_provider
        
        if provider == "openai":
            return bool(self.settings.openai_api_key)
        elif provider == "anthropic":
            return bool(self.settings.anthropic_api_key)
        else:
            return False
