import os
from typing import Optional

def call_llm(
    provider: str,
    model: Optional[str] = None,
    system: str = "",
    user: str = "",
    **kwargs
) -> str:
    """
    Unified LLM calling interface supporting OpenAI and Anthropic.
    Reads API keys from environment variables: OPENAI_API_KEY / ANTHROPIC_API_KEY.
    """
    provider_lower = provider.lower()
    
    if provider_lower == "openai":
        from openai import OpenAI
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set.")
        
        # Default model for OpenAI
        target_model = model or "gpt-4o"
        client = OpenAI(api_key=api_key)
        
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})
        
        response = client.chat.completions.create(
            model=target_model,
            messages=messages,
            **kwargs
        )
        return response.choices[0].message.content.strip()
        
    elif provider_lower == "anthropic":
        from anthropic import Anthropic
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set.")
        
        # Default model for Anthropic
        target_model = model or "claude-3-5-sonnet-20260229" # or general "claude-3-5-sonnet-latest"
        client = Anthropic(api_key=api_key)
        
        # Anthropic separate system parameter
        messages = [{"role": "user", "content": user}]
        
        response = client.messages.create(
            model=target_model,
            system=system,
            messages=messages,
            max_tokens=kwargs.pop("max_tokens", 4000),
            **kwargs
        )
        # Handle message content formatting block
        return response.content[0].text.strip()
        
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}. Supported: 'openai', 'anthropic'")
