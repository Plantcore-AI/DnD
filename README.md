# D&D Game with LLM Players and DM

A framework for running D&D-style games where both players and the Dungeon Master (DM) are powered by Large Language Models (LLMs).

## Features

- **LLM-Powered Characters**: Each character (player or NPC) uses an LLM to generate responses and make decisions
- **Dynamic DM**: The DM generates events, manages the game state, and orchestrates interactions
- **Character Attributes**: Custom attribute system (tech, theory, aesthetic, charm, energy, wealth, sanity)
- **Agenda System**: Characters have goals and agendas that drive their behavior
- **Event System**: Dynamic events that bring characters together for interactions
- **Location System**: Characters exist in locations that can be connected
- **Relationship Tracking**: Characters maintain relationships with each other

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set your OpenAI API key:
```bash
export OPENAI_API_KEY='your-api-key-here'
```

## Usage

### Running the Game

Run the interactive game with default setup:
```bash
python -m better.game
```

Run with a setup file:
```bash
python -m better.game example_setup.txt
```

Run with setup text as argument:
```bash
python -m better.game "Alice is a mage at the library. Bob is a warrior at the tavern."
```

Or import and use programmatically:
```python
from better import Game

game = Game(llm_model="gpt-4")
game.initialize_game()
game.run_interactive()
```

### Text-Based Initialization

You can initialize the entire game from a natural language description:

```python
from better import Game

setup_text = """
Alice is a powerful mage with high theory (90) and tech (70). 
She is at the Grand Library studying ancient magic. 
Her goal is to discover lost secrets.

Bob is a brave warrior with high energy (80) and charm (60).
He is at the Training Grounds. His goal is to protect the innocent.

The Grand Library and Training Grounds are connected.
"""

game = Game(llm_model="gpt-4")
game.run_interactive(setup_text=setup_text)
```

During gameplay, you can also:
- Type `init <text>` to reinitialize from text
- Type `add <text>` to add new characters, locations, or events

### Basic Example

```python
from better import Character, Location, DM, Agenda, Task

# Create a location
tavern = Location("The Rusty Anchor", "A cozy tavern")

# Create a character
player = Character(
    name="Alex",
    description="A curious explorer",
    location=tavern,
    is_player=True
)

# Set attributes
player.attributes = {
    "tech": 30,
    "theory": 40,
    "aesthetic": 25,
    "charm": 35,
    "energy": 50,
    "wealth": 20,
    "sanity": 80,
}

# Create an agenda
agenda = Agenda("Explore the World", "Learn about different places")
player.agenda.append(agenda)

# Create DM and add character
dm = DM()
dm.add_character(player)
dm.add_location(tavern)

# Generate and run an event
event = dm.generate_event(event_type="social")
dm.initiate_event(event)
result = dm.step_event(event)
print(result["response"])
```

## Architecture

### Core Components

- **Character**: Represents a player or NPC with attributes, relationships, and agendas
- **Location**: Represents a place where characters can be
- **Event**: Represents an interaction or situation involving multiple characters
- **DM**: Manages the game state, generates events, and orchestrates gameplay
- **Agenda**: Represents a character's goals and tasks
- **Task**: A specific objective within an agenda

### Character Attributes

Characters have seven attributes (0-100 scale):
- **tech**: Technical knowledge and skills
- **theory**: Theoretical knowledge and understanding
- **aesthetic**: Sense of beauty and style
- **charm**: Social charisma and likability
- **energy**: Physical and mental energy
- **wealth**: Material resources
- **sanity**: Mental stability

### Event Types

- **regular**: Standard interactions
- **combat**: Combat encounters
- **social**: Social gatherings and conversations
- **exploration**: Discovery and exploration
- **crisis**: High-stakes situations

## Game Loop

The game advances **per event**, not per turn step:

1. When you press "turn" or Enter, the game processes **one complete event**
2. An event consists of multiple dialogue exchanges (up to 10 steps by default)
3. Characters take turns speaking based on the event's speech order
4. Once an event completes, the next turn will process the next event
5. If no events are active, a new event is automatically generated
6. After each event, character attributes and relationships are updated
7. Agendas are checked for completion

## Customization

### Creating Custom Characters

```python
character = Character(
    name="Your Character",
    description="Character description",
    location=some_location,
    is_player=False,  # Set to True for player characters
    llm_model="gpt-4"  # Can use different models
)

# Set personality and backstory
character.personality = "Wise and mysterious"
character.backstory = "Has spent decades studying..."
```

### Creating Custom Events

```python
event = Event(
    name="Mysterious Encounter",
    description="Something unexpected happens",
    event_type="crisis"
)

event.add_participant(character1)
event.add_participant(character2)
event.add_location(tavern)
```

### Creating Agendas and Tasks

```python
agenda = Agenda("Become Rich", "Accumulate wealth")

def check_wealth(context):
    char = context.get("character")
    return char.attributes.get("wealth", 0) >= 100

task = Task(
    "Reach 100 Wealth",
    "Accumulate enough wealth",
    success_condition=check_wealth
)

agenda.add_task(task)
character.agenda.append(agenda)
```

## Requirements

- Python 3.8+
- OpenAI API key
- openai>=1.0.0
- json-repair>=0.7.0

## License

This project is provided as-is for educational and experimental purposes.

