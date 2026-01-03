from typing import List, Dict, Optional, Any, TYPE_CHECKING
import logging

if TYPE_CHECKING:
    from character import Character

logger = logging.getLogger(__name__)


class Location:
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.items: List['Item'] = []
        self.characters: List[Character] = []
        self.properties: Dict[str, Any] = {}  # Custom properties (e.g., "dangerous", "peaceful")
        self.connections: List['Location'] = []  # Connected locations
    
    def add_item(self, item: 'Item'):
        """Add an item to this location."""
        if item not in self.items:
            self.items.append(item)
            item.owner = None  # Item is no longer owned
    
    def remove_item(self, item: 'Item'):
        """Remove an item from this location."""
        if item in self.items:
            self.items.remove(item)
    
    def add_character(self, character: 'Character'):
        """Add a character to this location."""
        if character not in self.characters:
            self.characters.append(character)
            character.location = self
    
    def remove_character(self, character: 'Character'):
        """Remove a character from this location."""
        if character in self.characters:
            self.characters.remove(character)
    
    def connect_to(self, location: 'Location'):
        """Connect this location to another location."""
        if location not in self.connections:
            self.connections.append(location)
        if self not in location.connections:
            location.connections.append(self)
    
    def __repr__(self):
        return f"Location(name='{self.name}')"


class Event:
    def __init__(self, name: str, description: str, event_type: str = "regular", max_steps: Optional[int] = None):
        self.name = name
        self.description = description
        self.context = ""
        self.type = event_type  # "regular", "combat", "social", "exploration", "crisis"
        self.participants: List['Character'] = []
        self.locations: List[Location] = []
        self.order_of_speech: List['Character'] = []
        self.dialogue: List[Dict[str, str]] = []  # List of {"speaker": "...", "content": "..."}
        self.state: str = "pending"  # "pending", "active", "completed", "failed"
        self.outcomes: List[Dict[str, Any]] = []
        self.conditions: Dict[str, Any] = {}  # Conditions for event completion
        
        # Step tracking
        if max_steps is None:
            # Default max steps based on event type
            type_max_steps = {
                "combat": 15,
                "crisis": 12,
                "social": 10,
                "exploration": 8,
                "regular": 10
            }
            self.max_steps = type_max_steps.get(event_type, 10)
        else:
            self.max_steps = max_steps
        self.current_step = 0
    
    def add_participant(self, character: 'Character'):
        """Add a participant to the event."""
        if character not in self.participants:
            self.participants.append(character)
    
    def remove_participant(self, character: 'Character'):
        """Remove a participant from the event."""
        if character in self.participants:
            self.participants.remove(character)
            if character in self.order_of_speech:
                self.order_of_speech.remove(character)
    
    def add_location(self, location: Location):
        """Add a location to the event."""
        if location not in self.locations:
            self.locations.append(location)
    
    def set_speech_order(self, order: List['Character']):
        """Set the order in which characters will speak."""
        # Only include participants
        self.order_of_speech = [char for char in order if char in self.participants]
    
    def add_dialogue(self, speaker: Optional['Character'], content: str):
        """Add a dialogue entry to the event.
        
        Args:
            speaker: Character who spoke (None for DM narration)
            content: Dialogue or narration content
        """
        if speaker:
            self.dialogue.append({
                "speaker": speaker.name,
                "content": content,
                "character": speaker
            })
        else:
            # DM narration
            self.dialogue.append({
                "speaker": "DM",
                "content": content,
                "character": None
            })
    
    def get_current_speaker(self) -> Optional['Character']:
        """Get the character who should speak next."""
        if not self.order_of_speech:
            return None
        # Simple round-robin based on dialogue count
        if self.dialogue:
            last_speaker_name = self.dialogue[-1]["speaker"]
            # Skip DM narration - find the last character speaker
            if last_speaker_name == "DM":
                # Find the last non-DM speaker
                for d in reversed(self.dialogue):
                    if d["speaker"] != "DM" and d.get("character"):
                        last_speaker_name = d["speaker"]
                        break
                else:
                    # No character has spoken yet, start with first
                    return self.order_of_speech[0]
            
            try:
                last_index = next(
                    i for i, char in enumerate(self.order_of_speech) 
                    if char.name == last_speaker_name
                )
                next_index = (last_index + 1) % len(self.order_of_speech)
                return self.order_of_speech[next_index]
            except StopIteration:
                return self.order_of_speech[0]
        return self.order_of_speech[0]
    
    def get_remaining_steps(self) -> int:
        """Get the number of remaining steps in this event."""
        return max(0, self.max_steps - self.current_step)
    
    def get_remaining_rounds(self) -> int:
        """Get the number of remaining rounds (one round = all participants speak once)."""
        if not self.participants:
            return 0
        participants_per_round = len(self.participants)
        remaining_steps = self.get_remaining_steps()
        return max(0, (remaining_steps + participants_per_round - 1) // participants_per_round)
    
    def is_complete(self) -> bool:
        """Check if event has completed conditions."""
        return self.state in ["completed", "failed"]
    
    def complete(self, outcome: Dict[str, Any]):
        """Mark event as completed with an outcome."""
        self.state = "completed"
        self.outcomes.append(outcome)
    
    def fail(self, reason: str):
        """Mark event as failed."""
        self.state = "failed"
        self.outcomes.append({"type": "failure", "reason": reason})
    
    def __repr__(self):
        return f"Event(name='{self.name}', type='{self.type}', state='{self.state}')"
