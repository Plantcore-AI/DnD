"""
Main game loop for the D&D game with LLM players and DM.
"""
import os
import sys
from typing import List, Dict, Optional, Any

# Handle both direct execution and module import
try:
    from .character import Character
    from .env import Location, Event
    from .dm import DM
    from .agenda import Agenda, Task
    from .logger import setup_logging, get_logger
    from .parser import GameParser
except ImportError:
    # Direct execution
    from character import Character
    from env import Location, Event
    from dm import DM
    from agenda import Agenda, Task
    from logger import setup_logging, get_logger
    from parser import GameParser

# Setup logging
setup_logging(level=20, log_file="game.log")
logger = get_logger(__name__)


class Game:
    """Main game controller."""
    
    def __init__(self, llm_model: str = "gpt-5-nano"):
        self.dm = DM(llm_model=llm_model)
        self.parser = GameParser(llm_model=llm_model)
        self.running = False
        self.turn_count = 0
        self.event_count = 0
    
    def initialize_from_text(self, text: str):
        """Initialize the game from a text description."""
        logger.info("Initializing game from text...")
        print("Parsing game setup from text...")
        
        # Parse the text
        setup_data = self.parser.parse_game_setup(text)
        
        # Create locations
        location_map = {}
        for loc_data in setup_data.get("locations", []):
            location = Location(loc_data["name"], loc_data.get("description", ""))
            self.dm.add_location(location)
            location_map[loc_data["name"]] = location
        
        # Connect locations
        for loc_data in setup_data.get("locations", []):
            if "connections" in loc_data:
                location = location_map.get(loc_data["name"])
                if location:
                    for conn_name in loc_data["connections"]:
                        conn_location = location_map.get(conn_name)
                        if conn_location:
                            location.connect_to(conn_location)
        
        # Create characters
        character_map = {}
        for char_data in setup_data.get("characters", []):
            loc_name = char_data.get("location")
            location = location_map.get(loc_name) if loc_name else None
            
            character = Character(
                name=char_data["name"],
                description=char_data.get("description", ""),
                location=location,
                is_player=char_data.get("is_player", False),
                llm_model=self.dm.llm_model
            )
            
            # Set attributes
            if "attributes" in char_data:
                character.attributes = char_data["attributes"]
            
            # Set personality and backstory
            if "personality" in char_data:
                character.personality = char_data["personality"]
            if "backstory" in char_data:
                character.backstory = char_data["backstory"]
            
            # Add to location
            if location:
                location.add_character(character)
            
            # Add to DM
            self.dm.add_character(character)
            character_map[char_data["name"]] = character
        
        # Set relationships
        relationships = setup_data.get("relationships", {})
        for char1_name, rels in relationships.items():
            char1 = character_map.get(char1_name)
            if char1:
                for char2_name, score in rels.items():
                    char1.relationships[char2_name] = float(score)
        
        # Set agenda opinions
        agenda_opinions = setup_data.get("agenda_opinions", {})
        for char_name, opinions in agenda_opinions.items():
            char = character_map.get(char_name)
            if char:
                for agenda_name, opinion in opinions.items():
                    char.set_agenda_opinion(agenda_name, opinion)
        
        # Create agendas
        for agenda_data in setup_data.get("agendas", []):
            char_name = agenda_data.get("character")
            character = character_map.get(char_name)
            if character:
                agenda = Agenda(
                    agenda_data["name"],
                    agenda_data.get("description", ""),
                    hidden=agenda_data.get("hidden", False)
                )
                for task_data in agenda_data.get("tasks", []):
                    task = Task(task_data["name"], task_data.get("description", ""))
                    agenda.add_task(task)
                character.agenda.append(agenda)
        
        # Create initial events
        for event_data in setup_data.get("events", []):
            event = Event(
                name=event_data["name"],
                description=event_data.get("description", ""),
                event_type=event_data.get("type", "regular"),
                max_steps=event_data.get("max_steps")
            )
            event.context = event_data.get("context", "")
            
            # Add participants
            for part_name in event_data.get("participants", []):
                char = character_map.get(part_name)
                if char:
                    event.add_participant(char)
            
            # Add locations
            for loc_name in event_data.get("locations", []):
                loc = location_map.get(loc_name)
                if loc:
                    event.add_location(loc)
            
            self.dm.initiate_event(event)
        
        # If no events were created, generate one
        if not self.dm.active_events:
            initial_event = self.dm.generate_event(
                event_type="social",
                context="The characters are in their starting locations. Something interesting should happen."
            )
            self.dm.initiate_event(initial_event)
        
        logger.info(f"Game initialized with {len(character_map)} characters and {len(location_map)} locations")
        print(f"\n✓ Initialized {len(character_map)} characters, {len(location_map)} locations")
        if self.dm.active_events:
            print(f"✓ {len(self.dm.active_events)} event(s) ready")
    
    def initialize_game(self):
        """Initialize the game with starting characters and locations."""
        logger.info("Initializing game...")
        
        # Create starting locations
        tavern = Location("The Rusty Anchor", "A cozy tavern where adventurers gather")
        market = Location("Central Market", "A bustling marketplace full of vendors")
        library = Location("Grand Library", "A vast library filled with ancient tomes")
        
        self.dm.add_location(tavern)
        self.dm.add_location(market)
        self.dm.add_location(library)
        
        # Connect locations
        tavern.connect_to(market)
        market.connect_to(library)
        
        # Create starting characters
        player = Character(
            name="Alex",
            description="A curious explorer seeking knowledge and adventure",
            location=tavern,
            is_player=True,
            llm_model=self.dm.llm_model
        )
        player.attributes = {
            "tech": 30,
            "theory": 40,
            "aesthetic": 25,
            "charm": 35,
            "energy": 50,
            "wealth": 20,
            "sanity": 80,
        }
        player.personality = "Curious, analytical, and somewhat introverted"
        player.backstory = "Left home to explore the world and learn about different cultures"
        
        npc1 = Character(
            name="Morgan",
            description="A wise scholar who knows many secrets",
            location=library,
            is_player=False,
            llm_model=self.dm.llm_model
        )
        npc1.attributes = {
            "tech": 20,
            "theory": 80,
            "aesthetic": 40,
            "charm": 30,
            "energy": 40,
            "wealth": 60,
            "sanity": 70,
        }
        npc1.personality = "Wise, patient, and mysterious"
        npc1.backstory = "Has spent decades studying ancient texts"
        
        npc2 = Character(
            name="Riley",
            description="A charismatic merchant with many connections",
            location=market,
            is_player=False,
            llm_model=self.dm.llm_model
        )
        npc2.attributes = {
            "tech": 50,
            "theory": 20,
            "aesthetic": 60,
            "charm": 70,
            "energy": 60,
            "wealth": 80,
            "sanity": 75,
        }
        npc2.personality = "Charismatic, outgoing, and business-minded"
        npc2.backstory = "Built a trading empire from nothing"
        
        # Add characters to locations
        tavern.add_character(player)
        library.add_character(npc1)
        market.add_character(npc2)
        
        # Add characters to DM
        self.dm.add_character(player)
        self.dm.add_character(npc1)
        self.dm.add_character(npc2)
        
        # Initialize relationships
        player.relationships["Morgan"] = 0.3
        player.relationships["Riley"] = 0.1
        npc1.relationships["Alex"] = 0.2
        npc2.relationships["Alex"] = 0.2
        
        # Create initial agendas
        player_agenda = Agenda("Explore the World", "Learn about different places and people")
        task1 = Task("Visit the Library", "Talk to Morgan about ancient knowledge")
        task1.success_condition = lambda ctx: "Morgan" in ctx.get("characters_met", [])
        player_agenda.add_task(task1)
        player.agenda.append(player_agenda)
        
        logger.info("Game initialized with 3 characters and 3 locations")
        
        # Generate an initial event to get things started
        initial_event = self.dm.generate_event(
            event_type="social",
            context="The characters are in their starting locations. Something interesting should happen to bring them together or create interaction."
        )
        self.dm.initiate_event(initial_event)
        print(f"\n[New Event: {initial_event.name}]")
        print(f"{initial_event.description}\n")
    
    def process_event_fully(self, event: Event, max_steps: Optional[int] = None, 
                           silent: bool = False) -> Dict[str, Any]:
        """Process an event fully, with multiple dialogue exchanges.
        
        Args:
            event: The event to process
            max_steps: Maximum steps to process (uses event.max_steps if None)
            silent: If True, don't print to console (for UI use)
        """
        # Use event's max_steps if not specified
        if max_steps is None:
            max_steps = event.max_steps
        
        if not silent:
            print(f"\n{'='*60}")
            print(f"处理事件: {event.name}")
            print(f"{'='*60}")
            print(f"{event.description}")
            if event.context:
                print(f"\n背景: {event.context}")
            print(f"\n参与者: {', '.join([p.name for p in event.participants])}")
            print(f"地点: {', '.join([l.name for l in event.locations]) if event.locations else '未知'}")
            print(f"最大步数: {max_steps} ({event.get_remaining_rounds()} 轮)")
            print(f"{'='*60}\n")
        
        initial_step = event.current_step
        dialogue_exchanges = []
        last_dialogue_count = len(event.dialogue)
        
        while not event.is_complete() and event.current_step < initial_step + max_steps:
            result = self.dm.step_event(event)
            
            # Collect all new dialogue entries (including DM narration)
            new_dialogues = event.dialogue[last_dialogue_count:]
            for dialogue in new_dialogues:
                speaker = dialogue.get("speaker", "Unknown")
                content = dialogue.get("content", "")
                remaining_steps = result.get("remaining_steps", 0)
                remaining_rounds = result.get("remaining_rounds", 0)
                
                dialogue_exchanges.append({
                    "speaker": speaker,
                    "content": content,
                    "step": event.current_step,
                    "remaining_steps": remaining_steps,
                    "remaining_rounds": remaining_rounds
                })
                
                if not silent:
                    if speaker == "DM":
                        print(f"[DM叙述] {content}\n")
                    else:
                        print(f"[第 {event.current_step}/{initial_step + max_steps} 步，还剩 {remaining_rounds} 轮] {speaker}: {content}\n")
            
            last_dialogue_count = len(event.dialogue)
            
            if result.get("status") == "completed":
                if not silent:
                    print(f"\n[事件完成: {event.name}]")
                    if result.get("event"):
                        outcomes = result.get("event").outcomes
                        if outcomes:
                            print(f"结果: {outcomes[-1]}")
                break
        
        if event.current_step >= initial_step + max_steps and not event.is_complete():
            if not silent:
                print(f"\n[事件达到最大步数 ({max_steps})，标记为完成]")
            event.complete({"type": "step_limit", "reason": f"Reached {max_steps} steps"})
        
        steps_taken = event.current_step - initial_step
        return {
            "event": event,
            "steps": steps_taken,
            "completed": event.is_complete(),
            "dialogue_exchanges": dialogue_exchanges
        }
    
    def run_turn(self, silent: bool = False) -> List[Dict]:
        """Run one turn of the game - processes one full event.
        
        Args:
            silent: If True, don't print to console (for UI use)
        
        Returns:
            List of event processing results
        """
        self.turn_count += 1
        logger.info(f"=== Turn {self.turn_count} ===")
        
        if not silent:
            print(f"\n--- Turn {self.turn_count} ---")
        
        # If no active events, generate a new one
        if not self.dm.active_events:
            if not silent:
                print("没有活跃事件。正在生成新事件...")
            new_event = self.dm.generate_event(
                event_type="regular",
                context="游戏世界中发生了有趣的事情。"
            )
            self.dm.initiate_event(new_event)
        
        # Process the first active event fully
        results = []
        if self.dm.active_events:
            event = self.dm.active_events[0]
            result = self.process_event_fully(event, max_steps=10, silent=silent)
            results.append(result)
            
            # Remove completed events
            if event.is_complete():
                if event in self.dm.active_events:
                    self.dm.active_events.remove(event)
                # Update characters after event completion
                if not silent:
                    print(f"\n[事件完成后更新角色...]")
                character_updates = []
                for character in event.participants:
                    update_result = self.dm.update_character(character, event=event)
                    character_updates.append(update_result)
                    if not silent:
                        self._display_character_updates(update_result)
                result["character_updates"] = character_updates
        else:
            if not silent:
                print("(没有要处理的事件)")
        
        return results
    
    def run_interactive(self, setup_text: Optional[str] = None):
        """Run the game in interactive mode.
        
        Args:
            setup_text: Optional text description to initialize the game from.
        """
        self.running = True
        
        if setup_text:
            self.initialize_from_text(setup_text)
        else:
            self.initialize_game()
        
        print("\n" + "=" * 60)
        print("D&D Game with LLM Players and DM")
        print("=" * 60)
        print("\nType 'quit' to exit, 'turn' to advance (processes one event), or press Enter")
        print("Type 'init <text>' to reinitialize from text, 'add <text>' to add entities")
        print("=" * 60)
        
        while self.running:
            try:
                user_input = input("\n> ").strip()
                user_input_lower = user_input.lower()
                
                if user_input_lower == "quit" or user_input_lower == "exit":
                    print("Thanks for playing!")
                    self.running = False
                    break
                elif user_input_lower == "turn" or user_input == "":
                    self.run_turn()
                elif user_input_lower == "status":
                    self.print_status()
                elif user_input_lower == "attributes" or user_input_lower == "attrs":
                    self.print_attributes()
                elif user_input_lower == "help":
                    self.print_help()
                elif user_input_lower.startswith("init "):
                    setup_text = user_input[5:].strip()
                    if setup_text:
                        print("Reinitializing game from text...")
                        self.dm = DM(llm_model=self.dm.llm_model)
                        self.parser = GameParser(llm_model=self.dm.llm_model)
                        self.turn_count = 0
                        self.initialize_from_text(setup_text)
                    else:
                        print("Please provide text to initialize from.")
                elif user_input_lower.startswith("add "):
                    add_text = user_input[4:].strip()
                    if add_text:
                        self.add_from_text(add_text)
                    else:
                        print("Please provide text describing what to add.")
                elif user_input_lower.startswith("opinion "):
                    # Format: opinion <character> <agenda> <supporting|against|having|neutral>
                    parts = user_input[8:].strip().split()
                    if len(parts) >= 3:
                        char_name = parts[0]
                        agenda_name = " ".join(parts[1:-1])
                        opinion = parts[-1]
                        self.set_character_opinion(char_name, agenda_name, opinion)
                    else:
                        print("Usage: opinion <character> <agenda name> <supporting|against|having|neutral>")
                else:
                    print("Unknown command. Type 'help' for available commands.")
            
            except KeyboardInterrupt:
                print("\n\nGame interrupted. Goodbye!")
                self.running = False
                break
            except Exception as e:
                logger.error(f"Error in game loop: {e}")
                print(f"An error occurred: {e}")
                import traceback
                traceback.print_exc()
    
    def add_from_text(self, text: str):
        """Add new entities to the game from text."""
        print("Parsing and adding entities from text...")
        
        # Try to parse characters
        characters = self.parser.parse_characters(text)
        for char_data in characters:
            loc_name = char_data.get("location")
            location = None
            if loc_name:
                location = next((l for l in self.dm.locations if l.name == loc_name), None)
            
            character = Character(
                name=char_data["name"],
                description=char_data.get("description", ""),
                location=location,
                is_player=char_data.get("is_player", False),
                llm_model=self.dm.llm_model
            )
            
            if "attributes" in char_data:
                character.attributes = char_data["attributes"]
            if "personality" in char_data:
                character.personality = char_data["personality"]
            if "backstory" in char_data:
                character.backstory = char_data["backstory"]
            
            if location:
                location.add_character(character)
            self.dm.add_character(character)
            print(f"  ✓ Added character: {character.name}")
        
        # Try to parse locations
        locations = self.parser.parse_locations(text)
        for loc_data in locations:
            location = Location(loc_data["name"], loc_data.get("description", ""))
            self.dm.add_location(location)
            print(f"  ✓ Added location: {location.name}")
        
        # Try to parse events
        events = self.parser.parse_events(text)
        for event_data in events:
            event = Event(
                name=event_data["name"],
                description=event_data.get("description", ""),
                event_type=event_data.get("type", "regular"),
                max_steps=event_data.get("max_steps")
            )
            event.context = event_data.get("context", "")
            
            for part_name in event_data.get("participants", []):
                char = next((c for c in self.dm.characters if c.name == part_name), None)
                if char:
                    event.add_participant(char)
            
            for loc_name in event_data.get("locations", []):
                loc = next((l for l in self.dm.locations if l.name == loc_name), None)
                if loc:
                    event.add_location(loc)
            
            self.dm.initiate_event(event)
            print(f"  ✓ Added event: {event.name}")
    
    def print_status(self):
        """Print current game status."""
        print("\n" + "=" * 60)
        print("GAME STATUS")
        print("=" * 60)
        print(f"Turn: {self.turn_count}")
        print(f"Active Events: {len(self.dm.active_events)}")
        print(f"Characters: {len(self.dm.characters)}")
        print(f"Locations: {len(self.dm.locations)}")
        print("\nCharacters:")
        for char in self.dm.characters:
            print(f"  - {char.name} at {char.location.name if char.location else 'Unknown'}")
            print(f"    Goals: {', '.join(char.get_goals()) if char.get_goals() else 'None'}")
        print("=" * 60)
    
    def print_attributes(self):
        """Print detailed character attributes."""
        print("\n" + "=" * 60)
        print("CHARACTER ATTRIBUTES")
        print("=" * 60)
        for char in self.dm.characters:
            print(f"\n{char.name}:")
            print(f"  Location: {char.location.name if char.location else 'Unknown'}")
            print(f"  Attributes:")
            for attr, value in char.attributes.items():
                bar_length = value // 5  # Scale to 20 chars max
                bar = "█" * bar_length + "░" * (20 - bar_length)
                print(f"    {attr:12s}: {value:3d} [{bar}]")
            if char.relationships:
                print(f"  Relationships:")
                for other, score in char.relationships.items():
                    indicator = "❤" if score > 0.3 else "💛" if score > 0 else "💔" if score < -0.3 else "⚪"
                    print(f"    {other:12s}: {score:+.2f} {indicator}")
            if char.get_goals():
                print(f"  My Goals: {', '.join(char.get_goals())}")
            
            # Show visible agendas and opinions
            visible_agendas = char.get_visible_agendas(self.dm.characters)
            if visible_agendas:
                print(f"  Visible Agendas & Opinions:")
                for agenda_info in visible_agendas:
                    opinion_emoji = {
                        "supporting": "✅",
                        "against": "❌",
                        "having": "🎯",
                        "neutral": "⚪"
                    }.get(agenda_info.get("my_opinion", "neutral"), "⚪")
                    print(f"    {opinion_emoji} {agenda_info['name']} (by {agenda_info['owner']}): {agenda_info.get('my_opinion', 'neutral')}")
        print("=" * 60)
    
    def _display_character_updates(self, update_result: Dict[str, Any]):
        """Display character attribute and relationship updates."""
        char_name = update_result.get("character", "Unknown")
        attr_changes = update_result.get("attribute_changes", {})
        rel_changes = update_result.get("relationship_changes", {})
        
        if attr_changes or rel_changes:
            print(f"\n  {char_name} 更新:")
            if attr_changes:
                changes_str = ", ".join([
                    f"{attr}: {change:+d}" for attr, change in attr_changes.items()
                ])
                print(f"    属性: {changes_str}")
            if rel_changes:
                rel_str = ", ".join([
                    f"{other}: {change:+.2f}" for other, change in rel_changes.items()
                ])
                print(f"    关系: {rel_str}")
    
    def print_help(self):
        """Print help information."""
        print("\n" + "=" * 60)
        print("HELP")
        print("=" * 60)
        print("Commands:")
        print("  (Enter) or 'turn' - Process one full event (multiple dialogue exchanges)")
        print("  'status' - Show current game status")
        print("  'attributes' or 'attrs' - Show detailed character attributes")
        print("  'init <text>' - Reinitialize game from text description")
        print("  'add <text>' - Add characters/locations/events from text")
        print("  'help' - Show this help message")
        print("  'quit' or 'exit' - Exit the game")
        print("\nExample initialization text:")
        print('  "There are three characters: Alice (a mage), Bob (a warrior),')
        print('   and Charlie (a rogue). They are in a tavern called The Dragon.')
        print('   Alice wants to find ancient artifacts. Bob wants to protect the')
        print('   innocent. Charlie wants to get rich."')
        print("=" * 60)


def main():
    """Main entry point."""
    # Check for OpenAI API key
    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY environment variable not set!")
        print("Please set it before running the game:")
        print("  export OPENAI_API_KEY='your-api-key-here'")
        sys.exit(1)
    
    # Check for setup file or text argument
    setup_text = None
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if arg.endswith('.txt') or arg.endswith('.md'):
            # Read from file
            try:
                with open(arg, 'r', encoding='utf-8') as f:
                    setup_text = f.read()
                print(f"Loaded setup from {arg}")
            except FileNotFoundError:
                print(f"Error: File '{arg}' not found.")
                sys.exit(1)
            except Exception as e:
                print(f"Error reading file: {e}")
                sys.exit(1)
        else:
            # Treat as setup text directly
            setup_text = arg
    
    # Create and run game
    game = Game(llm_model="gpt-4.1-nano")
    game.run_interactive(setup_text=setup_text)


if __name__ == "__main__":
    main()

