import os
import json
import re
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)

# Try to use newer OpenAI API (v1.0+), fallback to older API
try:
    from openai import OpenAI
    _openai_client = None
    
    def get_openai_client():
        global _openai_client
        if _openai_client is None:
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set")
            _openai_client = OpenAI(api_key=api_key)
        return _openai_client
    
    _use_new_api = True
except ImportError:
    import openai
    openai.api_key = os.getenv("OPENAI_API_KEY")
    _use_new_api = False


def chat(message: str, character_name: str = "Character") -> str:
    """Format a chat message with character name."""
    return f"{character_name}: {message}"


def make_chat_template(character, event) -> str:
    """Create a chat template for a character in an event."""
    return f"{character.name}: {event.context}"


def call_llm(prompt: str, model: str = "gpt-5-nano", temperature: float = 0.7, 
             max_tokens: int = 1000, system_prompt: Optional[str] = None) -> str:
    """Call OpenAI LLM with a prompt.
    
    Args:
        prompt: User prompt/content
        model: Model name
        temperature: Temperature setting
        max_tokens: Maximum tokens
        system_prompt: Optional system prompt (defaults to generic assistant prompt)
    """
    try:
        if system_prompt is None:
            system_prompt = "You are a helpful assistant for a D&D-style game."
        
        if _use_new_api:
            client = get_openai_client()
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                #temperature=temperature,
                #max_tokens=max_tokens
            )
            return response.choices[0].message.content.strip()
        else:
            # Fallback to older API
            if not openai.api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set")
            
            response = openai.ChatCompletion.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                #temperature=temperature,
                #max_tokens=max_tokens
            )
            return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Error calling LLM: {e}")
        raise


def extract_json_from_response(response: str) -> Dict[str, Any]:
    """Extract JSON from LLM response, handling markdown code blocks."""
    # Remove markdown code blocks if present
    response = re.sub(r'```json\s*', '', response)
    response = re.sub(r'```\s*', '', response)
    response = response.strip()
    
    # Try to find JSON object
    json_match = re.search(r'\{.*\}', response, re.DOTALL)
    if json_match:
        json_str = json_match.group(0)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            # Try to repair JSON
            try:
                import json_repair
                repaired = json_repair.repair_json(json_str)
                return json.loads(repaired)
            except:
                logger.error(f"Failed to parse JSON from response: {response[:200]}")
                return {}
    
    # If no JSON found, return empty dict
    logger.warning(f"No JSON found in response: {response[:200]}")
    return {}


def format_character_state(character) -> str:
    """Format a character's state as a string for display."""
    lines = [
        f"Name: {character.name}",
        f"Description: {character.description}",
        f"Attributes: {json.dumps(character.attributes, indent=2)}",
        f"Location: {character.location.name if character.location else 'Unknown'}",
        f"Goals: {', '.join(character.get_goals())}",
    ]
    return "\n".join(lines)


def format_event_summary(event) -> str:
    """Format an event summary as a string."""
    lines = [
        f"Event: {event.name}",
        f"Type: {event.type}",
        f"State: {event.state}",
        f"Participants: {', '.join([p.name for p in event.participants])}",
        f"Location: {', '.join([l.name for l in event.locations]) if event.locations else 'Unknown'}",
    ]
    return "\n".join(lines)

