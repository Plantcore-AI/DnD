
from typing import List, Dict, Optional, Any, TYPE_CHECKING
from utils import chat, call_llm, extract_json_from_response
import json
import logging


from env import Location, Event
from agenda import Agenda

logger = logging.getLogger(__name__)


class Entity:
    def __init__(self, name: str, description: str, location: Optional['Location'] = None):
        self.name = name
        self.description = description
        self.location = location

    def __repr__(self):
        return f"{self.__class__.__name__}(name='{self.name}')"


class Character(Entity):
    def __init__(self, name: str, description: str, location: Optional['Location'] = None, 
                 is_player: bool = False, llm_model: Optional[str] = None):
        super().__init__(name, description, location)
        self.attributes = {
            "tech": 0,
            "theory": 0,
            "aesthetic": 0,
            "charm": 0,
            "energy": 0,
            "wealth": 0,
            "sanity": 0,
        }
        self.relationships: Dict[str, float] = {}  # character_name -> relationship_score (-1 to 1)
        self.opinions: Dict[str, str] = {}  # topic -> opinion
        self.agenda: List['Agenda'] = []
        self.agenda_opinions: Dict[str, str] = {}  # agenda_name -> "supporting" | "against" | "having"
        self.inventory: List['Item'] = []
        self.history: List[Dict[str, Any]] = []  # List of past interactions
        self.is_player = is_player
        self.llm_model = llm_model or "gpt-5-nano"
        self.faction: Optional['Faction'] = None
        self.personality: str = ""
        self.backstory: str = ""
        
    def initialize_from_history(self, history: List[Dict[str, Any]]):
        """Update character attributes, etc. from previous chats."""
        self.history = history
        # Analyze history to extract character development
        if history:
            # Use LLM to extract character state from history
            history_text = "\n".join([
                f"{msg.get('role', 'unknown')}: {msg.get('content', '')}" 
                for msg in history[-10:]  # Last 10 messages
            ])
            
            prompt = f"""Based on the following conversation history, update the character {self.name}'s attributes, relationships, and opinions.

Character: {self.name}
Description: {self.description}
Current Attributes: {json.dumps(self.attributes, indent=2)}
Current Relationships: {json.dumps(self.relationships, indent=2)}

Conversation History:
{history_text}

Return a JSON object with:
- attributes: updated attribute values (tech, theory, aesthetic, charm, energy, wealth, sanity)
- relationships: updated relationship scores with other characters
- opinions: new or updated opinions on topics
- personality_notes: any notes about personality development

Format: {{"attributes": {{...}}, "relationships": {{...}}, "opinions": {{...}}, "personality_notes": "..."}}"""

            try:
                response = call_llm(prompt, model=self.llm_model)
                data = extract_json_from_response(response)
                
                if "attributes" in data:
                    self.attributes.update(data["attributes"])
                if "relationships" in data:
                    self.relationships.update(data["relationships"])
                if "opinions" in data:
                    self.opinions.update(data["opinions"])
                if "personality_notes" in data:
                    self.personality += f"\n{data['personality_notes']}"
            except Exception as e:
                logger.error(f"Error initializing character from history: {e}")
    
    def get_attributes(self) -> Dict[str, int]:
        """Return current attributes."""
        return self.attributes.copy()
    
    def get_faction(self) -> Optional['Faction']:
        """Return the faction this character belongs to."""
        return self.faction

    def get_goals(self) -> List[str]:
        """Return list of current goals from agenda."""
        return [agenda.name for agenda in self.agenda if not agenda.hidden]
    
    def get_all_goals(self) -> List['Agenda']:
        """Return all agenda items including hidden ones."""
        return self.agenda.copy()
    
    def get_visible_agendas(self, all_characters: List['Character']) -> List[Dict[str, Any]]:
        """Get all non-hidden agendas from all characters with this character's opinions."""
        visible_agendas = []
        for char in all_characters:
            for agenda in char.agenda:
                if not agenda.hidden:
                    # If this is my own agenda, automatically have "having" opinion
                    if char == self:
                        opinion = "having"
                    else:
                        opinion = self.agenda_opinions.get(agenda.name, "neutral")
                    visible_agendas.append({
                        "name": agenda.name,
                        "description": agenda.description,
                        "owner": char.name,
                        "my_opinion": opinion,
                        "progress": agenda.get_progress_summary(),
                        "completed": agenda.completed
                    })
        return visible_agendas
    
    def set_agenda_opinion(self, agenda_name: str, opinion: str):
        """Set opinion on an agenda. Opinion can be 'supporting', 'against', 'having', or 'neutral'."""
        valid_opinions = ["supporting", "against", "having", "neutral"]
        if opinion.lower() not in valid_opinions:
            raise ValueError(f"Opinion must be one of: {valid_opinions}")
        self.agenda_opinions[agenda_name] = opinion.lower()
    
    def get_agenda_opinion(self, agenda_name: str) -> str:
        """Get opinion on an agenda. Returns 'neutral' if no opinion set."""
        return self.agenda_opinions.get(agenda_name, "neutral")

    def update_attributes(self, attributes: Dict[str, int]):
        """Take JSON input to update attributes at end of turn."""
        for key, value in attributes.items():
            if key in self.attributes:
                # Clamp values to reasonable ranges
                self.attributes[key] = max(0, min(100, self.attributes[key] + value))
    
    def respond(self, messages: List[Dict[str, str]], context: Optional[str] = None, 
                visible_agendas: Optional[List[Dict[str, Any]]] = None) -> str:
        """React to a situation using LLM.
        
        Args:
            messages: Conversation history
            context: Additional context string
            visible_agendas: List of visible agendas with opinions (if None, will be empty)
        """
        # Build system prompt with all instructions
        system_prompt = f"""你是 {self.name}，{self.description}

这是实际的游戏进行中，你不是在计划或建议，而是在实时扮演这个角色。你必须：
1. 直接行动和说话，不要描述计划或给出建议
2. 用第一人称说话，就像你真的在游戏中一样
3. 所有对话必须用中文
4. 根据你的属性、关系、目标和议程意见来行动
5. 不要使用"我应该"、"我可以"、"我建议"等表达，直接说和做

你的属性：
{json.dumps(self.attributes, indent=2)}

你与其他角色的关系：
{json.dumps(self.relationships, indent=2)}

你当前的目标：
{', '.join(self.get_goals()) if self.get_goals() else '无'}

你的性格：{self.personality if self.personality else '尚未定义'}
你的背景：{self.backstory if self.backstory else '尚未定义'}"""
        
        # Add visible agendas to system prompt
        if visible_agendas:
            agendas_text = "\n\n可见议程（其他人正在追求的目标）：\n"
            for agenda_info in visible_agendas:
                opinion_emoji = {
                    "supporting": "✅",
                    "against": "❌",
                    "having": "🎯",
                    "neutral": "⚪"
                }.get(agenda_info.get("my_opinion", "neutral"), "⚪")
                
                opinion_desc = {
                    "supporting": "我支持这个目标",
                    "against": "我反对这个目标",
                    "having": "我强烈推动这个目标（这也是我的目标）",
                    "neutral": "我没有强烈意见"
                }.get(agenda_info.get("my_opinion", "neutral"), "我没有强烈意见")
                
                agendas_text += f"  {opinion_emoji} {agenda_info['name']} (由 {agenda_info['owner']}): {agenda_info['description']}\n"
                agendas_text += f"    我的立场: {opinion_desc}\n"
                if agenda_info.get("progress"):
                    agendas_text += f"    进度: {agenda_info['progress']}\n"
            
            system_prompt += agendas_text
        
        system_prompt += """

重要提醒：
- 你现在正在游戏中，这是实时发生的
- 直接说和做，不要描述计划或给出建议
- 用第一人称说话，就像你真的在那里
- 所有回应必须用中文
- 根据你的议程意见：支持的帮助推进，反对的尝试阻碍，强烈推动的积极行动"""

        # Build user prompt with just the conversation and context
        conversation = "\n".join([
            f"{msg.get('role', 'unknown')}: {msg.get('content', '')}" 
            for msg in messages[-5:]  # Last 5 messages for context
        ])
        
        user_prompt = f"""最近对话：
{conversation}

{context if context else ''}

现在轮到你行动了。直接说和做，不要描述计划。用中文回应。"""
        
        try:
            response = call_llm(user_prompt, model=self.llm_model, system_prompt=system_prompt, max_tokens=500)
            # Add to history
            self.history.append({
                "role": self.name,
                "content": response,
                "timestamp": None  # Could add timestamp if needed
            })
            return response
        except Exception as e:
            logger.error(f"Error generating character response: {e}")
            return f"{self.name}: [生成回应时出错]"

    def singularity(self) -> bool:
        """Check if character has reached a singularity state (extreme attribute values)."""
        # Check for extreme values that might trigger special events
        extreme_attributes = [
            attr for attr, value in self.attributes.items() 
            if value >= 95 or value <= 5
        ]
        return len(extreme_attributes) >= 2  # Multiple extreme attributes = singularity


