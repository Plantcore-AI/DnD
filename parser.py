"""
Text parser for initializing game entities from natural language descriptions.
"""
import json
import logging
from typing import Dict, List, Any, Optional
from utils import call_llm, extract_json_from_response

logger = logging.getLogger(__name__)


class GameParser:
    """Parses text descriptions to extract game entities."""
    
    def __init__(self, llm_model: str = "gpt-4"):
        self.llm_model = llm_model
    
    def parse_game_setup(self, text: str) -> Dict[str, Any]:
        """Parse a text description to extract all game entities.
        
        Returns a dictionary with:
        - characters: List of character definitions
        - locations: List of location definitions
        - events: List of event definitions (optional)
        - agendas: List of agenda definitions (optional)
        - relationships: Dictionary of relationships (optional)
        """
        prompt = f"""You are parsing a text description for a D&D-style game setup. Extract all relevant game entities from the following text:

{text}

Return a JSON object with the following structure:
{{
    "characters": [
        {{
            "name": "string",
            "description": "string",
            "personality": "string (optional)",
            "backstory": "string (optional)",
            "location": "string (location name)",
            "is_player": boolean,
            "attributes": {{
                "tech": integer (0-100),
                "theory": integer (0-100),
                "aesthetic": integer (0-100),
                "charm": integer (0-100),
                "energy": integer (0-100),
                "wealth": integer (0-100),
                "sanity": integer (0-100)
            }}
        }}
    ],
    "locations": [
        {{
            "name": "string",
            "description": "string",
            "connections": ["location_name1", "location_name2"] (optional)
        }}
    ],
    "events": [
        {{
            "name": "string",
            "description": "string",
            "type": "regular|combat|social|exploration|crisis",
            "context": "string",
            "participants": ["character_name1", "character_name2"],
            "locations": ["location_name1"],
            "max_steps": integer (optional, defaults based on event type)
        }}
    ] (optional),
    "agendas": [
        {{
            "character": "character_name",
            "name": "string",
            "description": "string",
            "tasks": [
                {{
                    "name": "string",
                    "description": "string"
                }}
            ]
        }}
    ] (optional),
    "relationships": {{
        "character1_name": {{
            "character2_name": float (-1.0 to 1.0)
        }}
    }} (optional),
    "agenda_opinions": {{
        "character_name": {{
            "agenda_name": "supporting|against|having|neutral"
        }}
    }} (optional)
}}

Extract as much information as possible from the text. If information is not provided, use reasonable defaults.
Make sure all character names in relationships, events, and agendas match the names in the characters list.

For agenda_opinions: Extract any mentions of characters supporting, opposing, or having (strongly pushing for) specific agendas.
If a character has an agenda, they automatically have "having" opinion on it. If not specified, use "neutral".

IMPORTANT: All text content (descriptions, context, opinions, etc.) should be in Chinese (中文) if the input text is in Chinese."""

        try:
            response = call_llm(prompt, model=self.llm_model, max_tokens=3000)
            data = extract_json_from_response(response)
            
            # Validate and clean up the data
            if "characters" not in data:
                data["characters"] = []
            if "locations" not in data:
                data["locations"] = []
            if "events" not in data:
                data["events"] = []
            if "agendas" not in data:
                data["agendas"] = []
            if "relationships" not in data:
                data["relationships"] = {}
            
            return data
        except Exception as e:
            logger.error(f"Error parsing game setup: {e}")
            return {
                "characters": [],
                "locations": [],
                "events": [],
                "agendas": [],
                "relationships": {}
            }
    
    def parse_characters(self, text: str) -> List[Dict[str, Any]]:
        """Parse only characters from text."""
        prompt = f"""Extract character information from the following text:

{text}

Return a JSON array of character objects, each with:
{{
    "name": "string",
    "description": "string",
    "personality": "string (optional)",
    "backstory": "string (optional)",
    "location": "string (location name, optional)",
    "is_player": boolean,
    "attributes": {{
        "tech": integer (0-100),
        "theory": integer (0-100),
        "aesthetic": integer (0-100),
        "charm": integer (0-100),
        "energy": integer (0-100),
        "wealth": integer (0-100),
        "sanity": integer (0-100)
    }}
}}

Format: [{{...}}, {{...}}]"""

        try:
            response = call_llm(prompt, model=self.llm_model, max_tokens=2000)
            data = extract_json_from_response(response)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and "characters" in data:
                return data["characters"]
            return []
        except Exception as e:
            logger.error(f"Error parsing characters: {e}")
            return []
    
    def parse_locations(self, text: str) -> List[Dict[str, Any]]:
        """Parse only locations from text."""
        prompt = f"""Extract location information from the following text:

{text}

Return a JSON array of location objects, each with:
{{
    "name": "string",
    "description": "string",
    "connections": ["location_name1", "location_name2"] (optional)
}}

Format: [{{...}}, {{...}}]"""

        try:
            response = call_llm(prompt, model=self.llm_model, max_tokens=1500)
            data = extract_json_from_response(response)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and "locations" in data:
                return data["locations"]
            return []
        except Exception as e:
            logger.error(f"Error parsing locations: {e}")
            return []
    
    def parse_events(self, text: str) -> List[Dict[str, Any]]:
        """Parse only events from text."""
        prompt = f"""Extract event information from the following text:

{text}

Return a JSON array of event objects, each with:
{{
    "name": "string",
    "description": "string",
    "type": "regular|combat|social|exploration|crisis",
    "context": "string",
    "participants": ["character_name1", "character_name2"],
    "locations": ["location_name1"],
    "max_steps": integer (optional, defaults based on event type: combat=15, crisis=12, social=10, exploration=8, regular=10)
}}

Format: [{{...}}, {{...}}]"""

        try:
            response = call_llm(prompt, model=self.llm_model, max_tokens=2000)
            data = extract_json_from_response(response)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and "events" in data:
                return data["events"]
            return []
        except Exception as e:
            logger.error(f"Error parsing events: {e}")
            return []

