"""
D&D Game with LLM Players and DM

A framework for running D&D-style games where both players and the DM are LLMs.
"""

from .character import Character, Faction, Item, Entity
from .env import Location, Event
from .agenda import Agenda, Task
from .dm import DM, EventSchedule, roll_dice, roll_dice_value
from .game import Game
from .utils import chat, call_llm, extract_json_from_response, format_character_state, format_event_summary
from .logger import setup_logging, get_logger
from .parser import GameParser

__version__ = "0.1.0"
__all__ = [
    "Character",
    "Faction",
    "Item",
    "Entity",
    "Location",
    "Event",
    "Agenda",
    "Task",
    "DM",
    "EventSchedule",
    "Game",
    "roll_dice",
    "roll_dice_value",
    "chat",
    "call_llm",
    "extract_json_from_response",
    "format_character_state",
    "format_event_summary",
    "setup_logging",
    "get_logger",
    "GameParser",
]