class Faction(Entity):
    def __init__(self, name: str, description: str, location: Optional['Location'] = None):
        super().__init__(name, description, location)
        self.members: List['Character'] = []
        self.goals: List[str] = []
        self.traits: List[str] = []
        self.relationships: Dict[str, float] = {}  # faction_name -> relationship_score
        self.resources: Dict[str, Any] = {}
        self.agenda_opinions: Dict[str, str] = {}  # agenda_name -> "supporting" | "against" | "having"

    def get_members(self) -> List['Character']:
        """Return list of faction members."""
        return self.members.copy()
    
    def add_member(self, character: 'Character'):
        """Add a character to the faction."""
        if character not in self.members:
            self.members.append(character)
            character.faction = self
    
    def remove_member(self, character: 'Character'):
        """Remove a character from the faction."""
        if character in self.members:
            self.members.remove(character)
            character.faction = None
    
    def get_goals(self) -> List[str]:
        """Return faction goals."""
        return self.goals.copy()
    
    def get_traits(self) -> List[str]:
        """Return faction traits."""
        return self.traits.copy()
    
    def get_relationships(self) -> Dict[str, float]:
        """Return relationships with other factions."""
        return self.relationships.copy()
    
    def get_visible_agendas(self, all_characters: List['Character']) -> List[Dict[str, Any]]:
        """Get all non-hidden agendas from all characters with this faction's opinions."""
        visible_agendas = []
        for char in all_characters:
            for agenda in char.agenda:
                if not agenda.hidden:
                    opinion = self.agenda_opinions.get(agenda.name, "neutral")
                    visible_agendas.append({
                        "name": agenda.name,
                        "description": agenda.description,
                        "owner": char.name,
                        "my_opinion": opinion,
                        "progress": agenda.get_progress_summary(),
                        "completed": agenda.completed
                    })
        return visible_agendas
    
    def set_agenda_opinion(self, agenda_name: str, opinion: str):
        """Set opinion on an agenda. Opinion can be 'supporting', 'against', 'having', or 'neutral'."""
        valid_opinions = ["supporting", "against", "having", "neutral"]
        if opinion.lower() not in valid_opinions:
            raise ValueError(f"Opinion must be one of: {valid_opinions}")
        self.agenda_opinions[agenda_name] = opinion.lower()
    
    def get_agenda_opinion(self, agenda_name: str) -> str:
        """Get opinion on an agenda. Returns 'neutral' if no opinion set."""
        return self.agenda_opinions.get(agenda_name, "neutral")

    def singularity(self) -> bool:
        """Check if faction has reached a singularity state."""
        # Faction singularity could be based on member count, resources, etc.
        return len(self.members) >= 50 or any(
            resource >= 1000 for resource in self.resources.values() 
            if isinstance(resource, (int, float))
        )


class Item:
    def __init__(self, name: str, description: str, effects: Optional[List[Dict[str, Any]]] = None):
        self.name = name
        self.description = description
        self.effects: List[Dict[str, Any]] = effects or []
        self.owner: Optional[Character] = None
    
    def apply_effects(self, character: 'Character'):
        """Apply item effects to a character."""
        for effect in self.effects:
            effect_type = effect.get("type")
            if effect_type == "attribute_modifier":
                attr = effect.get("attribute")
                value = effect.get("value", 0)
                if attr in character.attributes:
                    character.attributes[attr] = max(0, min(100, 
                        character.attributes[attr] + value))
            elif effect_type == "relationship_modifier":
                target = effect.get("target")
                value = effect.get("value", 0)
                if target in character.relationships:
                    character.relationships[target] = max(-1, min(1,
                        character.relationships[target] + value))
    
    def __repr__(self):
        return f"Item(name='{self.name}')"